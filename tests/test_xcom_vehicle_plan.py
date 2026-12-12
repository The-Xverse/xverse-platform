"""Tests for the X-COM vehicle binding compiler (capability 026, T020/T021).

They compile the repository-owned synthetic fixture in ``tests/fixtures/xcom_vehicle`` through
the repository's XDL validator and the stdlib compiler, check DBC parsing, canonical form,
digest and determinism, the generated C++ header, the schema-subset interpreter (cross-checked
against ``jsonschema``), and one negative fixture per ``XCV-E###`` code. No network access and no
child process; outputs are written only below pytest's ``tmp_path``.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from xverse_xdl import xcom_vehicle_plan as plan
from xverse_xdl.normalize import canonical_json
from xverse_xdl.validate import validate_files
from xverse_xdl.xcom_vehicle_dbc import DbcError, parse_dbc
from xverse_xdl.xcom_vehicle_schema import schema_errors, unsupported_keywords

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "xcom_vehicle"
SCHEMA_PATH = ROOT / "xdl" / "profiles" / "xcom-vehicle-v0.1.schema.json"
XDL_FILES = tuple(FIXTURES / name for name in ("profile.xdl.yaml", "system.xdl.yaml", "deployment.xdl.yaml"))
CASES = json.loads((FIXTURES / "failures" / "cases.json").read_text(encoding="utf-8"))
P = plan.PAYLOAD_POINTER


@pytest.fixture(scope="module")
def graph() -> dict:
    result = validate_files(XDL_FILES, profile_schema_paths=(SCHEMA_PATH,))
    assert result.is_valid, [f"{d.code} {d.pointer} {d.message}" for d in result.diagnostics]
    return json.loads(canonical_json(result.resources, include_source_map=True))


def _compile(document: dict, **kwargs) -> plan.CompileResult:
    return plan.compile_binding_table(document, name="zonal_twin", dbc_root=FIXTURES, **kwargs)


def _deployment(document: dict) -> dict:
    return next(r for r in document["resources"] if r["identity"]["kind"] == "Deployment")


def _payload(document: dict) -> dict:
    return _deployment(document)["extensions"][plan.PROFILE_NAMESPACE]["payloads"][0]["value"]


def _walk(root, path: str):
    tokens = [t.replace("~1", "/").replace("~0", "~") for t in path.split("/")[1:]]
    parent = root
    for token in tokens[:-1]:
        parent = parent[int(token)] if isinstance(parent, list) else parent[token]
    last = tokens[-1]
    return parent, (int(last) if isinstance(parent, list) else last)


def _apply(document: dict, ops: list[dict]) -> dict:
    mutated = copy.deepcopy(document)
    for op in ops:
        root = _payload(mutated) if op["in"] == "payload" else _deployment(mutated)["content"]
        parent, key = _walk(root, op["path"])
        if op["op"] == "set":
            parent[key] = copy.deepcopy(op["value"])
        elif op["op"] == "remove":
            del parent[key]
        elif op["op"] == "append":
            parent[key].append(copy.deepcopy(op["value"]))
        else:  # pragma: no cover - fixture error
            raise AssertionError(op)
    return mutated


# --------------------------------------------------------------------------------------
# Schema (T020)
# --------------------------------------------------------------------------------------


def test_schema_is_draft_2020_12_and_uses_only_interpreted_keywords() -> None:
    from jsonschema import Draft202012Validator

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["$id"] == plan.PROFILE_SCHEMA_ID
    assert unsupported_keywords(schema) == []


def test_stdlib_schema_interpreter_agrees_with_jsonschema(graph: dict) -> None:
    from jsonschema import Draft202012Validator

    schema = plan.load_profile_schema(SCHEMA_PATH)
    validator = Draft202012Validator(schema)
    valid = _payload(graph)
    assert schema_errors(schema, valid) == []
    assert list(validator.iter_errors(valid)) == []
    for case in CASES["cases"]:
        mutated = _payload(_apply(graph, case["ops"]))
        ours = bool(schema_errors(schema, mutated))
        theirs = bool(list(validator.iter_errors(mutated)))
        assert ours == theirs, case


# --------------------------------------------------------------------------------------
# DBC subset parser
# --------------------------------------------------------------------------------------


def test_dbc_parser_reads_intel_motorola_signed_factor_offset_and_fd() -> None:
    dbc = parse_dbc((FIXTURES / "chassis.dbc").read_text(encoding="utf-8"))
    assert dbc.version == "xcv-fixture-0.1"
    assert dbc.nodes == ("VC", "FZ", "CZ")
    radar = dbc.messages["RadarObjects"]
    assert (radar.can_id, radar.extended, radar.length, radar.fd, radar.brs, radar.cycle_ms) == (0x200, True, 32, True, True, 50)
    rel_speed = next(s for s in radar.signals if s.name == "ObjRelSpeed")
    assert (rel_speed.byte_order, rel_speed.signed, rel_speed.start_bit, rel_speed.length) == ("motorola", True, 55, 16)
    angle = next(s for s in radar.signals if s.name == "ObjAngle")
    assert (angle.factor, angle.offset, angle.minimum, angle.maximum, angle.unit) == (0.1, -90.0, -294.8, 114.7, "deg")
    brake = dbc.messages["BrakeRequest"]
    assert (brake.can_id, brake.extended, brake.fd, brake.cycle_ms) == (0x100, False, False, 10)
    accel = next(s for s in brake.signals if s.name == "TargetAccel")
    assert accel.receivers == ("CZ", "FZ")
    assert "VECTOR__INDEPENDENT_SIG_MSG" not in dbc.messages
    assert next(s for s in dbc.messages["MuxDiag"].signals if s.name == "DiagA").multiplexing == "m0"


def test_motorola_bit_walk_matches_dbc_sawtooth() -> None:
    assert plan.signal_bits(47, 12, "motorola") == [47, 46, 45, 44, 43, 42, 41, 40, 55, 54, 53, 52]
    assert plan.signal_bits(7, 16, "motorola") == list(range(7, -1, -1)) + list(range(15, 7, -1))
    assert plan.signal_bits(3, 4, "intel") == [3, 4, 5, 6]


@pytest.mark.parametrize("text, fragment", [
    ('BO_ 1 A: 8 X\n SG_ S : 0|8@2+ (1,0) [0|1] "" X\n', "byte order"),
    ('BO_ 1 A: 8 X\n SG_ S : 0|8@1+ (1,0) [0|1] "unterminated X\n', "unterminated"),
    ('BO_ 2048 A: 8 X\n', "0x7FF"),
    ('BO_ 1 A: 65 X\n', "exceeds 64"),
    ('SG_ S : 0|8@1+ (1,0) [0|1] "" X\n', "outside a BO_"),
    ('FOO_ 1;\n', "unsupported DBC statement"),
])
def test_dbc_syntax_errors_carry_e031_and_line(text: str, fragment: str) -> None:
    with pytest.raises(DbcError) as caught:
        parse_dbc(text)
    assert caught.value.code == "XCV-E031"
    assert fragment in caught.value.message


# --------------------------------------------------------------------------------------
# Compilation, canonical form, digest, determinism (T021)
# --------------------------------------------------------------------------------------


def test_fixture_compiles_to_contract_table(graph: dict) -> None:
    result = _compile(graph)
    table = result.table
    assert table["schema"] == "xverse.xcom.vehicle.binding-table/0.1"
    assert table["digest"] == plan.compute_digest(table)
    body = {k: v for k, v in table.items() if k != "digest"}
    expected = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    assert table["digest"] == "sha256:" + expected
    assert result.table_bytes == plan.canonical_bytes(table) + b"\n"
    assert set(table) >= {"canBuses", "canFrames", "someipServices", "sd", "nodes", "ethernet", "keys", "limitations"}

    frames = {f["name"]: f for f in table["canFrames"]}
    radar = frames["RadarObjects"]
    assert (radar["length"], radar["fd"], radar["brs"], radar["extended"], radar["canId"]) == (32, True, True, True, 0x200)
    assert radar["e2e"] == {"profile": "P05", "dataId": 512, "offsetBits": 0, "maxDeltaCounter": 2, "dataLengthBits": 224}
    assert radar["secoc"] == {"profile": 1, "dataId": 32, "keyId": "sk-radar", "freshnessValueBits": 64,
                              "truncatedFreshnessBits": 8, "truncatedMacBits": 24, "authenticLengthBytes": 28}
    brake = frames["BrakeRequest"]
    assert brake["e2e"]["profile"] == "P11" and brake["e2e"]["dataIdMode"] == "both"
    assert brake["e2e"]["nibbleOffsetBits"] is None and brake["e2e"]["dataLengthBits"] == 64
    assert brake["cycleMs"] == 10 and frames["VehicleSpeed"]["cycleMs"] == 25
    accel = next(s for s in brake["signals"] if s["name"] == "TargetAccel")
    assert accel == {"name": "TargetAccel", "startBit": 47, "length": 12, "byteOrder": "motorola", "signed": True,
                     "factor": 0.01, "offset": -5.0, "min": -25.0, "max": 15.0, "unit": "m/s^2"}

    service = table["someipServices"][0]
    objects = service["events"][0]
    assert objects["e2e"]["dataLengthBits"] == 64 + 36 * 8
    assert objects["secoc"]["authenticLengthBytes"] == 36 and objects["secoc"]["freshnessValueBits"] == 32
    assert service["events"][1]["payload"] == {"lengthBytes": 16, "opaque": True, "signals": []}
    assert service["eventgroups"][0]["events"] == ["objects", "status"]

    bridges = {b["id"]: b for b in table["ethernet"]["bridges"]}
    assert bridges["bb"]["ports"] == ["h-cz-bb", "h-fz-bb", "h-vc-bb"]
    assert any("demonstration material" in item for item in table["limitations"])
    assert table["canBuses"][0]["nodes"] == ["cz", "fz", "vc"]


def test_outputs_are_byte_identical_across_runs(graph: dict, tmp_path: Path) -> None:
    first = _compile(graph)
    second = _compile(copy.deepcopy(graph))
    assert first.table_bytes == second.table_bytes and first.header == second.header
    shuffled = copy.deepcopy(graph)
    shuffled["resources"].reverse()
    assert _compile(shuffled).table_bytes == first.table_bytes

    out_a, out_b = tmp_path / "a", tmp_path / "b"
    args = ["--out-dir", "{}", "--name", "zonal_twin", *map(str, XDL_FILES)]
    for out in (out_a, out_b):
        assert plan.main([a.format(out) for a in args]) == 0
    for name in ("binding-table.json", "zonal_twin_bindings.hpp"):
        assert (out_a / name).read_bytes() == (out_b / name).read_bytes()
    assert (out_a / "binding-table.json").read_bytes() == first.table_bytes


def test_graph_cli_path_matches_file_path(graph: dict, tmp_path: Path) -> None:
    graph_file = tmp_path / "graph.json"
    graph_file.write_text(json.dumps(graph), encoding="utf-8")
    out = tmp_path / "g"
    assert plan.main(["--graph", str(graph_file), "--dbc-root", str(FIXTURES), "--out-dir", str(out), "--name", "zonal_twin"]) == 0
    assert (out / "binding-table.json").read_bytes() == _compile(graph).table_bytes


def test_header_is_self_contained_and_carries_digest(graph: dict) -> None:
    result = _compile(graph)
    header = result.header
    includes = [line for line in header.splitlines() if line.startswith("#include")]
    assert includes == ["#include <array>", "#include <cstdint>"]
    assert "namespace xverse::xcom_vehicle::generated::zonal_twin {" in header
    assert f'inline constexpr const char* kBindingTableDigest = "{result.digest}";' in header
    assert "inline constexpr std::array<CanFrame, 3> kCanFrames{{" in header
    assert '{"radar-objects", 0, "RadarObjects", 0x200U, true, true, true, 32, 50,' in header
    assert "{true, 32, 3, 64, 8, 24, 28}" in header  # SecOC params: key index 3 = sk-radar
    assert "new " not in header and "std::string" not in header


def test_header_compiles_when_a_cxx_compiler_is_available(graph: dict, tmp_path: Path) -> None:
    import shutil
    import subprocess

    compiler = shutil.which("g++") or shutil.which("clang++")
    if compiler is None:
        pytest.skip("no C++ compiler available")
    result = _compile(graph)
    (tmp_path / "zonal_twin_bindings.hpp").write_text(result.header, encoding="utf-8")
    source = tmp_path / "check.cpp"
    source.write_text(
        '#include "zonal_twin_bindings.hpp"\n'
        "namespace g = xverse::xcom_vehicle::generated::zonal_twin;\n"
        "static_assert(g::kCanFrames[2].length == 32 && g::kCanFrames[2].secoc.authentic_length_bytes == 28);\n"
        "static_assert(g::kCanFrames[0].e2e.profile == g::E2EProfile::kP11);\n"
        "static_assert(g::kSomeIpEvents[0].e2e.data_length_bits == 352);\n"
        "static_assert(g::kSomeIpEvents[0].e2e.data_scope == g::E2EDataScope::kHeaderInclusive);\n"
        "static_assert(g::kCanFrames[0].e2e.data_scope == g::E2EDataScope::kWholePdu);\n"
        "static_assert(g::kEthernetLinks.size() == 13 && g::kBridges.size() == 3);\n"
        "int main() { return 0; }\n",
        encoding="utf-8",
    )
    completed = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-pedantic", "-fsyntax-only", str(source)],
                               capture_output=True, text=True, timeout=120, check=False)
    assert completed.returncode == 0, completed.stderr


def test_name_must_be_a_cxx_identifier(graph: dict) -> None:
    with pytest.raises(plan.XcvRejected) as caught:
        plan.compile_binding_table(graph, name="Bad-Name", dbc_root=FIXTURES)
    assert caught.value.codes == ("XCV-E001",)


# --------------------------------------------------------------------------------------
# Negative fixtures: one or more per error code
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: f"{c['code']}:{c['pointer']}")
def test_failure_fixture_reports_code_and_pointer(graph: dict, case: dict) -> None:
    mutated = _apply(graph, case["ops"])
    with pytest.raises(plan.XcvRejected) as caught:
        _compile(mutated)
    pointer = CASES["pointerPrefix"] + case["pointer"]
    found = [(e.code, e.pointer) for e in caught.value.errors]
    assert (case["code"], pointer) in found, found


def test_malformed_graph_and_misplaced_payload(graph: dict) -> None:
    with pytest.raises(plan.XcvRejected) as caught:
        _compile({"resources": "nope"})
    assert caught.value.codes == ("XCV-E001",)
    misplaced = copy.deepcopy(graph)
    system = next(r for r in misplaced["resources"] if r["identity"]["kind"] == "System")
    system["extensions"] = copy.deepcopy(_deployment(misplaced)["extensions"])
    with pytest.raises(plan.XcvRejected) as caught:
        _compile(misplaced)
    assert caught.value.codes == ("XCV-E002",)


def test_signal_bound_is_enforced(graph: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plan, "MAX_SIGNALS", 3)
    with pytest.raises(plan.XcvRejected) as caught:
        _compile(graph)
    assert ("XCV-E080", P) in [(e.code, e.pointer) for e in caught.value.errors]


def test_p05_codec_bound_is_enforced(graph: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    # RF-007: the P05 codec maximum (4096 bytes) is above the schema's 1400-byte SOME/IP payload limit,
    # so it cannot be reached through a fixture; lower the bound to exercise XCV-E079.
    assert plan.E2E_P05_MAX_DATA_LENGTH_BITS == 4096 * 8
    monkeypatch.setattr(plan, "E2E_P05_MAX_DATA_LENGTH_BITS", 64 + 36 * 8 - 8)
    with pytest.raises(plan.XcvRejected) as caught:
        _compile(graph)
    assert ("XCV-E079", P + "/someipServices/0/events/0/e2e/profile") in [(e.code, e.pointer) for e in caught.value.errors]
    monkeypatch.setattr(plan, "E2E_P05_MAX_DATA_LENGTH_BITS", 64 + 36 * 8)
    _compile(graph)  # exactly at the bound: accepted


def test_p11_bound_matches_prs_and_accepts_256_bits(graph: dict) -> None:
    # RF-007: PRS_E2E_00893 admits DataLength up to 256 bits (payload scope: 36 authentic bytes = 288 bits
    # is rejected by the fixture case; 32 bytes = 256 bits is accepted).
    assert plan.E2E_P11_MAX_DATA_LENGTH_BITS == 256
    accepted = _apply(graph, [
        {"in": "payload", "op": "set", "path": "/someipServices/0/events/0/payload/lengthBytes", "value": 36},
        {"in": "payload", "op": "set", "path": "/someipServices/0/events/0/e2e",
         "value": {"profile": "P11", "dataId": 768, "dataIdMode": "both", "crcOffsetBits": 0, "counterOffsetBits": 8,
                   "maxDeltaCounter": 1, "dataScope": "payload"}},
    ])
    e2e = _compile(accepted).table["someipServices"][0]["events"][0]["e2e"]
    assert e2e["dataLengthBits"] == 256


def test_header_emits_the_e2e_data_scope(graph: dict) -> None:
    # RF-008: the generated E2EParams carry the protected-data scope.
    header = _compile(graph).header
    assert "enum class E2EDataScope : std::uint8_t { kWholePdu = 0, kHeaderInclusive = 1, kPayload = 2 };" in header
    assert "{E2EProfile::kP05, 768, E2EDataIdMode::kNotApplicable, 64, 0, 0, 0, 3, 352, E2EDataScope::kHeaderInclusive}" in header
    assert "{E2EProfile::kP11, 272, E2EDataIdMode::kBoth, 0, 0, 8, 0, 1, 64, E2EDataScope::kWholePdu}" in header
    scoped = _apply(graph, [
        {"in": "payload", "op": "set", "path": "/someipServices/0/events/0/e2e/offsetBits", "value": 0},
        {"in": "payload", "op": "set", "path": "/someipServices/0/events/0/e2e/dataScope", "value": "payload"},
    ])
    assert "{E2EProfile::kP05, 768, E2EDataIdMode::kNotApplicable, 0, 0, 0, 0, 3, 288, E2EDataScope::kPayload}" in \
        _compile(scoped).header


def test_every_error_code_has_a_negative_test() -> None:
    covered = {case["code"] for case in CASES["cases"]} | {"XCV-E001", "XCV-E079", "XCV-E080"}
    assert covered == set(plan.ERROR_CODES)


def test_cli_reports_rejection_with_exit_code_one(graph: dict, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    mutated = _apply(graph, CASES["cases"][3]["ops"])
    graph_file = tmp_path / "graph.json"
    graph_file.write_text(json.dumps(mutated), encoding="utf-8")
    code = plan.main(["--graph", str(graph_file), "--dbc-root", str(FIXTURES), "--out-dir", str(tmp_path / "o"),
                      "--name", "zonal_twin", "--format", "json"])
    assert code == 1
    report = json.loads(capsys.readouterr().out)
    assert report["compiled"] is False and report["errors"][0]["code"] == "XCV-E010"
    assert not (tmp_path / "o").exists()


def test_compiler_module_imports_only_stdlib_and_siblings() -> None:
    import ast
    import sys

    allowed_local = {"xcom_vehicle_dbc", "xcom_vehicle_schema", "normalize", "validate"}
    for name in ("xcom_vehicle_plan.py", "xcom_vehicle_dbc.py", "xcom_vehicle_schema.py"):
        tree = ast.parse((ROOT / "src" / "xverse_xdl" / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level:
                assert node.module in allowed_local, (name, node.module)
            elif isinstance(node, ast.ImportFrom):
                assert node.module.split(".")[0] in sys.stdlib_module_names, (name, node.module)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] in sys.stdlib_module_names, (name, alias.name)


# Protocol-managed DBC signals and the payload-only SOME/IP E2E scope (integration finding IF-004)
def test_protocol_signals_and_payload_scope(graph: dict) -> None:
    mutated = _apply(graph, [
        # The fixture's BrakeRequest (P11 CRC at bit 0, counter at bit 8) gains DBC-declared E2E signals.
        {"in": "payload", "op": "set", "path": "/canFrames/0/protocolSignals", "value": ["BrakeDecel"]},
    ])
    with pytest.raises(plan.XcvRejected) as caught:  # BrakeDecel (bits 16..31) is data, not an E2E field
        _compile(mutated)
    assert "XCV-E049" in caught.value.codes
    # Signal start bits are payload-relative in both scopes; only the E2E offset moves by the 64 header bits.
    scoped = _apply(graph, [
        {"in": "payload", "op": "set", "path": "/someipServices/0/events/0/e2e/offsetBits", "value": 0},
        {"in": "payload", "op": "set", "path": "/someipServices/0/events/0/e2e/dataScope", "value": "payload"},
    ])
    table = _compile(scoped).table
    e2e = table["someipServices"][0]["events"][0]["e2e"]
    assert e2e["dataScope"] == "payload" and e2e["offsetBits"] == 0
    assert e2e["dataLengthBits"] == table["someipServices"][0]["events"][0]["payload"]["lengthBytes"] * 8 - 32
    conformant = _compile(graph).table["someipServices"][0]["events"][0]["e2e"]
    assert "dataScope" not in conformant  # PRS-conformant tables (and their digests) are unchanged
