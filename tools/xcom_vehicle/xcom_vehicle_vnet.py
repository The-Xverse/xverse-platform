#!/usr/bin/env python3
"""xcom-vehicle-vnet: realize X-COM vehicle-network links in the current network namespace.

Capability 026, task T022 (FR-010, US4). Host tool, Linux only, Python standard library plus the
iproute2 (``ip``, ``bridge``, ``tc``), can-utils (``cangw``) and linuxptp (``ptp4l``) binaries.
Every command is a fixed argument vector executed without a shell. It reads the canonical
``binding-table.json`` produced by ``xverse_xdl.xcom_vehicle_plan`` and runs *inside* the
container whose namespace it wires:

* ``hub-up`` runs in the switch node (the hub: PID 1 of a shared PID namespace, ``CAP_NET_ADMIN``).
  It creates the switch bridges (VLAN filtering, ``group_fwd_mask`` for gPTP peer-delay frames),
  waits for node-side cable ends to appear in its namespace, enslaves each to its bridge with the
  declared VLAN membership, and gateways the hub ends of each CAN bus with ``cangw`` (classic and
  FD rules). ``hub-down`` removes only what it labelled/declared.
* ``node-up`` runs in an ECU housing (``--pid container:<hub>``, ``CAP_NET_ADMIN``). It creates its
  veth and vxcan cables with the peer end in the hub namespace (``netns <hub-pid>``), then PRP
  (kernel ``hsr``, proto 1), 802.1Q VLAN devices, MACsec GCM-AES-128 with the table's
  demonstration keys, an optional housing bridge (e.g. with a Zephyr TAP), IPv4 addresses,
  ``taprio`` in software mode, and ``ptp4l`` (software timestamps). ``node-down`` reverses it.
* ``plan`` prints the exact argv it would run; ``status`` reports JSON.

Resources created by this tool carry the interface alias ``xcv:<node>:<kind>:<id>``; up is
idempotent (labelled resources are kept), and down removes labelled resources only. A device that
exists without this label is never adopted or removed. Missing facilities fail with exit code 3 and
a message naming the prerequisite. Exit codes: 0 ok, 1 command failed, 2 usage or input error,
3 missing prerequisite, 4 timeout waiting for ports/TAP.

Functional emulation only: no timing guarantees (taprio in software mode, software timestamps,
non-time-aware Linux bridge), demonstration keys without MKA, MACsec without replay protection
(the kernel default ``replay off``). MACsec key material never appears in what the tool prints
(command echo, error messages, ``plan`` text and JSON): it is replaced by ``<redacted>``; the
executed argv is unchanged (review finding RF-013).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

TABLE_SCHEMA = "xverse.xcom.vehicle.binding-table/0.1"
LABEL_PREFIX = "xcv"
PTP_IEEE_MAC = "01:80:C2:00:00:0E"
PTP_FORWARDABLE_MAC = "01:1B:19:00:00:00"
PTP_GROUP_FWD_MASK = "0x4000"  # bit 14 -> 01:80:C2:00:00:0E
CAP_NET_ADMIN = 12
EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_PREREQUISITE, EXIT_TIMEOUT = 0, 1, 2, 3, 4
_IFNAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}$")
_HEX = re.compile(r"^[0-9a-f]+$")


REDACTED = "<redacted>"


def redact(argv: Sequence[str]) -> list[str]:
    """Copy of *argv* for display: the key material of ``ip macsec add ... key <id> <key>`` is redacted."""

    shown = list(argv)
    if shown[:2] == ["ip", "macsec"] and "key" in shown:
        material = shown.index("key") + 2
        if material < len(shown):
            shown[material] = REDACTED
    return shown


class VnetError(Exception):
    """A classified failure carrying its exit code."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def _prerequisite(message: str) -> VnetError:
    return VnetError(EXIT_PREREQUISITE, f"missing prerequisite: {message}")


# --------------------------------------------------------------------------------------
# Table loading and validation of every value that reaches an argv
# --------------------------------------------------------------------------------------


def _ifname(value: Any, what: str) -> str:
    if not isinstance(value, str) or not _IFNAME.match(value):
        raise VnetError(EXIT_USAGE, f"{what} {value!r} is not a valid interface name")
    return value


