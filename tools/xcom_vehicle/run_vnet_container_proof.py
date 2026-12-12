#!/usr/bin/env python3
"""Container proof for xcom_vehicle_vnet.py (capability 026, T022, US4).

Host-side harness (stdlib only, docker CLI with fixed argv, no shell). Topology, following the
unprivileged wiring verified for the AEB twin: a hub container (``--init --network none
--cap-add NET_ADMIN``) whose entrypoint is ``xcom_vehicle_vnet.py hub-up --follow``, and three ECU
housings (fz, vc, cz) started with ``--pid container:<hub> --network none --cap-add NET_ADMIN``
that run ``node-up`` inside themselves. No --privileged, no host network, no sudo; nothing is
created in the host network namespace. Every container carries the label
``xcv-vnet-test=<run>`` and is removed at the end.

Transcripts go to ``specs/026-xcom-vehicle-network-protocols/evidence/slice-b/``; each section
records the exact commands, outputs, exit codes and an automatic ANALYSIS line. Results are
derived from the observed output only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL_DIR = ROOT / "tools" / "xcom_vehicle"
EVIDENCE = ROOT / "specs" / "026-xcom-vehicle-network-protocols" / "evidence" / "slice-b"
TOOL = "/xcv/tool/xcom_vehicle_vnet.py"
TABLE = "/xcv/table/binding-table.json"
NODES = ("fz", "vc", "cz")


class Proof:
    def __init__(self, image: str, run: str) -> None:
        self.image = image
        self.run_id = run
        self.prefix = f"xcv-vnet-test-{run}"
        self.results: dict[str, dict] = {}
        self.section_lines: list[str] = []

    # -- helpers -------------------------------------------------------------------
    def name(self, node: str) -> str:
        return f"{self.prefix}-{node}"

    def sh(self, argv: list[str], *, check: bool = False, timeout: float = 120, record: bool = True) -> subprocess.CompletedProcess:
        completed = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
        if record:
            self.section_lines.append("$ " + " ".join(argv))
            output = (completed.stdout + completed.stderr).rstrip()
            if output:
                self.section_lines.append(output)
            self.section_lines.append(f"[exit {completed.returncode}]")
        if check and completed.returncode != 0:
            self.flush("99-failure.txt")
            raise SystemExit(f"command failed: {' '.join(argv)}\n{completed.stderr}")
        return completed

    def ex(self, node: str, *argv: str, **kwargs) -> subprocess.CompletedProcess:
        return self.sh(["docker", "exec", self.name(node), *argv], **kwargs)

    def background(self, node: str, *argv: str) -> tuple[list[str], subprocess.Popen]:
        command = ["docker", "exec", self.name(node), *argv]
        return command, subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def collect(self, item: tuple[list[str], subprocess.Popen], timeout: float = 30) -> str:
        command, process = item
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()
        self.section_lines.append("$ " + " ".join(command) + "   (background)")
        self.section_lines.append(output.rstrip())
        self.section_lines.append(f"[exit {process.returncode}]")
        return output

    def note(self, text: str) -> None:
        self.section_lines.append(text)

    def flush(self, filename: str) -> None:
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        (EVIDENCE / filename).write_text("\n".join(self.section_lines) + "\n", encoding="utf-8")
        self.section_lines = []

    def tool(self, node: str, *argv: str, **kwargs) -> subprocess.CompletedProcess:
        return self.ex(node, "python3", TOOL, *argv, "--table", TABLE, **kwargs)

    # -- phases -----------------------------------------------------------------------
    def environment(self, table_path: Path) -> None:
        self.note(f"# run {self.run_id} at {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
        self.sh(["uname", "-srmo"])
        self.sh(["docker", "version", "--format", "client {{.Client.Version}} server {{.Server.Version}}"])
        self.sh(["docker", "image", "inspect", "--format", "{{.Id}} {{.RepoTags}}", self.image])
        modules = {line.split()[0] for line in Path("/proc/modules").read_text().splitlines()}
        wanted = ["8021q", "macsec", "hsr", "veth", "bridge", "vxcan", "can_gw", "can_raw", "sch_taprio"]
        self.note("host /proc/modules (read-only): " + ", ".join(f"{m}={'loaded' if m in modules else 'ABSENT'}" for m in wanted))
        tool_sha = hashlib.sha256((TOOL_DIR / "xcom_vehicle_vnet.py").read_bytes()).hexdigest()
        table = json.loads(table_path.read_text())
        self.note(f"tool sha256 {tool_sha}")
        self.note(f"binding table {table_path.name} sha256 {hashlib.sha256(table_path.read_bytes()).hexdigest()} digest {table['digest']}")
        host_links = self.sh(["ip", "-br", "link", "show"], record=False).stdout.splitlines()
        self.host_links_before = sorted(line.split()[0] for line in host_links)
        self.note(f"host network interfaces before: {len(self.host_links_before)}")
        self.flush("00-environment.txt")

    def start(self, table_dir: Path) -> None:
        mounts = ["-v", f"{TOOL_DIR}:/xcv/tool:ro", "-v", f"{table_dir}:/xcv/table:ro"]
        label = ["--label", f"xcv-vnet-test={self.run_id}"]
        self.sh(["docker", "run", "-d", "--name", self.name("hub"), "--init", "--network", "none", "--cap-add", "NET_ADMIN",
                 *label, *mounts, self.image, "python3", TOOL, "hub-up", "--table", TABLE, "--follow"], check=True)
        for node in NODES:
            self.sh(["docker", "run", "-d", "--name", self.name(node), "--pid", f"container:{self.name('hub')}",
                     "--network", "none", "--cap-add", "NET_ADMIN", *label, *mounts, self.image, "sleep", "infinity"],
                    check=True)
        self.ex("vc", "ps", "-o", "pid,comm", "-p", "1")
        self.ex("vc", "id")
        self.flush("05-containers.txt")
        for node in NODES:
            result = self.tool(node, "node-up", "--node", node)
            self.results.setdefault("node-up", {})[node] = result.returncode
            self.flush(f"10-node-up-{node}.txt")
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            logs = self.sh(["docker", "logs", self.name("hub")], record=False)
            if '"missing": []' in logs.stdout:
                break
            time.sleep(0.5)
        self.sh(["docker", "logs", self.name("hub")])
        self.results["hub-up"] = {"allPortsAttached": '"missing": []' in logs.stdout}
        self.flush("11-hub-up.txt")
        self.tool("hub", "status", "--hub")
        self.flush("12-status-hub.json.txt")

    def vlan(self) -> None:
        self.note("# VLAN: fz (eth-bb.10, 10.77.10.10) <-> vc (eth-bb.10, 10.77.10.30) through hub br-bb (vlan_filtering).")
        self.ex("hub", "bridge", "vlan", "show")
        on_wire = self.background("hub", "timeout", "8", "tcpdump", "-i", "h-fz-bb", "-e", "-nn", "-l", "-c", "6", "vlan", "and", "icmp")
        at_cz = self.background("cz", "timeout", "8", "tcpdump", "-i", "eth-bb", "-e", "-nn", "-l", "vlan", "10")
        time.sleep(1.5)
        ping = self.ex("fz", "ping", "-c", "3", "-W", "1", "10.77.10.30")
        wire = self.collect(on_wire)
        cz = self.collect(at_cz)
        self.note("# Negative: fz temporarily adds VLAN 20 (not a member on hub port h-fz-bb) and pings cz 10.77.20.40.")
        self.ex("fz", "ip", "link", "add", "link", "eth-bb", "name", "probe.20", "type", "vlan", "id", "20")
        self.ex("fz", "ip", "addr", "add", "10.77.20.99/24", "dev", "probe.20")
        self.ex("fz", "ip", "link", "set", "dev", "probe.20", "up")
        negative = self.ex("fz", "ping", "-c", "3", "-W", "1", "10.77.20.40")
        self.ex("fz", "ip", "link", "del", "dev", "probe.20")
        ok = " 0% packet loss" in ping.stdout and "vlan 10" in wire and "vlan 10" not in cz and "100% packet loss" in negative.stdout
        self.results["vlan"] = {"pingVlan10": " 0% packet loss" in ping.stdout, "taggedOnHubPort": "vlan 10" in wire,
                                "vlan10AbsentAtCz": "vlan 10" not in cz,
                                "vlan20BlockedForNonMember": "100% packet loss" in negative.stdout, "worked": ok}
        self.note("ANALYSIS: " + json.dumps(self.results["vlan"]))
        self.flush("20-vlan.txt")

    def macsec(self) -> None:
        self.note("# MACsec GCM-AES-128 on VLAN 20: vc ms20 (10.77.20.30) <-> cz ms20 (10.77.20.40); ICMP pattern 'XCOM' (58434f4d).")
        wire = self.background("hub", "timeout", "8", "tcpdump", "-i", "h-cz-bb", "-e", "-nn", "-l", "-x", "-c", "6", "vlan", "20")
        inner = self.background("cz", "timeout", "8", "tcpdump", "-i", "ms20", "-nn", "-l", "-x", "-c", "4", "icmp")
        time.sleep(1.5)
        ping = self.ex("vc", "ping", "-c", "3", "-W", "1", "-p", "58434f4d", "-s", "48", "10.77.20.40")
        wire_text = self.collect(wire)
        inner_text = self.collect(inner)
        self.ex("vc", "ip", "-s", "macsec", "show", "ms20")
        self.ex("cz", "ip", "-s", "macsec", "show", "ms20")

        def hex_stream(text: str) -> str:
            return "".join(part for line in text.splitlines() if line.strip().startswith("0x")
                           for part in line.split(":", 1)[1].split())

        ok_ping = " 0% packet loss" in ping.stdout
        ether = "0x88e5" in wire_text.lower() or "macsec" in wire_text.lower()
        plain_on_wire = "58434f4d" in hex_stream(wire_text)
        plain_inside = "58434f4d" in hex_stream(inner_text)
        self.results["macsec"] = {"ping": ok_ping, "ethertype88e5OnWire": ether, "plaintextPatternOnWire": plain_on_wire,
                                  "plaintextPatternOnMacsecDevice": plain_inside,
                                  "worked": ok_ping and ether and not plain_on_wire and plain_inside}
        self.note("ANALYSIS: " + json.dumps(self.results["macsec"]))
        self.flush("30-macsec.txt")

    def prp(self) -> None:
        self.note("# PRP (hsr proto 1): fz prp0 (10.77.30.10) <-> vc prp0 (10.77.30.30) over LAN A (br-a) and LAN B (br-b).")
        self.ex("fz", "ip", "-d", "link", "show", "dev", "prp0")
        pinger = self.background("fz", "ping", "-i", "0.05", "-c", "300", "-W", "1", "10.77.30.30")
        time.sleep(3)
        self.note(f"# t+3s: LAN A cable at fz down")
        self.ex("fz", "ip", "link", "set", "dev", "eth-a", "down")
        time.sleep(4)
        self.ex("fz", "ip", "link", "set", "dev", "eth-a", "up")
        time.sleep(1)
        self.note("# t+8s: LAN B cable at fz down")
        self.ex("fz", "ip", "link", "set", "dev", "eth-b", "down")
        time.sleep(4)
        self.ex("fz", "ip", "link", "set", "dev", "eth-b", "up")
        output = self.collect(pinger, timeout=30)
        summary = next((line for line in output.splitlines() if "packet loss" in line), "")
        received = int(summary.split(",")[1].split()[0]) if summary else 0
        self.results["prp"] = {"summary": summary, "received": received, "transmitted": 300,
                               "worked": received >= 297}
        self.note("ANALYSIS: " + json.dumps(self.results["prp"]))
        self.flush("40-prp.txt")

    def taprio(self) -> None:
        self.note("# taprio on vc eth-bb (4 tx queues), software mode (flags 0x0): installed and passing traffic; NO timing guarantee.")
        shown = self.ex("vc", "tc", "qdisc", "show", "dev", "eth-bb")
        self.ex("vc", "tc", "-s", "qdisc", "show", "dev", "eth-bb")
        self.results["taprio"] = {"installed": "taprio 100:" in shown.stdout,
                                  "worked": "taprio 100:" in shown.stdout,
                                  "timingGuarantee": False}
        self.note("ANALYSIS: " + json.dumps(self.results["taprio"]))
        self.flush("50-taprio.txt")

    def gptp(self) -> None:
        self.note("# gPTP: vc grandmaster, cz slave, L2 P2P with 01:80:C2:00:00:0E via hub br-bb group_fwd_mask 0x4000,")
        self.note("# native VLAN 99 (pvid untagged) on h-vc-bb and h-cz-bb only; software timestamps; no CAP_SYS_TIME.")
        time.sleep(20)
        self.tool("vc", "status", "--node", "vc")
        status = self.tool("cz", "status", "--node", "cz")
        self.ex("vc", "tail", "-n", "25", "/run/xcom-vehicle-vnet/ptp4l-vc.log")
        log = self.ex("cz", "tail", "-n", "60", "/run/xcom-vehicle-vnet/ptp4l-cz.log")
        full = self.ex("cz", "cat", "/run/xcom-vehicle-vnet/ptp4l-cz.log", record=False).stdout
        default = {
            "toUncalibrated": "to UNCALIBRATED" in full,
            "uncalibratedToSlave": "UNCALIBRATED to SLAVE" in full,
            "asCapableOrForeignMaster": "new foreign master" in full,
            "rmsLines": [line for line in full.splitlines() if " rms " in line][-3:],
            "clockAdjustRefusedLines": sum(1 for l in full.splitlines() if "failed to adjust" in l or "Operation not permitted" in l),
        }
        self.note("# Second pass: restart the cz slave in explicit monitor-only mode (free_running 1): it measures")
        self.note("# offset and path delay but never adjusts the clock shared with the host.")
        # All ECU housings share the hub PID namespace: match cz's own config path, never `pkill -x ptp4l`.
        self.ex("cz", "pkill", "-f", "ptp4l-cz.cfg")
        time.sleep(1)
        self.ex("cz", "mv", "/run/xcom-vehicle-vnet/ptp4l-cz.log", "/run/xcom-vehicle-vnet/ptp4l-cz.default.log")
        self.tool("cz", "node-up", "--node", "cz", "--ptp-monitor-only")
        started = time.monotonic()
        while time.monotonic() - started < 60:
            current = self.ex("cz", "cat", "/run/xcom-vehicle-vnet/ptp4l-cz.log", record=False).stdout
            if sum(1 for line in current.splitlines() if "master offset" in line) >= 8:
                break
            time.sleep(2)
        self.note(f"# waited {time.monotonic() - started:.0f}s for monitor-only offsets")
        monitor_log = self.ex("cz", "tail", "-n", "40", "/run/xcom-vehicle-vnet/ptp4l-cz.log").stdout
        offsets = [line for line in monitor_log.splitlines() if "master offset" in line]
        self.results["gptp"] = {
            "defaultMode": default,
            "monitorOnly": {"offsetLines": len(offsets), "lastOffsets": offsets[-3:]},
            "synchronizedState": default["uncalibratedToSlave"],
            "worked": False if not default["uncalibratedToSlave"] else True,
            "partial": default["toUncalibrated"] and bool(offsets),
        }
        self.note("ANALYSIS: " + json.dumps(self.results["gptp"]))
        del status, log
        self.flush("60-gptp.txt")

    def can(self) -> None:
        self.note("# CAN FD bus ch: vxcan cables can_ch <-> vx-ch-<node>, hub cangw classic (-e) and FD (-X -e) rules.")
        self.ex("hub", "cangw", "-L")
        at_vc = self.background("vc", "timeout", "6", "candump", "-n", "2", "can_ch")
        at_cz = self.background("cz", "timeout", "6", "candump", "-n", "2", "can_ch")
        time.sleep(1.5)
        payload = "".join(f"{i:02x}" for i in range(32))
        self.ex("fz", "cansend", "can_ch", "00000200##1" + payload)
        self.ex("fz", "cansend", "can_ch", "100#1122334455667788")
        vc_out = self.collect(at_vc)
        cz_out = self.collect(at_cz)
        fd_ok = all("00000200  [32]" in out for out in (vc_out, cz_out))
        classic_ok = all("100   [8]" in out for out in (vc_out, cz_out))
        self.results["can"] = {"fd32ReceivedAtVcAndCz": fd_ok, "classicReceivedAtVcAndCz": classic_ok, "worked": fd_ok and classic_ok}
        self.note("ANALYSIS: " + json.dumps(self.results["can"]))
        self.flush("70-can.txt")

    def idempotency(self) -> None:
        again = self.tool("vc", "node-up", "--node", "vc")
        ping = self.ex("fz", "ping", "-c", "2", "-W", "1", "10.77.10.30")
        self.results["idempotentUp"] = {"rc": again.returncode, "skipped": again.stdout.count("already present"),
                                        "worked": again.returncode == 0 and " 0% packet loss" in ping.stdout}
        self.note("ANALYSIS: " + json.dumps(self.results["idempotentUp"]))
        self.flush("80-idempotency.txt")

    def prerequisites(self, table_dir: Path) -> None:
        mounts = ["-v", f"{TOOL_DIR}:/xcv/tool:ro", "-v", f"{table_dir}:/xcv/table:ro"]
        label = ["--label", f"xcv-vnet-test={self.run_id}"]
        self.note("# (a) ECU housing without CAP_NET_ADMIN")
        a = self.sh(["docker", "run", "--rm", *label, "--pid", f"container:{self.name('hub')}", "--network", "none", *mounts,
                     self.image, "python3", TOOL, "node-up", "--table", TABLE, "--node", "cz"])
        self.note("# (b) ECU housing with CAP_NET_ADMIN but its own PID namespace (no --pid container:<hub>)")
        b = self.sh(["docker", "run", "--rm", *label, "--init", "--network", "none", "--cap-add", "NET_ADMIN", *mounts,
                     self.image, "python3", TOOL, "node-up", "--table", TABLE, "--node", "cz"])
        self.results["prerequisites"] = {"noNetAdminExit": a.returncode, "noHubPidNsExit": b.returncode,
                                         "worked": a.returncode == 3 and b.returncode == 3}
        self.note("ANALYSIS: " + json.dumps(self.results["prerequisites"]))
        self.flush("85-prerequisites.txt")

    def teardown(self) -> None:
        for node in NODES:
            self.tool(node, "node-down", "--node", node)
            self.ex(node, "ip", "-br", "link", "show")
        self.tool("hub", "hub-down")
        hub_links = self.ex("hub", "ip", "-br", "link", "show")
        rules = self.ex("hub", "cangw", "-L")
        leftovers = [line for line in hub_links.stdout.splitlines() if not line.startswith("lo ")]
        self.results["teardown"] = {"hubLinksLeft": leftovers, "cangwRulesLeft": rules.stdout.count("cangw -A"),
                                    "worked": not leftovers and rules.stdout.count("cangw -A") == 0}
        self.note("ANALYSIS: " + json.dumps(self.results["teardown"]))
        self.flush("90-teardown.txt")

    def cleanup(self) -> None:
        names = [self.name(n) for n in ("fz", "vc", "cz", "hub")]
        self.sh(["docker", "rm", "-f", *names])
        left = self.sh(["docker", "ps", "-a", "--filter", f"label=xcv-vnet-test={self.run_id}", "--format", "{{.Names}}"])
        host_links = sorted(line.split()[0] for line in self.sh(["ip", "-br", "link", "show"], record=False).stdout.splitlines())
        added = sorted(set(host_links) - set(self.host_links_before))
        self.note(f"host network interfaces after: {len(host_links)}; added during run: {added}")
        self.results["cleanup"] = {"containersLeft": left.stdout.split(), "hostInterfacesAdded": added}
        self.flush("95-cleanup.txt")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--table", required=True, help="binding-table.json compiled from the fixture")
    parser.add_argument("--image", default="aeb-twin-housing:v1")
    args = parser.parse_args()
    if shutil.which("docker") is None:
        print("docker CLI not found", file=sys.stderr)
        return 3
    run = secrets.token_hex(3)
    table_dir = EVIDENCE / "table"
    table_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.table, table_dir / "binding-table.json")
    proof = Proof(args.image, run)
    try:
        proof.environment(table_dir / "binding-table.json")
        proof.start(table_dir)
        proof.vlan()
        proof.macsec()
        proof.prp()
        proof.taprio()
        proof.can()
        proof.gptp()
        proof.idempotency()
        proof.prerequisites(table_dir)
        proof.teardown()
    finally:
        proof.cleanup()
        summary = {"run": run, "image": args.image, "results": proof.results}
        (EVIDENCE / "00-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
