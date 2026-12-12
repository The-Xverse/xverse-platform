"""Side-effect-free tests for xcom_vehicle_vnet.py (capability 026, T022).

The binding table is compiled from the repository fixture with ``xverse_xdl.xcom_vehicle_plan``.
Nothing here touches a network namespace: only argv derivation, labels, prerequisite failures
and table integrity are checked. The live proof is ``run_vnet_container_proof.py``.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "xcom_vehicle"
spec = importlib.util.spec_from_file_location("xcom_vehicle_vnet", Path(__file__).with_name("xcom_vehicle_vnet.py"))
vnet = importlib.util.module_from_spec(spec)
sys.modules["xcom_vehicle_vnet"] = vnet
spec.loader.exec_module(vnet)


@pytest.fixture(scope="module")
def table_path(tmp_path_factory) -> Path:
    from xverse_xdl.xcom_vehicle_plan import compile_files, write_outputs

    result = compile_files([FIXTURES / n for n in ("profile.xdl.yaml", "system.xdl.yaml", "deployment.xdl.yaml")],
                           name="zonal_twin")
    out = tmp_path_factory.mktemp("table")
    write_outputs(result, out)
    return out / "binding-table.json"


@pytest.fixture(scope="module")
def table(table_path: Path) -> dict:
    return vnet.load_table(table_path)


def argvs(real) -> list[list[str]]:
    return [step.argv for step in real.steps]


def test_vc_node_plan_has_exact_fixed_argv(table: dict, tmp_path: Path) -> None:
    real = vnet.node_realization(table, "vc", hub_pid=1, state_dir=tmp_path)
    commands = argvs(real)
    assert ["ip", "link", "add", "eth-bb", "numtxqueues", "4", "type", "veth", "peer", "name", "h-vc-bb", "netns", "1"] in commands
    assert ["ip", "link", "add", "can_ch", "type", "vxcan", "peer", "name", "vx-ch-vc", "netns", "1"] in commands
    assert ["ip", "link", "add", "name", "prp0", "type", "hsr", "slave1", "eth-a", "slave2", "eth-b", "proto", "1"] in commands
    assert ["ip", "link", "add", "link", "eth-bb.20", "name", "ms20", "type", "macsec", "sci", "0000000000001e30",
            "cipher", "gcm-aes-128", "encrypt", "on"] in commands
    taprio = next(c for c in commands if c[:2] == ["tc", "qdisc"])
    assert taprio[-4:] == ["flags", "0x0", "clockid", "CLOCK_TAI"]
    assert taprio[taprio.index("sched-entry"):taprio.index("flags")] == ["sched-entry", "S", "01", "800000", "sched-entry", "S", "02", "200000"]
    assert ["ip", "addr", "replace", "10.77.20.30/24", "dev", "ms20"] in commands
    assert real.ptp == ["ptp4l", "-f", str(tmp_path / "ptp4l-vc.cfg"), "-i", "eth-bb", "-S", "-m", "-q"]
    config = real.files[str(tmp_path / "ptp4l-vc.cfg")]
    assert "time_stamping           software" in config and "p2p_dst_mac             01:80:C2:00:00:0E" in config
    assert "free_running" not in config
    assert all(isinstance(arg, str) for command in commands for arg in command)
    assert real.modules == {"8021q", "can_raw", "hsr", "macsec", "sch_taprio", "veth", "vxcan"}


def test_creation_order_and_reverse_teardown(table: dict, tmp_path: Path) -> None:
    real = vnet.node_realization(table, "vc", hub_pid=1, state_dir=tmp_path)
    created = [step.device for step in real.steps if step.creates]
    assert created.index("eth-a") < created.index("prp0") and created.index("eth-bb.20") < created.index("ms20")
    assert [device for device, _ in real.teardown_devices] == list(reversed(created))
    assert all(lab.startswith("xcv:vc:") for _, lab in real.teardown_devices)


def test_monitor_only_sets_free_running(table: dict, tmp_path: Path) -> None:
    real = vnet.node_realization(table, "cz", hub_pid=1, state_dir=tmp_path, ptp_monitor_only=True)
    config = real.files[str(tmp_path / "ptp4l-cz.cfg")]
    assert "free_running            1" in config and "clientOnly              1" in config


def test_hub_plan_ports_vlans_and_cangw_rules(table: dict) -> None:
    real, ports, rules = vnet.hub_realization(table, vnet.hub_node(table))
    assert ["ip", "link", "add", "name", "br-bb", "type", "bridge", "vlan_filtering", "1", "group_fwd_mask", "0x4000"] in argvs(real)
    vc_port = next(p for p in ports if p["port"] == "h-vc-bb")
    steps = vnet.port_steps(vc_port)
    assert ["bridge", "vlan", "add", "dev", "h-vc-bb", "vid", "99", "pvid", "untagged"] in steps
    assert ["ip", "link", "set", "dev", "h-vc-bb", "master", "br-bb"] in steps
    assert ["-s", "vx-ch-cz", "-d", "vx-ch-vc", "-X", "-e"] in rules and ["-s", "vx-ch-cz", "-d", "vx-ch-vc", "-e"] in rules
    assert len(rules) == 12  # 3 nodes x 2 directions x (classic + FD)


def test_switch_node_is_rejected_for_node_up(table: dict, tmp_path: Path) -> None:
    with pytest.raises(vnet.VnetError) as caught:
        vnet.node_realization(table, "hub", hub_pid=1, state_dir=tmp_path)
    assert caught.value.code == vnet.EXIT_USAGE


def test_missing_module_is_a_named_prerequisite(table: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = vnet.node_realization(table, "cz", hub_pid=1, state_dir=tmp_path)
    real.needs_hub_netns = False
    real.binaries = set()
    monkeypatch.setattr(vnet, "_cap_net_admin", lambda: True)
    monkeypatch.setattr(vnet, "_module_loaded", lambda name: name != "8021q")
    with pytest.raises(vnet.VnetError) as caught:
        vnet.check_prerequisites(real, hub_pid=1)
    assert caught.value.code == vnet.EXIT_PREREQUISITE
    assert "kernel module '8021q'" in str(caught.value)


def test_missing_net_admin_is_a_named_prerequisite(table: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = vnet.node_realization(table, "cz", hub_pid=1, state_dir=tmp_path)
    monkeypatch.setattr(vnet, "_cap_net_admin", lambda: False)
    with pytest.raises(vnet.VnetError) as caught:
        vnet.check_prerequisites(real, hub_pid=1)
    assert caught.value.code == vnet.EXIT_PREREQUISITE and "CAP_NET_ADMIN" in str(caught.value)


def test_tampered_table_is_rejected(table_path: Path, tmp_path: Path) -> None:
    data = json.loads(table_path.read_text())
    data["ethernet"]["links"][0]["interface"] = "eth0; reboot"
    tampered = tmp_path / "t.json"
    tampered.write_text(json.dumps(data))
    with pytest.raises(vnet.VnetError) as caught:
        vnet.load_table(tampered)
    assert caught.value.code == vnet.EXIT_USAGE and "digest" in str(caught.value)


def test_interface_names_are_validated_before_argv(table: dict, tmp_path: Path) -> None:
    import copy

    bad = copy.deepcopy(table)
    bad["ethernet"]["links"][0]["interface"] = "eth0 up"
    with pytest.raises(vnet.VnetError):
        vnet.node_realization(bad, bad["ethernet"]["links"][0]["node"], hub_pid=1, state_dir=tmp_path)


def test_plan_cli_has_no_side_effects(table_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    state = tmp_path / "state"
    assert vnet.main(["plan", "--table", str(table_path), "--node", "fz", "--state-dir", str(state), "--format", "json"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["node"] == "fz" and not state.exists()
    assert not any("shell" in json.dumps(c) for c in plan["commands"])


def test_tool_imports_only_stdlib() -> None:
    import ast

    tree = ast.parse(Path(__file__).with_name("xcom_vehicle_vnet.py").read_text())
    for node in ast.walk(tree):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
            [node.module] if isinstance(node, ast.ImportFrom) else [])
        for name in names:
            assert name.split(".")[0] in sys.stdlib_module_names, name
    assert "shell=True" not in Path(__file__).with_name("xcom_vehicle_vnet.py").read_text()


def test_redirect_attachment_adopts_ecu_mac_on_prp_slaves(table: dict, tmp_path: Path) -> None:
    """IF-005: a TAP ECU behind PRP is wired with tc redirect and owns the PRP identity."""
    import copy
    changed = copy.deepcopy(table)
    changed["ethernet"]["bridges"].append({"id": "fz-ecu", "node": "fz", "name": "br-ecu", "vlanFiltering": False,
                                           "forwardPtp": False, "members": ["prp0"], "ipv4": None, "ports": [],
                                           "mode": "redirect", "adoptMac": "02:00:5e:0a:0a:0a"})
    real = vnet.node_realization(changed, "fz", hub_pid=1, state_dir=tmp_path, tap="zeth")
    plan = argvs(real)
    prp = plan.index(["ip", "link", "add", "name", "prp0", "type", "hsr", "slave1", "eth-a", "slave2", "eth-b", "proto", "1"])
    for slave in ("eth-a", "eth-b"):
        assert plan.index(["ip", "link", "set", "dev", slave, "address", "02:00:5e:0a:0a:0a"]) < prp
    assert plan.index(["ip", "link", "set", "dev", "prp0", "addrgenmode", "none"]) < plan.index(["ip", "link", "set", "dev", "prp0", "up"])
    assert ["tc", "filter", "replace", "dev", "zeth", "ingress", "pref", "1", "handle", "1", "matchall",
            "action", "mirred", "egress", "redirect", "dev", "prp0"] in plan
    assert ["tc", "filter", "replace", "dev", "prp0", "ingress", "pref", "1", "handle", "1", "matchall",
            "action", "mirred", "egress", "redirect", "dev", "zeth"] in plan
    assert not any(argv[:3] == ["ip", "link", "add"] and "bridge" in argv for argv in plan)


def test_macsec_key_material_is_redacted_in_output(table: dict, table_path: Path, tmp_path: Path,
                                                   capsys: pytest.CaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    """RF-013: key material never reaches stdout/stderr; the executed argv keeps it."""
    secrets = [key["material"]["hex"] for key in table["keys"] if key["purpose"] == "macsec"]
    assert secrets
    real = vnet.node_realization(table, "vc", hub_pid=1, state_dir=tmp_path)
    keyed = [argv for argv in argvs(real) if argv[:2] == ["ip", "macsec"] and "key" in argv]
    assert keyed and all(argv[argv.index("key") + 2] in secrets for argv in keyed)  # executed argv unchanged
    assert all(vnet.redact(argv)[argv.index("key") + 2] == "<redacted>" for argv in keyed)
    assert vnet.redact(["ip", "link", "set", "dev", "ms20", "up"]) == ["ip", "link", "set", "dev", "ms20", "up"]

    for fmt in ("text", "json"):
        assert vnet.main(["plan", "--table", str(table_path), "--node", "vc", "--state-dir", str(tmp_path / "s"),
                          "--format", fmt]) == 0
        out = capsys.readouterr()
        assert "<redacted>" in out.out
        assert not any(secret in out.out + out.err for secret in secrets), fmt

    # Command echo and failure messages of the runner are redacted; subprocess receives the real argv.
    seen: list[list[str]] = []

    def fake_run(argv, **_kwargs):
        seen.append(list(argv))
        return vnet.subprocess.CompletedProcess(argv, 2, "", "RTNETLINK answers: Operation not permitted")

    monkeypatch.setattr(vnet.subprocess, "run", fake_run)
    runner = vnet.Runner(verbose=True)
    with pytest.raises(vnet.VnetError) as caught:
        runner.run(keyed[0])
    out = capsys.readouterr()
    assert seen == [keyed[0]]
    assert "<redacted>" in out.out and "<redacted>" in str(caught.value)
    assert not any(secret in out.out + out.err + str(caught.value) for secret in secrets)