def _int(value: Any, what: str, low: int, high: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise VnetError(EXIT_USAGE, f"{what} {value!r} is outside [{low}, {high}]")
    return value


def _cidr(value: Any, what: str) -> str:
    match = re.fullmatch(r"(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})/(\d{1,2})", str(value))
    if not match or any(int(g) > 255 for g in match.groups()[:4]) or int(match.group(5)) > 32:
        raise VnetError(EXIT_USAGE, f"{what} {value!r} is not an IPv4 CIDR")
    return str(value)


def _mac(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{2}(:[0-9a-f]{2}){5}", value):
        raise VnetError(EXIT_USAGE, f"invalid MAC address {value!r}")
    return value


def _hex(value: Any, what: str, length: int | None = None) -> str:
    if not isinstance(value, str) or not _HEX.match(value) or (length is not None and len(value) != length):
        raise VnetError(EXIT_USAGE, f"{what} is not {length or 'a'}-digit lowercase hex")
    return value


def load_table(path: str | Path) -> dict[str, Any]:
    """Read a binding table and verify its schema tag and digest."""

    try:
        raw = Path(path).read_bytes()
        table = json.loads(raw)
    except (OSError, ValueError) as error:
        raise VnetError(EXIT_USAGE, f"cannot read binding table {path}: {error}") from error
    if not isinstance(table, dict) or table.get("schema") != TABLE_SCHEMA:
        raise VnetError(EXIT_USAGE, f"{path} is not a {TABLE_SCHEMA} document")
    body = {key: value for key, value in table.items() if key != "digest"}
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if table.get("digest") != "sha256:" + hashlib.sha256(canonical).hexdigest():
        raise VnetError(EXIT_USAGE, f"{path} digest does not match its content")
    return table


def _nodes(table: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {node["id"]: node for node in table.get("nodes", [])}


def hub_node(table: Mapping[str, Any], explicit: str | None = None) -> str:
    switches = [node["id"] for node in table.get("nodes", []) if node.get("kind") == "switch"]
    if explicit is not None:
        if explicit not in switches:
            raise VnetError(EXIT_USAGE, f"node {explicit!r} is not a switch node in the table")
        return explicit
    if len(switches) != 1:
        raise VnetError(EXIT_USAGE, f"expected exactly one switch node, found {switches}; pass --node")
    return switches[0]


def label(node: str, kind: str, ident: str) -> str:
    return f"{LABEL_PREFIX}:{node}:{kind}:{ident}"


def key_id_hex(key_id: str) -> str:
    """Deterministic 128-bit MACsec key identifier derived from the table key id."""

    return hashlib.sha256(f"xcv-macsec-key-id:{key_id}".encode("utf-8")).hexdigest()[:32]


# --------------------------------------------------------------------------------------
# Steps
# --------------------------------------------------------------------------------------


@dataclass
class Step:
    """One fixed argv. ``device``-scoped ``once`` steps are skipped when the labelled device pre-exists."""

    argv: list[str]
    device: str | None = None
    once: bool = False
    creates: bool = False
    expected_label: str | None = None
    note: str = ""


@dataclass
class Realization:
    """Ordered steps plus files, ptp4l launch and teardown targets for one namespace."""

    node: str
    role: str  # "node" | "hub"
    steps: list[Step] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)
    ptp: list[str] | None = None
    ptp_interface: str | None = None
    teardown_devices: list[tuple[str, str]] = field(default_factory=list)  # (device, label), reverse order
    wait_members: list[tuple[str, str]] = field(default_factory=list)  # (member, bridge)
    modules: set[str] = field(default_factory=set)
    binaries: set[str] = field(default_factory=lambda: {"ip"})
    needs_hub_netns: bool = False


def _create(real: Realization, device: str, argv: list[str], lab: str, note: str) -> None:
    real.steps.append(Step(argv, device=device, once=True, creates=True, expected_label=lab, note=note))
    real.steps.append(Step(["ip", "link", "set", "dev", device, "alias", lab], device=device, once=True))
    real.teardown_devices.insert(0, (device, lab))


def _ptp_config(gptp: Mapping[str, Any], interface: str, monitor_only: bool = False) -> str:
    transport = gptp.get("transport", "l2")
    lines = [
        "# Generated by xcom_vehicle_vnet.py from the binding table; gPTP-style profile,",
        "# software timestamping (functional emulation, no hardware accuracy).",
        "[global]",
        f"domainNumber            {_int(gptp.get('domain', 0), 'gptp domain', 0, 127)}",
        "transportSpecific       0x1",
        f"network_transport       {'L2' if transport == 'l2' else 'UDPv4'}",
        "delay_mechanism         P2P",
        "time_stamping           software",
        "gmCapable               1",
        "assume_two_step         1",
        "path_trace_enabled      1",
        "follow_up_info          1",
        "logAnnounceInterval     0",
        "logSyncInterval         -3",
        "logMinPdelayReqInterval 0",
        "announceReceiptTimeout  3",
        "syncReceiptTimeout      3",
        f"neighborPropDelayThresh {_int(gptp.get('neighborPropDelayThreshNs', 800), 'neighborPropDelayThreshNs', 1, 1_000_000_000)}",
        "min_neighbor_prop_delay -20000000",
        "tx_timestamp_timeout    50",
    ]
    if transport == "l2":
        mac = PTP_FORWARDABLE_MAC if gptp.get("multicast") == "forwardable" else PTP_IEEE_MAC
        lines += [f"ptp_dst_mac             {mac}", f"p2p_dst_mac             {mac}"]
    role = gptp.get("role", "auto")
    if role == "grandmaster":
        lines += ["priority1               100", "priority2               100"]
    elif role == "slave":
        lines += ["priority1               255", "priority2               255", "clientOnly              1"]
    else:
        lines += ["priority1               248", "priority2               248"]
    if monitor_only:
        lines += ["# monitor-only: measure offset and path delay, never adjust the (shared host) clock",
                  "free_running            1"]
    lines += ["", f"[{interface}]", ""]
    return "\n".join(lines)


def node_realization(table: Mapping[str, Any], node: str, *, hub_pid: int, state_dir: Path,
                     tap: str | None = None, ptp_monitor_only: bool = False) -> Realization:
    """Derive the ordered argv list that realizes *node*'s links in the current namespace."""

    nodes = _nodes(table)
    if node not in nodes:
        raise VnetError(EXIT_USAGE, f"node {node!r} is not in the binding table")
    if nodes[node].get("kind") == "switch":
        raise VnetError(EXIT_USAGE, f"node {node!r} is the switch; use hub-up")
    real = Realization(node=node, role="node")
    netns = str(_int(hub_pid, "hub pid", 1, 4_194_304))
    keys = {key["id"]: key for key in table.get("keys", [])}

    # 1. CAN cables (vxcan) with the hub end in the hub namespace.
    for bus in table.get("canBuses", []):
        if node not in bus.get("nodes", []):
            continue
        device = _ifname(bus["interface"], "bus interface")
        peer = _ifname(f"vx-{bus['id']}-{node}", "hub-side vxcan")
        real.modules |= {"vxcan", "can_raw"}
        real.needs_hub_netns = True
        _create(real, device, ["ip", "link", "add", device, "type", "vxcan", "peer", "name", peer, "netns", netns],
                label(node, "vxcan", bus["id"]), f"CAN bus {bus['id']} cable")
        real.steps.append(Step(["ip", "link", "set", "dev", device, "mtu", "72" if bus.get("fd") else "16"]))
        real.steps.append(Step(["ip", "link", "set", "dev", device, "up"]))

    links = [link for link in table.get("ethernet", {}).get("links", []) if link["node"] == node]
    own_bridges = [bridge for bridge in table.get("ethernet", {}).get("bridges", []) if bridge["node"] == node]
    # Redirect attachments: the ECU behind the TAP owns its member's MAC. For a PRP member the MAC is
    # set on both slaves before the PRP device exists (the hsr master cannot change its address).
    adopt: dict[str, str] = {}
    redirect_members = {bridge["members"][0] for bridge in own_bridges if bridge.get("mode") == "redirect"}
    for bridge in own_bridges:
        if bridge.get("mode") == "redirect" and bridge.get("adoptMac"):
            member = bridge["members"][0]
            prp_links = [link for link in links if link.get("prp") and link["interface"] == member]
            targets = [prp_links[0]["prp"]["slaveA"], prp_links[0]["prp"]["slaveB"]] if prp_links else [member]
            for target in targets:
                adopt[target] = _mac(bridge["adoptMac"])
    # 2. veth cables to the hub.
    for link in links:
        attachment = link.get("attachment")
        if not attachment:
            continue
        device = _ifname(link["interface"], "interface")
        peer = _ifname(attachment["peer"], "attachment peer")
        argv = ["ip", "link", "add", device]
        queues = _int(attachment.get("txQueues", 1), "txQueues", 1, 16)
        if queues > 1:
            argv += ["numtxqueues", str(queues)]
        argv += ["type", "veth", "peer", "name", peer, "netns", netns]
        real.modules.add("veth")
        real.needs_hub_netns = True
        _create(real, device, argv, label(node, "veth", link["id"]), f"cable {link['id']} -> {attachment['peerNode']}:{peer}")
        if device in adopt:
            real.steps.append(Step(["ip", "link", "set", "dev", device, "address", adopt[device]], note="adopt the TAP ECU's MAC"))
            real.steps.append(Step(["ip", "link", "set", "dev", device, "addrgenmode", "none"]))
        real.steps.append(Step(["ip", "link", "set", "dev", device, "up"]))
    # 3. PRP devices.
    for link in links:
        prp = link.get("prp")
        if not prp:
            continue
        device = _ifname(link["interface"], "PRP device")
        slave_a, slave_b = _ifname(prp["slaveA"], "slaveA"), _ifname(prp["slaveB"], "slaveB")
        real.modules.add("hsr")
        real.steps.append(Step(["ip", "link", "set", "dev", slave_a, "up"]))
        real.steps.append(Step(["ip", "link", "set", "dev", slave_b, "up"]))
        _create(real, device, ["ip", "link", "add", "name", device, "type", "hsr", "slave1", slave_a, "slave2", slave_b,
                               "proto", "1"], label(node, "prp", link["id"]), f"PRP over {slave_a}/{slave_b}")
        if device in redirect_members:  # no housing IPv6 traffic under the ECU's identity
            real.steps.append(Step(["ip", "link", "set", "dev", device, "addrgenmode", "none"]))
        real.steps.append(Step(["ip", "link", "set", "dev", device, "up"]))
    # 4. VLAN devices.
    tops: dict[str, str] = {}
    for link in links:
        vlan = link.get("vlan")
        base = _ifname(link["interface"], "interface")
        if not vlan:
            tops[link["id"]] = base
            continue
        vid = _int(vlan["id"], "VLAN id", 1, 4094)
        device = _ifname(f"{base}.{vid}", "VLAN device")
        argv = ["ip", "link", "add", "link", base, "name", device, "type", "vlan", "id", str(vid)]
        if vlan.get("pcp") is not None:
            pcp = _int(vlan["pcp"], "PCP", 0, 7)
            argv += ["egress-qos-map", *[f"{prio}:{pcp}" for prio in range(8)]]
        real.modules.add("8021q")
        _create(real, device, argv, label(node, "vlan", link["id"]), f"802.1Q VLAN {vid}")
        real.steps.append(Step(["ip", "link", "set", "dev", device, "up"]))
        tops[link["id"]] = device
    # 5. MACsec over the VLAN device (tag in clear) or the port.
    for link in links:
        macsec = link.get("macsec")
        if not macsec:
            continue
        lower = tops[link["id"]]
        device = _ifname(macsec["name"], "MACsec device")
        sci = _hex(macsec["sci"], "MACsec SCI", 16)
        tx_key = keys.get(macsec["txKeyId"])
        if tx_key is None:
            raise VnetError(EXIT_USAGE, f"MACsec key {macsec['txKeyId']!r} is not in the table")
        real.modules.add("macsec")
        _create(real, device, ["ip", "link", "add", "link", lower, "name", device, "type", "macsec", "sci", sci,
                               "cipher", "gcm-aes-128", "encrypt", "on"], label(node, "macsec", link["id"]),
                f"MACsec over {lower}")
        real.steps.append(Step(["ip", "macsec", "add", device, "tx", "sa", "0", "pn", "1", "on", "key",
                                key_id_hex(tx_key["id"]), _hex(tx_key["material"]["hex"], "key material", 32)],
                               device=device, once=True, note="transmit SA (demonstration key)"))
        for rx in macsec["rxKeys"]:
            rx_key = keys.get(rx["keyId"])
            if rx_key is None:
                raise VnetError(EXIT_USAGE, f"MACsec key {rx['keyId']!r} is not in the table")
            rx_sci = _hex(rx["sci"], "MACsec receive SCI", 16)
            real.steps.append(Step(["ip", "macsec", "add", device, "rx", "sci", rx_sci, "on"], device=device, once=True))
            real.steps.append(Step(["ip", "macsec", "add", device, "rx", "sci", rx_sci, "sa", "0", "pn", "1", "on", "key",
                                    key_id_hex(rx_key["id"]), _hex(rx_key["material"]["hex"], "key material", 32)],
                                   device=device, once=True, note="receive SA (demonstration key)"))
        real.steps.append(Step(["ip", "link", "set", "dev", device, "up"]))
        tops[link["id"]] = device
    # 6. Housing bridges (e.g. Zephyr TAP + MACsec device) or redirect attachments (TAP + PRP device).
    if tap is not None:
        _ifname(tap, "--tap")
        if len(own_bridges) != 1:
            raise VnetError(EXIT_USAGE, f"--tap needs exactly one bridge on node {node!r} (table has {len(own_bridges)})")
    for bridge in own_bridges:
        if bridge.get("mode") == "redirect":
            member = _ifname(bridge["members"][0], "redirect member")
            ends = [member] + ([tap] if tap else [])
            if member in adopt and not any(link.get("attachment") and link["interface"] == member for link in links):
                real.steps.append(Step(["ip", "link", "set", "dev", member, "address", adopt[member]], note="adopt the TAP ECU's MAC"))
            for end in ends:
                real.wait_members.append((end, member))
                real.steps.append(Step(["ip", "link", "set", "dev", end, "addrgenmode", "none"], note="wait for member"))
                real.steps.append(Step(["ip", "link", "set", "dev", end, "up"]))
            if tap:
                real.binaries.add("tc")
                for source, target in ((tap, member), (member, tap)):
                    real.steps.append(Step(["tc", "qdisc", "replace", "dev", source, "clsact"]))
                    real.steps.append(Step(["tc", "filter", "replace", "dev", source, "ingress", "pref", "1", "handle", "1",
                                            "matchall", "action", "mirred", "egress", "redirect", "dev", target],
                                           note=f"redirect {source} -> {target}"))
            continue
        device = _ifname(bridge["name"], "bridge")
        real.modules.add("bridge")
        argv = ["ip", "link", "add", "name", device, "type", "bridge"]
        if bridge.get("vlanFiltering"):
            argv += ["vlan_filtering", "1"]
        if bridge.get("forwardPtp"):
            argv += ["group_fwd_mask", PTP_GROUP_FWD_MASK]
        _create(real, device, argv, label(node, "bridge", bridge["id"]), f"housing bridge {bridge['id']}")
        members = list(bridge.get("members", [])) + ([tap] if tap else [])
        for member in members:
            member = _ifname(member, "bridge member")
            real.wait_members.append((member, device))
            real.steps.append(Step(["ip", "link", "set", "dev", member, "master", device], note="wait for member"))
            real.steps.append(Step(["ip", "link", "set", "dev", member, "up"]))
        real.steps.append(Step(["ip", "link", "set", "dev", device, "up"]))
        if bridge.get("ipv4"):
            real.steps.append(Step(["ip", "addr", "replace", _cidr(bridge["ipv4"], "bridge ipv4"), "dev", device]))
    # 7. Addresses on the top-most device.
    for link in links:
        if link.get("ipv4"):
            real.steps.append(Step(["ip", "addr", "replace", _cidr(link["ipv4"], "ipv4"), "dev", tops[link["id"]]]))
    # 8. taprio on the physical port (software mode: flags 0x0).
    for link in links:
        taprio = link.get("taprio")
        if not taprio:
            continue
        device = _ifname(link["interface"], "interface")
        real.modules.add("sch_taprio")
        real.binaries.add("tc")
        argv = ["tc", "qdisc", "replace", "dev", device, "parent", "root", "handle", "100:", "taprio",
                "num_tc", str(_int(taprio["numTc"], "numTc", 1, 8)), "map",
                *[str(_int(tc, "map entry", 0, 15)) for tc in taprio["map"]], "queues",
                *[f"{_int(q['count'], 'queue count', 1, 16)}@{_int(q['offset'], 'queue offset', 0, 15)}" for q in taprio["queues"]],
                "base-time", str(_int(taprio["baseTimeNs"], "baseTimeNs", 0, 2**63 - 1))]
        for entry in taprio["entries"]:
            argv += ["sched-entry", "S", f"{_int(entry['gateMask'], 'gateMask', 1, 255):02x}",
                     str(_int(entry["intervalNs"], "intervalNs", 1, 1_000_000_000))]
        argv += ["flags", "0x0", "clockid", "CLOCK_TAI"]
        real.steps.append(Step(argv, note="taprio software mode: no timing guarantee"))
    # 9. gPTP (one port per node in v0.1).
    ptp_links = [link for link in links if link.get("gptp")]
    if len(ptp_links) > 1:
        raise VnetError(EXIT_USAGE, f"node {node!r} declares gPTP on {len(ptp_links)} ports; v0.1 runs one ptp4l port")
    if ptp_links:
        link = ptp_links[0]
        interface = _ifname(link["interface"], "gPTP interface")
        config_path = str(state_dir / f"ptp4l-{node}.cfg")
        real.files[config_path] = _ptp_config(link["gptp"], interface, ptp_monitor_only)
        real.ptp = ["ptp4l", "-f", config_path, "-i", interface, "-S", "-m", "-q"]
        real.ptp_interface = interface
        real.binaries.add("ptp4l")
    return real


def hub_realization(table: Mapping[str, Any], hub: str) -> tuple[Realization, list[dict[str, Any]], list[list[str]]]:
    """Bridges to create, expected ports (with VLANs) and cangw rules for the hub namespace."""

    real = Realization(node=hub, role="hub")
    bridges = {bridge["id"]: bridge for bridge in table.get("ethernet", {}).get("bridges", []) if bridge["node"] == hub}
    for bridge in bridges.values():
        device = _ifname(bridge["name"], "bridge")
        real.modules.add("bridge")
        argv = ["ip", "link", "add", "name", device, "type", "bridge",
                "vlan_filtering", "1" if bridge.get("vlanFiltering") else "0"]
        if bridge.get("forwardPtp"):
            argv += ["group_fwd_mask", PTP_GROUP_FWD_MASK]
        _create(real, device, argv, label(hub, "bridge", bridge["id"]), f"switch bridge {bridge['id']}")
        real.steps.append(Step(["ip", "link", "set", "dev", device, "up"]))
    ports: list[dict[str, Any]] = []
    for link in table.get("ethernet", {}).get("links", []):
        attachment = link.get("attachment")
        if not attachment or attachment["peerNode"] != hub:
            continue
        bridge = bridges.get(attachment["bridge"])
        if bridge is None:
            raise VnetError(EXIT_USAGE, f"attachment of {link['id']} names unknown hub bridge {attachment['bridge']!r}")
        ports.append({
            "port": _ifname(attachment["peer"], "hub port"), "bridge": bridge["name"], "kind": "ethernet",
            "label": label(hub, "port", link["id"]), "vlanFiltering": bool(bridge.get("vlanFiltering")),
            "vlans": [dict(v) for v in attachment.get("portVlans", [])], "from": f"{link['node']}:{link['interface']}",
        })
    rules: list[list[str]] = []
    for bus in table.get("canBuses", []):
        members = [f"vx-{bus['id']}-{node}" for node in bus.get("nodes", [])]
        for member, node in zip(members, bus.get("nodes", [])):
            ports.append({"port": _ifname(member, "hub CAN port"), "bridge": None, "kind": "can",
                          "label": label(hub, "can-port", f"{bus['id']}-{node}"), "mtu": "72" if bus.get("fd") else "16",
                          "bus": bus["id"], "from": f"{node}:{bus['interface']}"})
        if len(members) > 1:
            real.modules |= {"can_gw", "vxcan"}
            real.binaries.add("cangw")
        for source in members:
            for target in members:
                if source == target:
                    continue
                rules.append(["-s", source, "-d", target, "-e"])
                if bus.get("fd"):
                    rules.append(["-s", source, "-d", target, "-X", "-e"])
    if any(port["vlanFiltering"] for port in ports if port["kind"] == "ethernet"):
        real.binaries.add("bridge")
    return real, ports, rules


def port_steps(port: Mapping[str, Any]) -> list[list[str]]:
    """argv to configure one hub port once it is present."""

    name = port["port"]
    argv: list[list[str]] = [["ip", "link", "set", "dev", name, "alias", port["label"]]]
    if port["kind"] == "can":
        argv += [["ip", "link", "set", "dev", name, "mtu", port["mtu"]], ["ip", "link", "set", "dev", name, "up"]]
        return argv
    argv.append(["ip", "link", "set", "dev", name, "master", port["bridge"]])
    if port["vlanFiltering"]:
        argv.append(["bridge", "vlan", "del", "dev", name, "vid", "1"])
        for vlan in port["vlans"]:
            entry = ["bridge", "vlan", "add", "dev", name, "vid", str(_int(vlan["id"], "port VLAN", 1, 4094))]
            if vlan.get("pvid"):
                entry.append("pvid")
            if vlan.get("untagged"):
                entry.append("untagged")
            argv.append(entry)
    argv.append(["ip", "link", "set", "dev", name, "up"])
    return argv


# --------------------------------------------------------------------------------------
# Execution
# --------------------------------------------------------------------------------------


class Runner:
    """Runs fixed argv lists (never a shell) and records a transcript."""

    def __init__(self, verbose: bool = True) -> None:
        self.verbose = verbose

    def run(self, argv: Sequence[str], *, check: bool = True, quiet: bool = False) -> subprocess.CompletedProcess:
        if self.verbose and not quiet:
            print("+ " + shlex.join(redact(argv)), flush=True)
        try:
            completed = subprocess.run(list(argv), capture_output=True, text=True, timeout=30, check=False)
        except FileNotFoundError as error:
            raise _prerequisite(f"binary {argv[0]!r} is not installed") from error
        if check and completed.returncode != 0:
            raise VnetError(EXIT_FAILED, f"command failed ({completed.returncode}): {shlex.join(redact(argv))}: "
                                         f"{(completed.stderr or completed.stdout).strip()}")
        return completed

    def links(self) -> dict[str, dict[str, Any]]:
        completed = self.run(["ip", "-j", "-d", "link", "show"], quiet=True)
        return {item["ifname"]: item for item in json.loads(completed.stdout or "[]")}


def _cap_net_admin() -> bool:
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("CapEff:"):
                return bool(int(line.split()[1], 16) >> CAP_NET_ADMIN & 1)
    except OSError:
        return False
    return False


def _module_loaded(module: str) -> bool:
    return Path("/sys/module", module).exists()


def check_prerequisites(real: Realization, *, hub_pid: int) -> None:
    """Fail with a named prerequisite before any side effect."""

    if sys.platform != "linux":
        raise _prerequisite("Linux network namespaces (this host is not Linux)")
    if not _cap_net_admin():
        raise _prerequisite("capability CAP_NET_ADMIN in this namespace (run the container with --cap-add NET_ADMIN)")
    for binary in sorted(real.binaries):
        if shutil.which(binary) is None:
            package = {"ip": "iproute2", "bridge": "iproute2", "tc": "iproute2", "cangw": "can-utils", "ptp4l": "linuxptp"}[binary]
            raise _prerequisite(f"binary {binary!r} (package {package})")
    for module in sorted(real.modules):
        if not _module_loaded(module):
            raise _prerequisite(f"kernel module {module!r} is not loaded on the host (modprobe {module})")
    if real.needs_hub_netns:
        try:
            own = os.readlink("/proc/self/ns/net")
            hub = os.readlink(f"/proc/{hub_pid}/ns/net")
        except OSError as error:
            raise _prerequisite(f"access to the hub network namespace /proc/{hub_pid}/ns/net "
                                f"(run with --pid container:<hub>): {error.strerror}") from error
        if own == hub:
            raise _prerequisite(f"PID {hub_pid} shares this network namespace; node-up must run in an ECU "
                                f"container started with --pid container:<hub> (hub is PID {hub_pid})")


def apply_steps(runner: Runner, real: Realization, *, wait_s: float) -> None:
    present = runner.links()
    preexisting: set[str] = set()
    for step in real.steps:
        if step.creates and step.device in present:
            alias = present[step.device].get("ifalias")
            if alias != step.expected_label:
                raise VnetError(EXIT_FAILED, f"device {step.device!r} exists without label {step.expected_label!r} "
                                             f"(alias {alias!r}); refusing to adopt it")
            preexisting.add(step.device)
            print(f"= {step.device} already present with label {step.expected_label}", flush=True)
            continue
        if step.once and step.device in preexisting:
            continue
        if step.note == "wait for member":
            member = step.argv[4]
            deadline = time.monotonic() + wait_s
            while member not in runner.links():
                if time.monotonic() >= deadline:
                    raise VnetError(EXIT_TIMEOUT, f"bridge member {member!r} did not appear within {wait_s:g}s")
                time.sleep(0.2)
        runner.run(step.argv)
        if step.creates:
            present = runner.links()


def _pid_file(state_dir: Path, node: str) -> Path:
    return state_dir / f"ptp4l-{node}.pid"


def _log_file(state_dir: Path, node: str) -> Path:
    return state_dir / f"ptp4l-{node}.log"


def _ptp_pid(state_dir: Path, node: str) -> int | None:
    try:
        pid = int(_pid_file(state_dir, node).read_text().strip())
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except (OSError, ValueError):
        return None
    if not cmdline or Path(cmdline[0].decode(errors="replace")).name != "ptp4l":
        return None
    if f"ptp4l-{node}.cfg".encode() not in b" ".join(cmdline):
        return None
    return pid


def start_ptp(real: Realization, state_dir: Path) -> subprocess.Popen | None:
    if real.ptp is None:
        return None
    if _ptp_pid(state_dir, real.node) is not None:
        print(f"= ptp4l already running (pid {_ptp_pid(state_dir, real.node)})", flush=True)
        return None
    log = _log_file(state_dir, real.node).open("ab")
    print("+ " + shlex.join(real.ptp) + f"  > {_log_file(state_dir, real.node)}", flush=True)
    try:
        child = subprocess.Popen(real.ptp, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                 start_new_session=True)
    except FileNotFoundError as error:
        raise _prerequisite("binary 'ptp4l' (package linuxptp)") from error
    finally:
        log.close()
    _pid_file(state_dir, real.node).write_text(f"{child.pid}\n")
    time.sleep(1.5)
    if child.poll() is not None:
        tail = _log_file(state_dir, real.node).read_text(errors="replace").splitlines()[-5:]
        raise VnetError(EXIT_FAILED, f"ptp4l exited with {child.returncode}: {' | '.join(tail)}")
    return child


def supervise_ptp(real: Realization, state_dir: Path, child: subprocess.Popen | None) -> int:
    """Foreground supervision: restart ptp4l on unexpected exit; stop it on SIGTERM/SIGINT."""

    stopping = {"flag": False}

    def stop(_signum, _frame) -> None:
        stopping["flag"] = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    restarts: list[float] = []
    while not stopping["flag"]:
        if child is None:
            pid = _ptp_pid(state_dir, real.node)
            if pid is None:
                child = start_ptp(real, state_dir)
            time.sleep(0.5)
            continue
        code = child.poll()
        if code is None:
            time.sleep(0.5)
            continue
        now = time.monotonic()
        restarts = [t for t in restarts if now - t < 60] + [now]
        print(f"! ptp4l exited with {code}; restart {len(restarts)} in the last minute", flush=True)
        if len(restarts) > 5:
            print("! ptp4l restart budget exhausted", file=sys.stderr, flush=True)
            return EXIT_FAILED
        time.sleep(1.0)
        child = start_ptp(real, state_dir)
    if child is not None and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
    return EXIT_OK


def stop_ptp(node: str, state_dir: Path) -> None:
    pid = _ptp_pid(state_dir, node)
    if pid is None:
        return
    print(f"+ kill -TERM {pid}  (ptp4l)", flush=True)
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and Path(f"/proc/{pid}").exists():
        try:
            if Path(f"/proc/{pid}/stat").read_text().split()[2] == "Z":
                break
        except OSError:
            break
        time.sleep(0.1)
    else:
        if Path(f"/proc/{pid}").exists():
            os.kill(pid, signal.SIGKILL)
    _pid_file(state_dir, node).unlink(missing_ok=True)


def delete_labelled(runner: Runner, devices: Iterable[tuple[str, str]]) -> None:
    for device, expected in devices:
        present = runner.links()
        if device not in present:
            continue
        alias = present[device].get("ifalias")
        if alias != expected:
            print(f"= {device} not labelled {expected} (alias {alias!r}); left untouched", flush=True)
            continue
        runner.run(["ip", "link", "del", "dev", device])


# --------------------------------------------------------------------------------------
# Hub reconciliation
# --------------------------------------------------------------------------------------


def _cangw_rules(runner: Runner) -> set[tuple[str, ...]]:
    completed = runner.run(["cangw", "-L"], check=False, quiet=True)  # cangw -L exits 36 even on success
    rules: set[tuple[str, ...]] = set()
    for line in completed.stdout.splitlines():
        if line.startswith("cangw -A "):
            rules.add(tuple(line.split("#", 1)[0].split()[2:]))
    return rules


def reconcile_hub(runner: Runner, ports: list[dict[str, Any]], rules: list[list[str]]) -> list[str]:
    """Configure every present port and rule; return the ports still missing."""

    present = runner.links()
    missing: list[str] = []
    for port in ports:
        info = present.get(port["port"])
        if info is None:
            missing.append(port["port"])
            continue
        done = info.get("ifalias") == port["label"] and (
            port["kind"] == "can" or info.get("master") == port["bridge"]) and "UP" in info.get("flags", [])
        if done:
            continue
        print(f"# port {port['port']} from {port['from']} arrived", flush=True)
        for argv in port_steps(port):
            check = argv[:3] != ["bridge", "vlan", "del"]
            runner.run(argv, check=check)
    if rules:
        existing = _cangw_rules(runner)
        present = runner.links()
        for rule in rules:
            if tuple(rule) in existing or rule[1] not in present or rule[3] not in present:
                continue
            runner.run(["cangw", "-A", *rule])
    return missing


def hub_up(table: Mapping[str, Any], args: argparse.Namespace) -> int:
    hub = hub_node(table, args.node)
    real, ports, rules = hub_realization(table, hub)
    check_prerequisites(real, hub_pid=args.hub_pid)
    runner = Runner()
    apply_steps(runner, real, wait_s=0)
    stopping = {"flag": False}

    def stop(_signum, _frame) -> None:
        stopping["flag"] = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    deadline = time.monotonic() + args.wait_s
    reported: tuple[str, ...] | None = None
    while True:
        missing = reconcile_hub(runner, ports, rules)
        if tuple(missing) != reported:
            reported = tuple(missing)
            print(json.dumps({"hub": hub, "ports": len(ports), "missing": missing}), flush=True)
        if stopping["flag"]:
            return EXIT_OK
        if not args.follow:
            if not missing:
                return EXIT_OK
            if time.monotonic() >= deadline:
                print(f"timeout: hub ports not present after {args.wait_s:g}s: {', '.join(missing)}", file=sys.stderr)
                return EXIT_TIMEOUT
        time.sleep(args.poll_ms / 1000.0)


def hub_down(table: Mapping[str, Any], args: argparse.Namespace) -> int:
    hub = hub_node(table, args.node)
    real, _ports, rules = hub_realization(table, hub)
    runner = Runner()
    if rules and shutil.which("cangw"):
        existing = _cangw_rules(runner)
        for rule in rules:
            if tuple(rule) in existing:
                runner.run(["cangw", "-D", *rule], check=False)
    delete_labelled(runner, real.teardown_devices)
    return EXIT_OK


# --------------------------------------------------------------------------------------
# Status
# --------------------------------------------------------------------------------------


def _ptp_summary(state_dir: Path, node: str) -> dict[str, Any]:
    log_path = _log_file(state_dir, node)
    lines = log_path.read_text(errors="replace").splitlines() if log_path.exists() else []
    transitions = [line for line in lines if re.search(r"port \d+.* to [A-Z_]+", line)]
    offsets = [line for line in lines if "master offset" in line or "rms" in line]
    state = None
    if transitions:
        match = re.search(r" to ([A-Z_]+)", transitions[-1])
        state = match.group(1) if match else None
    return {"pid": _ptp_pid(state_dir, node), "log": str(log_path), "portState": state,
            "transitions": transitions[-8:], "lastOffsets": offsets[-5:],
            "clockAdjustRefused": sum(1 for l in lines if "failed to adjust" in l or "Operation not permitted" in l),
            "errors": [l for l in lines if "rror" in l or "fail" in l][-5:]}


def status(table: Mapping[str, Any], args: argparse.Namespace) -> int:
    runner = Runner(verbose=False)
    present = runner.links()
    report: dict[str, Any]
    if args.hub:
        hub = hub_node(table, args.node)
        real, ports, rules = hub_realization(table, hub)
        report = {"role": "hub", "node": hub, "bridges": [], "ports": [], "cangw": []}
        for device, lab in reversed(real.teardown_devices):
            info = present.get(device)
            report["bridges"].append({"device": device, "present": info is not None,
                                      "labelled": bool(info) and info.get("ifalias") == lab})
        for port in ports:
            info = present.get(port["port"]) or {}
            report["ports"].append({"port": port["port"], "from": port["from"], "present": bool(info),
                                    "master": info.get("master"), "up": "UP" in info.get("flags", []),
                                    "labelled": info.get("ifalias") == port["label"]})
        if rules and shutil.which("cangw"):
            existing = _cangw_rules(runner)
            report["cangw"] = [{"rule": " ".join(rule), "installed": tuple(rule) in existing} for rule in rules]
        if shutil.which("bridge"):
            report["bridgeVlans"] = json.loads(runner.run(["bridge", "-j", "vlan", "show"], check=False, quiet=True).stdout or "[]")
    else:
        state_dir = Path(args.state_dir)
        real = node_realization(table, args.node, hub_pid=args.hub_pid, state_dir=state_dir, tap=args.tap)
        report = {"role": "node", "node": args.node, "devices": [], "qdiscs": {}, "macsec": None, "ptp4l": None}
        for device, lab in reversed(real.teardown_devices):
            info = present.get(device) or {}
            addresses = []
            if info:
                addr = json.loads(runner.run(["ip", "-j", "addr", "show", "dev", device], check=False, quiet=True).stdout or "[]")
                addresses = [f"{a['local']}/{a['prefixlen']}" for item in addr for a in item.get("addr_info", []) if a.get("family") == "inet"]
            report["devices"].append({"device": device, "present": bool(info), "labelled": info.get("ifalias") == lab,
                                      "operstate": info.get("operstate"),
                                      "kind": (info.get("linkinfo") or {}).get("info_kind"), "ipv4": addresses})
        for step in real.steps:
            if step.argv[:3] == ["tc", "qdisc", "replace"]:
                device = step.argv[4]
                report["qdiscs"][device] = runner.run(["tc", "qdisc", "show", "dev", device], check=False, quiet=True).stdout.strip()
        if any(step.argv[:2] == ["ip", "macsec"] for step in real.steps):
            report["macsec"] = runner.run(["ip", "macsec", "show"], check=False, quiet=True).stdout.strip()
        if real.ptp is not None:
            report["ptp4l"] = _ptp_summary(state_dir, args.node)
    print(json.dumps(report, indent=2, sort_keys=True))
    return EXIT_OK


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------


def _print_plan(real: Realization, ports: list[dict[str, Any]] | None, rules: list[list[str]] | None, fmt: str) -> None:
    commands: list[dict[str, Any]] = []
    for step in real.steps:
        commands.append({"argv": redact(step.argv), "once": step.once, "note": step.note})
    for path, content in real.files.items():
        commands.append({"write": path, "content": content})
    if real.ptp:
        commands.append({"argv": real.ptp, "note": "started detached (or supervised with --supervise)"})
    for port in ports or []:
        for argv in port_steps(port):
            commands.append({"argv": argv, "note": f"when port {port['port']} appears"})
    for rule in rules or []:
        commands.append({"argv": ["cangw", "-A", *rule], "note": "when both ports are present"})
    if fmt == "json":
        print(json.dumps({"node": real.node, "role": real.role, "modules": sorted(real.modules),
                          "binaries": sorted(real.binaries), "commands": commands}, indent=2))
        return
    print(f"# {real.role} {real.node}: modules {', '.join(sorted(real.modules)) or '-'}; binaries {', '.join(sorted(real.binaries))}")
    for command in commands:
        if "write" in command:
            print(f"# write {command['write']}:")
            print("\n".join("#   " + line for line in command["content"].splitlines()))
            continue
        note = f"    # {command['note']}" if command.get("note") else ""
        print(shlex.join(command["argv"]) + note)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="xcom_vehicle_vnet.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, *, node_required: bool) -> None:
        p.add_argument("--table", required=True, metavar="binding-table.json")
        p.add_argument("--node", required=node_required, metavar="NODE_ID")
        p.add_argument("--hub-pid", type=int, default=1, help="PID whose network namespace is the hub (default 1)")
        p.add_argument("--state-dir", default="/run/xcom-vehicle-vnet", help="ptp4l config, pid and log directory")

    for name in ("node-up", "apply"):
        p = sub.add_parser(name, help="realize this node's links (apply is an alias)")
        common(p, node_required=True)
        p.add_argument("--tap", metavar="IFNAME", help="Zephyr TAP to join the node's housing bridge")
        p.add_argument("--wait-s", type=float, default=30.0, help="wait for bridge members such as the TAP")
        p.add_argument("--supervise", action="store_true", help="stay in the foreground supervising ptp4l")
        p.add_argument("--ptp-monitor-only", action="store_true",
                       help="ptp4l free_running: measure offset/path delay without adjusting the clock "
                            "(containers without CAP_SYS_TIME share the host clock and must not adjust it)")
    for name in ("node-down", "teardown"):
        p = sub.add_parser(name, help="remove this node's labelled devices and stop ptp4l (teardown is an alias)")
        common(p, node_required=True)
        p.add_argument("--tap", metavar="IFNAME")
    p = sub.add_parser("hub-up", help="create switch bridges and attach arriving ports and CAN gateways")
    common(p, node_required=False)
    p.add_argument("--wait-s", type=float, default=60.0, help="wait for all declared ports (exit 4 on timeout)")
    p.add_argument("--follow", action="store_true", help="keep reconciling arriving ports until SIGTERM")
    p.add_argument("--poll-ms", type=int, default=200)
    p = sub.add_parser("hub-down", help="remove labelled hub bridges and declared cangw rules")
    common(p, node_required=False)
    p = sub.add_parser("plan", help="print the exact argv for a node (--node) or the hub (--hub); no side effects")
    common(p, node_required=False)
    p.add_argument("--hub", action="store_true")
    p.add_argument("--tap", metavar="IFNAME")
    p.add_argument("--ptp-monitor-only", action="store_true")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p = sub.add_parser("status", help="JSON status of a node (--node) or the hub (--hub)")
    common(p, node_required=False)
    p.add_argument("--hub", action="store_true")
    p.add_argument("--tap", metavar="IFNAME")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        table = load_table(args.table)
        state_dir = Path(args.state_dir)
        if args.command == "plan":
            if args.hub:
                real, ports, rules = hub_realization(table, hub_node(table, args.node))
                _print_plan(real, ports, rules, args.format)
            else:
                if not args.node:
                    raise VnetError(EXIT_USAGE, "plan needs --node or --hub")
                _print_plan(node_realization(table, args.node, hub_pid=args.hub_pid, state_dir=state_dir, tap=args.tap,
                                             ptp_monitor_only=args.ptp_monitor_only), None, None, args.format)
            return EXIT_OK
        if args.command == "status":
            if not args.hub and not args.node:
                raise VnetError(EXIT_USAGE, "status needs --node or --hub")
            return status(table, args)
        if args.command == "hub-up":
            return hub_up(table, args)
        if args.command == "hub-down":
            return hub_down(table, args)
        real = node_realization(table, args.node, hub_pid=args.hub_pid, state_dir=state_dir, tap=args.tap,
                                ptp_monitor_only=getattr(args, "ptp_monitor_only", False))
        if args.command in ("node-up", "apply"):
            check_prerequisites(real, hub_pid=args.hub_pid)
            if real.files or real.ptp:
                try:
                    state_dir.mkdir(parents=True, exist_ok=True)
                except OSError as error:
                    raise _prerequisite(f"writable state directory {state_dir}: {error.strerror}") from error
            runner = Runner()
            apply_steps(runner, real, wait_s=args.wait_s)
            for path, content in real.files.items():
                Path(path).write_text(content, encoding="utf-8")
            if real.ptp_interface:
                deadline = time.monotonic() + args.wait_s
                while "LOWER_UP" not in runner.links().get(real.ptp_interface, {}).get("flags", []):
                    if time.monotonic() >= deadline:
                        print(f"! {real.ptp_interface} has no carrier after {args.wait_s:g}s (hub port not attached?); "
                              "starting ptp4l anyway, it reports FAULTY until the link comes up", flush=True)
                        break
                    time.sleep(0.2)
            child = start_ptp(real, state_dir)
            if args.supervise and real.ptp:
                return supervise_ptp(real, state_dir, child)
            return EXIT_OK
        stop_ptp(args.node, state_dir)
        delete_labelled(Runner(), real.teardown_devices)
        return EXIT_OK
    except VnetError as error:
        print(f"xcom-vehicle-vnet: {error}", file=sys.stderr)
        return error.code


if __name__ == "__main__":
    raise SystemExit(main())
