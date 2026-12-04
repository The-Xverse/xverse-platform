"""RV-T003: closed RTL-verification Profile, six-resource reference graph and source constants.

These are the platform portions of RV-AC02, RV-AC03 and RV-AC07 (feature 024 design §5, §7, §8 and
contracts/reference-xdl.md). Every compile goes through the public XDL compiler with explicit schema
registration; inspection and lifecycle planning use the public Maestro execution API. The artifact
identities used for admitted-shape compiles are deliberately synthetic, exactly as in the retained
static probe: they enroll, authorize or launch nothing. The finite production mapper (STV-T003), host
enrollment and native execution are outside this file.
"""
from __future__ import annotations

from dataclasses import replace
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest
from jsonschema import Draft202012Validator
from ruamel.yaml import YAML

from xverse_xdl import SourceInput, compile_experiment_files, compile_experiment_sources
from xverse_xdl.loader import load_sources
from xverse_xdl.schema import load_profile_schemas
from xverse.maestro.execution import (
    CanonicalSubmission, EffectiveConfiguration, ExecutionInputError, ExperimentSelection,
    InspectionHost, LifecyclePhase, SchemaPin, TargetBinding, inspect_submission, plan_lifecycle,
    prepare_execution,
)

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "examples/rtl-cosim/m55-apb3"
XDL_DIR = FIXTURE / "xdl"
FEATURE = REPO / "specs/024-rtl-verification-studio"
CONTRACTS = FEATURE / "contracts"
TEMPLATES = CONTRACTS / "reference-xdl"
RTL_SCHEMA = REPO / "xdl/profiles/rtl-verification-v1.schema.json"
EXPERIMENT_SCHEMA = REPO / "xdl/profiles/experiment-lite-v0.1.schema.json"
SCHEMAS = (EXPERIMENT_SCHEMA, RTL_SCHEMA)

RTL_NAMESPACE = "io.xverse.verification.rtl"
RTL_SCHEMA_ID = "https://xverse.io/profiles/rtl-verification/v1/schema.json"
CONTRACT_REF = "urn:xverse:verification:m55-apb3-reference:v1"
PROVIDER_ID = "renode.verilator"
TARGET_ID = "rtl-process-target"
SCENARIO_EXT = f"/extensions/{RTL_NAMESPACE}"

# Example filename -> (contract template filename, kind, name, version).
RESOURCES = {
    "component.xdl.yaml": ("component.xdl.template.json", "Component", "reference-firmware", "1.0.0"),
    "system.xdl.yaml": ("system.xdl.template.json", "System", "m55-reference", "1.0.0"),
    "deployment.xdl.yaml": ("deployment.xdl.template.json", "Deployment", "local-reference", "1.0.0"),
    "scenario.xdl.yaml": ("scenario.xdl.template.json", "Scenario", "reference-case", "1.0.0"),
    "experiment-lite-profile.xdl.yaml": (
        "experiment-lite-profile.xdl.template.json", "Profile", "experiment-lite", "0.1.0"),
    "rtl-verification-profile.xdl.yaml": (
        "rtl-verification-profile.xdl.template.json", "Profile", "rtl-verification", "1.0.0"),
}
ARTIFACT_TOKENS = ("FIRMWARE_DIGEST", "MODEL_DIGEST", "BUILD_RECEIPT_DIGEST",
                   "FIRMWARE_URI", "MODEL_URI", "BUILD_RECEIPT_URI")
TRACE_NONE = {"format": "none"}
TRACE_VCD = {"format": "vcd", "maxBytes": 8388608, "maxCycles": 110000, "signalSet": "reference-public-v1"}
# Static blueprint form (contracts/enrollment-authoring.md §4): case tokens filled, artifact tokens kept.
STATIC_CASE = {"CASE_ID": "poll-and-irq", "IRQ_CONNECTED": True, "TRACE": TRACE_NONE}
COMBINATIONS = [("poll-and-irq", TRACE_NONE), ("irq-disconnected", TRACE_NONE),
                ("poll-and-irq", TRACE_VCD), ("irq-disconnected", TRACE_VCD)]
LOGICAL = {e: f"xdl://org.xverse.studio.rtl/system/m55-reference#{e}" for e in ("cpu", "firmware", "ip")}
# contracts/reference-xdl.md §6: phase_id, element, operation, needs.
NINE_PHASES = (
    ("fw-prepare", "firmware", "prepare", ()), ("fw-start", "firmware", "start", ("fw-prepare",)),
    ("ip-prepare", "ip", "prepare", ()), ("ip-start", "ip", "start", ("ip-prepare",)),
    ("cpu-prepare", "cpu", "prepare", ("fw-start", "ip-start")),
    ("cpu-start", "cpu", "start", ("cpu-prepare",)), ("cpu-ready", "cpu", "ready", ("cpu-start",)),
    ("fw-ready", "firmware", "ready", ("fw-start", "cpu-ready")),
    ("ip-ready", "ip", "ready", ("ip-start", "cpu-ready")),
)


def _sha(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _token(value):
    if isinstance(value, str) and value.startswith("{{") and value.endswith("}}"):
        return value[2:-2]
    return None


def _substitute(value, mapping):
    """Typed tree substitution at exact token leaves; unknown tokens are left unresolved."""
    name = _token(value)
    if name is not None:
        return copy.deepcopy(mapping[name]) if name in mapping else value
    if isinstance(value, list):
        return [_substitute(item, mapping) for item in value]
    if isinstance(value, dict):
        return {key: _substitute(item, mapping) for key, item in value.items()}
    return value


def _tokens(value, pointer=""):
    name = _token(value)
    if name is not None:
        yield pointer, name
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _tokens(item, f"{pointer}/{index}")
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _tokens(item, f"{pointer}/{key}")


def _synthetic_identities():
    """The retained static probe's non-executable identities (static-probe.py)."""
    values = {f"{x}_DIGEST": _sha(f"STATIC-NONEXECUTABLE-GRAPH-FIXTURE:{x}".encode())
              for x in ("FIRMWARE", "MODEL", "BUILD_RECEIPT")}
    values.update({f"{x}_URI": "urn:xverse:artifact:sha256:" + values[f"{x}_DIGEST"].split(":")[1]
                   for x in ("FIRMWARE", "MODEL", "BUILD_RECEIPT")})
    return values


def _load_examples():
    """Parse the six example files through the real XDL loader."""
    raw = {name: (XDL_DIR / name).read_bytes() for name in RESOURCES}
    documents, diagnostics = load_sources([SourceInput(name, data) for name, data in raw.items()])
    assert diagnostics == ()
    return {document.source_name: document.data for document in documents}


def _admitted(case="poll-and-irq", trace=TRACE_NONE, *, identities=None):
    """Example documents with synthetic artifact identities and the selected admitted case/trace."""
    documents = {name: _substitute(data, identities or _synthetic_identities())
                 for name, data in _load_examples().items()}
    scenario = documents["scenario.xdl.yaml"]
    extension = scenario["extensions"][RTL_NAMESPACE]
    scenario["spec"]["initialConditions"]["caseId"] = case
    extension["caseId"] = case
    extension["irq"]["connected"] = case == "poll-and-irq"
    extension["trace"] = copy.deepcopy(trace)
    return documents


def _json_sources(documents, **dump):
    return tuple((name.replace(".yaml", ".json"), json.dumps(data, **dump).encode())
                 for name, data in documents.items())


def _compile(sources, schemas=SCHEMAS):
    return compile_experiment_sources([SourceInput(name, raw) for name, raw in sources],
                                      profile_schema_paths=list(schemas))


def _identity(result):
    assert result.is_valid, [(d.code, d.pointer, d.message) for d in result.diagnostics]
    return ("sha256:" + result.plan["digest"]["value"],
            "sha256:" + result.plan["provenance"]["inputSemanticDigest"]["value"])


def _diagnostics(result):
    assert not result.is_valid and result.plan is None
    return {(d.code, d.pointer) for d in result.diagnostics}


def _host():
    implementation = _sha(b"STATIC-GRAPH-ONLY-NO-RUNTIME-PROVIDER")
    return InspectionHost("rtl-static-graph-host",
                          (TargetBinding(TARGET_ID, PROVIDER_ID, implementation, ("simulated",), ("process",)),),
                          tuple(SchemaPin(path, _sha(path.read_bytes())) for path in SCHEMAS))


def _submission(sources, run_id="rtl-static-graph-check"):
    compiled = _compile(sources)
    plan_digest, semantic_digest = _identity(compiled)
    plan = compiled.plan
    selection = ExperimentSelection(*(plan["selection"][k]["uri"] for k in ("system", "deployment", "scenario")))
    return CanonicalSubmission(run_id, tuple(sources), plan_digest, semantic_digest, selection)


class _EchoOnlyStaticProvider:
    """Static double that only echoes documents; it is not the finite production mapper."""

    provider_id = PROVIDER_ID
    implementation_digest = _sha(b"STATIC-GRAPH-ONLY-NO-RUNTIME-PROVIDER")

    def prepare_effective_configuration(self, submission, inspection):
        return EffectiveConfiguration(submission.documents, b"{}")


def _plan_nine_phases(submission, host=None):
    prepared = prepare_execution(submission, host or _host(), (_EchoOnlyStaticProvider(),))
    units = prepared.inspection.to_data()["units"]
    by_element = {unit["logicalRef"]["element"]: unit["logicalId"] for unit in units}
    phases = tuple(LifecyclePhase(pid, by_element.get(element, LOGICAL[element]), PROVIDER_ID, op, needs, 10)
                   for pid, element, op, needs in NINE_PHASES)
    return units, plan_lifecycle(prepared, phases)


def _recorded_static_probe():
    return json.loads((TEMPLATES / "static-probe.stdout.json").read_text())["records"]


def _strip_annotations(schema):
    return {k: v for k, v in schema.items() if k not in ("title", "description")}


# ---------------------------------------------------------------------------------------------
# Closed Profile schema publication (design §5, contracts/rtl-profile.schema.json)
# ---------------------------------------------------------------------------------------------

def test_published_schema_is_the_closed_contract_with_fixed_identity():
    published = json.loads(RTL_SCHEMA.read_text())
    contract = json.loads((CONTRACTS / "rtl-profile.schema.json").read_text())
    Draft202012Validator.check_schema(published)
    assert published["$id"] == RTL_SCHEMA_ID
    assert published["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    # Only annotations may differ from the reviewed contract; every validation keyword is identical.
    assert _strip_annotations(published) == _strip_annotations(contract)
    catalog, diagnostics = load_profile_schemas((RTL_SCHEMA,))
    assert diagnostics == () and set(catalog.schemas) == {RTL_SCHEMA_ID}


def test_every_profile_object_is_closed_and_fully_required():
    schema = json.loads(RTL_SCHEMA.read_text())
    assert schema["required"] == ["version", "contractRef", "providerId", "firmwareArtifact", "modelArtifact",
                                  "buildReceiptDigest", "fixtureIdentity", "caseId", "cpu", "memory", "bus",
                                  "clock", "irq", "execution", "trace"]

    def walk(node, pointer):
        if isinstance(node, dict):
            if "properties" in node and "allOf" not in pointer:
                assert node.get("additionalProperties") is False, pointer
                assert sorted(node["required"]) == sorted(node["properties"]), pointer
            for key, child in node.items():
                walk(child, f"{pointer}/{key}")
        elif isinstance(node, list):
            for index, child in enumerate(node):
                walk(child, f"{pointer}/{index}")

    walk(schema, "")
    for fixed in ("cpu", "memory", "bus", "clock", "execution"):
        assert set(schema["properties"][fixed]) == {"const"}, fixed


def test_profile_resources_declare_namespace_version_and_pinned_schema_refs():
    documents = _load_examples()
    rtl = documents["rtl-verification-profile.xdl.yaml"]
    assert rtl["metadata"]["version"] == "1.0.0"
    assert rtl["spec"] == {"extensionNamespace": RTL_NAMESPACE, "schemaRef": RTL_SCHEMA_ID,
                           "compatibleApiVersions": ["xverse.io/xdl/v1alpha1"],
                           "documentationRef": CONTRACT_REF, "conflictPolicy": "reject"}
    experiment = documents["experiment-lite-profile.xdl.yaml"]
    assert experiment["metadata"]["version"] == "0.1.0"
    assert experiment["spec"]["extensionNamespace"] == "io.xverse.experiment"
    assert experiment["spec"]["schemaRef"] == json.loads(EXPERIMENT_SCHEMA.read_text())["$id"]


# ---------------------------------------------------------------------------------------------
# Exact six-resource graph in static (unresolved-artifact) form
# ---------------------------------------------------------------------------------------------

def test_examples_are_exactly_the_six_contract_resources_in_static_form():
    documents = _load_examples()
    assert set(documents) == set(RESOURCES) and len(documents) == 6
    for name, (template, kind, resource_name, version) in RESOURCES.items():
        data = documents[name]
        assert data["apiVersion"] == "xverse.io/xdl/v1alpha1"
        assert (data["kind"], data["metadata"]["namespace"], data["metadata"]["name"],
                data["metadata"]["version"]) == (kind, "org.xverse.studio.rtl", resource_name, version)
        expected = _substitute(json.loads((TEMPLATES / template).read_text()), STATIC_CASE)
        assert data == expected, name  # parsed typed values; YAML layout/comments are not compared
    remaining = {name: sorted(t for _, t in _tokens(data)) for name, data in documents.items()}
    assert remaining["deployment.xdl.yaml"] == sorted(ARTIFACT_TOKENS)
    assert remaining["scenario.xdl.yaml"] == sorted(set(ARTIFACT_TOKENS) - {"BUILD_RECEIPT_URI"})
    assert all(not remaining[name] for name in RESOURCES if name not in ("deployment.xdl.yaml", "scenario.xdl.yaml"))


def test_examples_carry_feature_024_identity_not_the_old_illustrative_graph():
    texts = {name: (XDL_DIR / name).read_text() for name in RESOURCES}
    readme = (XDL_DIR / "README.md").read_text()
    for name, text in texts.items():
        assert "022" not in text, name
        assert "org.xverse.examples.rtl" not in text, name
        assert "specs/024-rtl-verification-studio/contracts/reference-xdl.md" in text, name
    assert not re.search(r"feature[ -]022|specs/022", readme)
    for old in ("reference-hal-test", "m55-reference-ip-test", "local-m55-reference-cosim", "mailbox-observer"):
        assert all(old not in text for text in texts.values()), old


def test_static_examples_fail_closed_until_every_artifact_token_is_resolved():
    static = compile_experiment_files([XDL_DIR / name for name in RESOURCES], profile_schema_paths=list(SCHEMAS))
    found = _diagnostics(static)
    expected = {(code, f"/spec/artifacts/{index}/{field}")
                for index in range(3)
                for code, field in (("XDL-SCHEMA-INVALID", "digest"), ("XDL-SCHEMA-FORMAT", "sourceRef"))}
    assert found == expected
    assert {d.location.source for d in static.diagnostics} == {str(XDL_DIR / "deployment.xdl.yaml")}

    # Resolving only the Deployment still leaves the Scenario's RTL identities unresolved.
    documents = _load_examples()
    documents["deployment.xdl.yaml"] = _substitute(documents["deployment.xdl.yaml"], _synthetic_identities())
    partial = _diagnostics(_compile(_json_sources(documents)))
    assert partial == {("XDL-SEMANTIC-EXTENSION-SCHEMA", SCENARIO_EXT + pointer) for pointer in (
        "/firmwareArtifact/uri", "/firmwareArtifact/sha256", "/modelArtifact/uri",
        "/modelArtifact/sha256", "/buildReceiptDigest")}


def test_profile_schema_must_be_registered_explicitly():
    sources = _json_sources(_admitted())
    assert _diagnostics(_compile(sources, schemas=(EXPERIMENT_SCHEMA,))) == {
        ("XDL-SEMANTIC-PROFILE-SCHEMA-MISSING", SCENARIO_EXT)}
    missing_experiment = _diagnostics(_compile(sources, schemas=(RTL_SCHEMA,)))
    assert ("XDL-SEMANTIC-PROFILE-SCHEMA-MISSING", "/extensions/io.xverse.experiment") in missing_experiment


# ---------------------------------------------------------------------------------------------
# Admitted shapes compile, inspect and plan the exact nine-phase graph (static only)
# ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("case", "trace"), COMBINATIONS, ids=lambda v: v if isinstance(v, str) else v["format"])
def test_admitted_combinations_compile_inspect_and_plan_exactly_as_recorded(case, trace):
    record = next(r for r in _recorded_static_probe() if r["caseId"] == case and r["trace"] == trace["format"])
    documents = _admitted(case, trace)
    yaml_like = _json_sources(documents)
    # The examples reproduce the reviewed probe's executable identity independent of serialization.
    assert _identity(_compile(yaml_like)) == (record["planDigest"], record["inputSemanticDigest"])
    probe_bytes = tuple((name, (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode())
                        for name, data in documents.items())
    assert {name.replace(".yaml", ".json"): _sha(raw) for name, raw in probe_bytes} == record["sourceDigests"]

    submission = _submission(yaml_like)
    inspection = inspect_submission(submission, _host()).to_data()
    assert inspection["executionAllowed"] is False and inspection["runtimeAdmission"] == "not_checked"
    units = sorted(inspection["units"], key=lambda u: u["bindingId"])
    assert [(u["bindingId"], u["logicalId"], u["targetId"], u["providerId"]) for u in units] == [
        ("cpu-binding", LOGICAL["cpu"], TARGET_ID, PROVIDER_ID),
        ("firmware-binding", LOGICAL["firmware"], TARGET_ID, PROVIDER_ID),
        ("ip-binding", LOGICAL["ip"], TARGET_ID, PROVIDER_ID)]
    _, graph = _plan_nine_phases(submission)
    assert [p.phase_id for p in graph.phases] == record["phaseOrder"]


# ---------------------------------------------------------------------------------------------
# RV-AC02 platform portion: identical bytes, layout-only and presentation-only edits
# ---------------------------------------------------------------------------------------------

def test_identical_bytes_give_identical_identities_through_library_and_cli(tmp_path):
    sources = _json_sources(_admitted())
    first, second = _identity(_compile(sources)), _identity(_compile(sources))
    assert first == second
    host = _host()
    assert (inspect_submission(_submission(sources), host).inspection_digest
            == inspect_submission(_submission(sources), host).inspection_digest)
    paths = []
    for name, raw in sources:
        path = tmp_path / name
        path.write_bytes(raw)
        paths.append(str(path))
    command = [sys.executable, "-m", "xverse_xdl", "experiment", "compile", "--format", "json"]
    for schema in SCHEMAS:
        command += ["--profile-schema", str(schema)]
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"))
    completed = subprocess.run(command + paths, capture_output=True, text=True, timeout=60, env=env)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    plan = json.loads(completed.stdout)["plan"]
    assert ("sha256:" + plan["digest"]["value"],
            "sha256:" + plan["provenance"]["inputSemanticDigest"]["value"]) == first


def _reverse_keys(value):
    if isinstance(value, dict):
        return {key: _reverse_keys(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [_reverse_keys(item) for item in value]
    return value


def _yaml_bytes(data, comment):
    yaml = YAML()
    yaml.indent(mapping=4, sequence=6, offset=4)
    stream = io.StringIO()
    stream.write(f"# {comment}\n")
    yaml.dump(data, stream)
    return stream.getvalue().encode()


def test_layout_and_presentation_edits_do_not_change_executable_identity():
    documents = _admitted()
    baseline_sources = _json_sources(documents)
    baseline = _identity(_compile(baseline_sources))
    described = copy.deepcopy(documents)
    for data in described.values():
        data["metadata"]["description"] = "Presentation-only text; never interpreted."
    variants = {
        "compact-sorted-json": _json_sources(documents, sort_keys=True, separators=(",", ":")),
        "indented-reversed-key-json": _json_sources({n: _reverse_keys(d) for n, d in documents.items()}, indent=4),
        "reindented-commented-yaml": tuple((n, _yaml_bytes(d, "layout only")) for n, d in documents.items()),
        "description-only": _json_sources(described),
    }
    for label, sources in variants.items():
        assert {_sha(r) for _, r in sources}.isdisjoint({_sha(r) for _, r in baseline_sources}), label
        assert _identity(_compile(sources)) == baseline, label


def test_executable_edits_do_change_identity():
    baseline = _identity(_compile(_json_sources(_admitted())))
    assert _identity(_compile(_json_sources(_admitted("irq-disconnected")))) != baseline
    assert _identity(_compile(_json_sources(_admitted(trace=TRACE_VCD)))) != baseline
    relabelled = _admitted()
    relabelled["deployment.xdl.yaml"]["spec"]["targets"][0]["lifecycle"]["start"] = "/bin/sh -c run-anything"
    # Arbitrary command text is executable content, never presentation: it cannot keep a frozen identity.
    assert _identity(_compile(_json_sources(relabelled))) != baseline


# ---------------------------------------------------------------------------------------------
# RV-AC03 platform portion: closed-profile, version, graph and path rejection before any launch
# ---------------------------------------------------------------------------------------------

def _set(path, value):
    def apply(extension):
        node = extension
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
    return apply


def _delete(key):
    return lambda extension: extension.pop(key)


EXTENSION_REJECTIONS = {
    "unknown-top-level-field": (_set(("command",), "renode --console"), ""),
    "unknown-bus-field": (_set(("bus", "burst"), True), "/bus"),
    "unknown-irq-field": (_set(("irq", "edge"), "rising"), "/irq"),
    "unknown-artifact-field": (_set(("firmwareArtifact", "path"), "/tmp/firmware.elf"), "/firmwareArtifact"),
    "profile-version-1.1": (_set(("version",), "1.1"), "/version"),
    "profile-version-2.0": (_set(("version",), "2.0"), "/version"),
    "profile-version-number": (_set(("version",), 1.0), "/version"),
    "profile-version-missing": (_delete("version"), ""),
    "other-contract": (_set(("contractRef",), "urn:xverse:verification:user-soc:v1"), "/contractRef"),
    "other-provider": (_set(("providerId",), "qemu.custom"), "/providerId"),
    "other-fixture": (_set(("fixtureIdentity",), "m55-apb3-reference-v2"), "/fixtureIdentity"),
    "bus-width-16": (_set(("bus", "dataBits"), 16), "/bus"),
    "bus-width-64": (_set(("bus", "dataBits"), 64), "/bus"),
    "bus-address-bits": (_set(("bus", "addressBits"), 12), "/bus"),
    "bus-byte-alignment": (_set(("bus", "alignment"), 1), "/bus"),
    "bus-wait-states": (_set(("bus", "waitStates"), True), "/bus"),
    "bus-error-response": (_set(("bus", "errorResponse"), True), "/bus"),
    "bus-wait-states-int-not-bool": (_set(("bus", "waitStates"), 0), "/bus"),
    "bus-kind-ahb": (_set(("bus", "kind"), "ahb"), "/bus"),
    "bus-aperture": (_set(("bus", "size"), 4096), "/bus"),
    "clock-frequency": (_set(("clock", "ipHz"), 2000000), "/clock"),
    "reset-active-low": (_set(("clock", "resetPolarity"), "active-low"), "/clock"),
    "reset-asserted-cycles": (_set(("clock", "assertedResetCycles"), 2), "/clock"),
    "reset-released-cycles": (_set(("clock", "releasedResetCycles"), 0), "/clock"),
    "memory-map": (_set(("memory", "ram", "base"), 0x30000000), "/memory"),
    "cpu-model": (_set(("cpu", "model"), "cortex-m33"), "/cpu"),
    "cpu-endian": (_set(("cpu", "endian"), "big"), "/cpu"),
    "cpu-mips-string": (_set(("cpu", "performanceMips"), "100"), "/cpu"),
    "execution-duration": (_set(("execution", "virtualDurationNs"), 1000000000), "/execution"),
    "irq-model-line": (_set(("irq", "modelLine"), 1), "/irq/modelLine"),
    "irq-nvic-line": (_set(("irq", "nvicLine"), 3), "/irq/nvicLine"),
    "irq-connected-string": (_set(("irq", "connected"), "true"), "/irq/connected"),
    "irq-connected-int": (_set(("irq", "connected"), 1), "/irq/connected"),
    "positive-case-disconnected-irq": (_set(("irq", "connected"), False), "/irq/connected"),
    "unknown-case": (_set(("caseId",), "user-defined-case"), "/caseId"),
    "trace-with-host-path": (_set(("trace",), {"format": "none", "path": "/tmp/trace.vcd"}), "/trace"),
    "trace-over-limit": (_set(("trace",), dict(TRACE_VCD, maxBytes=1 << 30)), "/trace"),
    "artifact-host-path": (_set(("firmwareArtifact", "uri"), "/home/user/firmware.elf"), "/firmwareArtifact/uri"),
    "artifact-file-url": (_set(("modelArtifact", "uri"), "file:///opt/model/libVtop.so"), "/modelArtifact/uri"),
    "artifact-shell-text": (_set(("firmwareArtifact", "uri"), "urn:x; rm -rf /"), "/firmwareArtifact/uri"),
    "artifact-uppercase-digest": (_set(("firmwareArtifact", "sha256"), "sha256:" + "A" * 64),
                                  "/firmwareArtifact/sha256"),
    "receipt-short-digest": (_set(("buildReceiptDigest",), "sha256:abc"), "/buildReceiptDigest"),
}


@pytest.mark.parametrize("label", sorted(EXTENSION_REJECTIONS))
def test_closed_profile_rejects_unsupported_extension_content(label):
    mutate, pointer = EXTENSION_REJECTIONS[label]
    documents = _admitted()
    mutate(documents["scenario.xdl.yaml"]["extensions"][RTL_NAMESPACE])
    found = _diagnostics(_compile(_json_sources(documents)))
    assert ("XDL-SEMANTIC-EXTENSION-SCHEMA", SCENARIO_EXT + pointer) in found, found
    assert {code for code, _ in found} == {"XDL-SEMANTIC-EXTENSION-SCHEMA"}


def test_negative_case_cannot_claim_a_connected_irq():
    documents = _admitted("irq-disconnected")
    documents["scenario.xdl.yaml"]["extensions"][RTL_NAMESPACE]["irq"]["connected"] = True
    assert _diagnostics(_compile(_json_sources(documents))) == {
        ("XDL-SEMANTIC-EXTENSION-SCHEMA", SCENARIO_EXT + "/irq/connected")}


def test_wrong_missing_or_incompatible_profile_resources_reject():
    sources = _admitted()
    changed = copy.deepcopy(sources)
    changed["rtl-verification-profile.xdl.yaml"]["spec"]["schemaRef"] = (
        "https://xverse.io/profiles/rtl-verification/v2/schema.json")
    assert _diagnostics(_compile(_json_sources(changed))) == {
        ("XDL-SEMANTIC-PROFILE-SCHEMA-MISSING", SCENARIO_EXT)}
    incompatible = copy.deepcopy(sources)
    incompatible["rtl-verification-profile.xdl.yaml"]["spec"]["compatibleApiVersions"] = ["xverse.io/xdl/v2"]
    # The core Profile schema already admits only the supported XDL API version.
    assert _diagnostics(_compile(_json_sources(incompatible))) == {
        ("XDL-SCHEMA-INVALID", "/spec/compatibleApiVersions/0")}
    for profile, pointer in (("rtl-verification-profile.xdl.yaml", SCENARIO_EXT),
                             ("experiment-lite-profile.xdl.yaml", "/extensions/io.xverse.experiment")):
        missing = {n: d for n, d in sources.items() if n != profile}
        assert ("XDL-SEMANTIC-PROFILE-MISSING", pointer) in _diagnostics(_compile(_json_sources(missing)))


@pytest.mark.parametrize(("document", "path", "field"), [
    ("deployment.xdl.yaml", ("spec", "targets", 0), "command"),
    ("deployment.xdl.yaml", ("spec", "bindings", 0), "hostPath"),
    ("deployment.xdl.yaml", ("spec", "artifacts", 0), "path"),
    ("system.xdl.yaml", ("spec", "devices", 1), "busWidth"),
    ("scenario.xdl.yaml", ("spec",), "script"),
])
def test_unknown_core_fields_reject(document, path, field):
    documents = _admitted()
    node = documents[document]
    for key in path:
        node = node[key]
    node[field] = "/bin/sh -c anything"
    pointer = "/" + "/".join(str(p) for p in path)
    assert ("XDL-SCHEMA-UNKNOWN-FIELD", pointer) in _diagnostics(_compile(_json_sources(documents)))


def _with_fourth_unit():
    documents = _admitted()
    system = documents["system.xdl.yaml"]["spec"]
    system["devices"].append({"id": "dma", "nodeId": "mcu", "capabilities": ["reference-dma"],
                              "supportedRealizationClasses": ["simulated"]})
    deployment = documents["deployment.xdl.yaml"]["spec"]
    extra = copy.deepcopy(deployment["bindings"][2])
    extra["id"] = "dma-binding"
    extra["logicalRef"]["element"] = "dma"
    extra["extensions"]["io.xverse.experiment"]["target"]["element"] = "dma-binding"
    deployment["bindings"].append(extra)
    return documents


def test_extra_runtime_unit_is_not_covered_by_the_fixed_nine_phase_graph():
    sources = _json_sources(_with_fourth_unit())
    submission = _submission(sources)  # still ordinary valid XDL; rejection is the finite graph's
    units = inspect_submission(submission, _host()).to_data()["units"]
    assert len(units) == 4
    with pytest.raises(ExecutionInputError, match="MPX-PHASE-COVERAGE"):
        _plan_nine_phases(submission)


def test_other_target_class_or_second_target_is_unsupported_by_the_host_binding():
    reclassed = _admitted()
    reclassed["deployment.xdl.yaml"]["spec"]["targets"][0]["targetClass"] = "container"
    second = _admitted()
    target = copy.deepcopy(second["deployment.xdl.yaml"]["spec"]["targets"][0])
    target["id"] = "second-target"
    second["deployment.xdl.yaml"]["spec"]["targets"].append(target)
    second["deployment.xdl.yaml"]["spec"]["bindings"][2]["targetId"] = "second-target"
    for documents in (reclassed, second):
        submission = _submission(_json_sources(documents))
        with pytest.raises(ExecutionInputError, match="MPX-TARGET-UNSUPPORTED"):
            inspect_submission(submission, _host())


def test_changed_phase_ownership_is_rejected_by_public_planning():
    submission = _submission(_json_sources(_admitted()))
    prepared = prepare_execution(submission, _host(), (_EchoOnlyStaticProvider(),))
    phases = [LifecyclePhase(pid, LOGICAL[element], PROVIDER_ID, op, needs, 10)
              for pid, element, op, needs in NINE_PHASES]
    with pytest.raises(ExecutionInputError, match="MPX-PHASE-OWNERSHIP"):
        plan_lifecycle(prepared, tuple(phases[:5]) + (replace(phases[5], provider_id="shell"),) + tuple(phases[6:]))
    with pytest.raises(ExecutionInputError, match="MPX-PHASE-COVERAGE"):
        plan_lifecycle(prepared, tuple(p for p in phases if p.phase_id != "ip-ready"))


# ---------------------------------------------------------------------------------------------
# RV-AC07 source-constant portion: design tables versus the ported sources
# ---------------------------------------------------------------------------------------------

def _source(relative):
    return (FIXTURE / relative).read_text()


def _rtl_extension():
    return _load_examples()["scenario.xdl.yaml"]["extensions"][RTL_NAMESPACE]


def _design_capture_table():
    text = (FEATURE / "design_draft.md").read_text()
    section = text.split("Every snapshot reads these seven unsigned32-bit words", 1)[1].split("\n\n", 2)[1]
    rows = re.findall(r"^\| (\w+) \| (0x[0-9a-f]{8}) \| ", section, re.M)
    return {name: int(address, 16) for name, address in rows}


def _firmware_registers():
    enum = re.search(r"enum \{(.*?)\};", _source("firmware/main.c"), re.S).group(1)
    return {name: int(value, 16) for name, value in re.findall(r"REG_(\w+) = (0x[0-9a-f]+)u", enum)}


def _ip_base():
    main = _source("firmware/main.c")
    bases = set(re.findall(r"\(volatile uint32_t \*\)\((0x[0-9a-f]+)u \+ offset\)", main))
    assert len(bases) == 1
    return int(bases.pop(), 16)


def test_seven_word_capture_table_matches_firmware_mailbox_and_rtl_registers():
    table = _design_capture_table()
    assert list(table) == ["verdictWord", "irqCount", "mailboxResult", "stage", "ipStatus", "ipResult", "pending"]
    main = _source("firmware/main.c")
    mailbox_base = int(re.search(r"\(Mailbox \*\)(0x[0-9a-f]+)u", main).group(1), 16)
    struct = re.search(r"typedef struct \{(.*?)\} Mailbox;", main, re.S).group(1)
    fields = re.findall(r"volatile uint32_t (\w+);", struct)
    assert fields == ["verdict", "irq_count", "result", "stage"]
    for index, design in enumerate(("verdictWord", "irqCount", "mailboxResult", "stage")):
        assert table[design] == mailbox_base + 4 * index
    registers, base = _firmware_registers(), _ip_base()
    assert (table["ipStatus"], table["ipResult"], table["pending"]) == (
        base + registers["STATUS"], base + registers["RESULT"], base + registers["PENDING"])
    mailbox = _rtl_extension()["memory"]["mailbox"]
    assert mailbox == {"base": mailbox_base, "size": 4 * len(fields)}


def test_register_map_bus_shape_and_completion_match_rtl_and_firmware():
    rtl = _source("rtl/top.sv")
    decoded = {int(a, 16): v.strip() for a, v in re.findall(r"8'h([0-9a-f]{2}): prdata = ([^;]+);", rtl)}
    registers = _firmware_registers()
    assert set(decoded) == set(registers.values()) == {0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x18}
    identifier = 0x58565254
    assert decoded[registers["ID"]] == f"32'h{identifier:08x}"
    assert f"ip_read(REG_ID) != 0x{identifier:08x}u" in _source("firmware/main.c")
    assert decoded[registers["STATUS"]] == "{30'd0, done, busy}"
    assert decoded[registers["PENDING"]] == "{31'd0, pending}"
    writes = set(re.findall(r"8'h([0-9a-f]{2}): (?:operand_a|operand_b|begin|if \(pwdata\[0\]\))", rtl))
    assert {int(a, 16) for a in writes} == {registers["A"], registers["B"], registers["CONTROL"], registers["PENDING"]}
    assert "remaining <= 4'd8;" in rtl  # completion after eight subsequent rising edges (design §8)
    bus = _rtl_extension()["bus"]
    assert re.search(r"input\s+logic \[(\d+):0\]\s+paddr", rtl).group(1) == str(bus["addressBits"] - 1)
    assert re.search(r"input\s+logic \[(\d+):0\]\s+pwdata", rtl).group(1) == str(bus["dataBits"] - 1)
    assert re.search(r"output logic \[(\d+):0\]\s+prdata", rtl).group(1) == str(bus["dataBits"] - 1)
    assert "assign pready = 1'b1;" in rtl and bus["waitStates"] is False
    assert "assign pslverr = 1'b0;" in rtl and bus["errorResponse"] is False
    adapter = _source("sim/renode_adapter.cpp")
    guard = re.search(r"if \(width != (\d+) \|\| address > 0x([0-9a-f]+)u \|\| \(address & (\d+)u\) != 0u\)", adapter)
    width, last, mask = int(guard.group(1)), int(guard.group(2), 16), int(guard.group(3))
    assert width * 8 == bus["dataBits"] and mask + 1 == bus["alignment"] and last + width == bus["size"]
    assert _ip_aperture_matches_platform(bus)


def _ip_aperture_matches_platform(bus):
    repl = _source("platform.repl")
    match = re.search(r"ip: CoSimulated\.CoSimulatedPeripheral @ sysbus <(0x[0-9a-f]+), \+(0x[0-9a-f]+)>", repl)
    return (int(match.group(1), 16), int(match.group(2), 16)) == (bus["base"], bus["size"]) == (_ip_base(), 0x100) \
        and re.search(r"maxWidth: (\d+)", repl).group(1) == str(bus["dataBits"])


def test_memory_map_and_cpu_match_platform_linker_and_build_flags():
    extension = _rtl_extension()
    repl = _source("platform.repl")
    for name in ("rom", "ram"):
        match = re.search(rf"^{name}: Memory\.MappedMemory @ sysbus (0x[0-9a-f]+)\n\s+size: (0x[0-9a-f]+)", repl, re.M)
        assert {"base": int(match.group(1), 16), "size": int(match.group(2), 16)} == extension["memory"][name]
    link = _source("firmware/link.ld")
    rom = re.search(r"ROM \(rx\)\s+: ORIGIN = (0x[0-9a-f]+), LENGTH = (\d+)K", link)
    ram = re.search(r"RAM \(rwx\) : ORIGIN = (0x[0-9a-f]+), LENGTH = (\d+)K - (\d+)", link)
    memory = extension["memory"]
    assert (int(rom.group(1), 16), int(rom.group(2)) * 1024) == (memory["rom"]["base"], memory["rom"]["size"])
    # Linker RAM excludes exactly the mailbox words at the RAM base.
    assert int(ram.group(1), 16) == memory["ram"]["base"] + memory["mailbox"]["size"]
    assert int(ram.group(2)) * 1024 - int(ram.group(3)) == memory["ram"]["size"] - memory["mailbox"]["size"]
    assert memory["mailbox"]["base"] == memory["ram"]["base"]
    cpu = extension["cpu"]
    assert f'cpuType: "{cpu["model"]}"' in repl
    assert f"PerformanceInMips: {cpu['performanceMips']}" in repl
    cmake = _source("CMakeLists.txt")
    assert f"-mcpu={cpu['model']}" in cmake and "-mthumb" in cmake
    assert cpu["endian"] == "little" and "big-endian" not in cmake and "-mbig" not in cmake


def test_irq_line_matches_adapter_platform_vector_table_and_negative_wiring():
    irq = _rtl_extension()["irq"]
    adapter = _source("sim/renode_adapter.cpp")
    assert re.findall(r"registerInterrupt\(&top\.irq, (\d+)\)", adapter) == [str(irq["modelLine"])]
    repl = _source("platform.repl")
    assert "cosimToRenodeSignalRange: <0, +1>" in repl
    assert re.findall(r"^\s+(\d+) -> nvic@(\d+)$", repl, re.M) == [(str(irq["modelLine"]), str(irq["nvicLine"]))]
    startup = _source("firmware/startup.c")
    vectors = re.search(r"const uintptr_t vectors\[(\d+)\] = \{(.*?)\};", startup, re.S)
    entries = re.findall(r"\(uintptr_t\)&?(\w+)", vectors.group(2))
    assert int(vectors.group(1)) == len(entries) == 16 + irq["nvicLine"] + 1
    assert entries[16 + irq["nvicLine"]] == "IP_IRQHandler"
    main = _source("firmware/main.c")
    enable_bit = 1 << irq["nvicLine"]
    assert f"*(volatile uint32_t *)0xe000e100u = {enable_bit}u; // NVIC_ISER0" in main
    assert "assign irq = pending && irq_enable;" in _source("rtl/top.sv")
    # The negative case removes exactly that one mapping (connected:false), nothing else.
    runner = _source("run.py")
    assert f'mapping = "    {irq["modelLine"]} -> nvic@{irq["nvicLine"]}\\n"' in runner


def test_reset_sequence_matches_pinned_integration_library_and_fixture():
    clock = _rtl_extension()["clock"]
    assert clock == {"ipHz": 1000000, "resetPolarity": "active-high",
                     "assertedResetCycles": 1, "releasedResetCycles": 1}
    assert f"frequency: {clock['ipHz']}" in _source("platform.repl")
    rtl = _source("rtl/top.sv")
    assert re.search(r"always_ff @\(posedge clk\) begin\s+if \(rst\) begin", rtl)  # synchronous active-high
    adapter = _source("sim/renode_adapter.cpp")
    assert "bus.prst = &top.rst;" in adapter  # RV-T005 holds the bus by value (was bus->prst)
    definition = re.compile(r"#\s*define\s+RESET_ACTIVE_LOW|-DRESET_ACTIVE_LOW|definitions\([^)]*RESET_ACTIVE_LOW")
    for relative in ("sim/renode_adapter.cpp", "CMakeLists.txt", "sim/rtl_test.cpp"):
        assert not definition.search(_source(relative)), relative
    fixture_reset = re.search(r"void reset\(\)\s*\{(.*?)\n    \}", _source("sim/rtl_test.cpp"), re.S).group(1)
    assert re.findall(r"top\.rst = (\d);\s+tick\(\);", fixture_reset) == ["1", "0"]

    renode_root = os.environ.get("RENODE_ROOT")
    if not renode_root:
        pytest.skip("RENODE_ROOT is not set; pinned IntegrationLibrary apb3.cpp is unavailable")
    apb3 = (Path(renode_root) / "plugins/IntegrationLibrary/src/buses/apb3.cpp").read_text()
    body = re.search(r"void APB3::reset\(\)\s*\{(.*?)\n\}", apb3, re.S).group(1)
    active_high = re.search(r"#else(.*?)#endif", body, re.S).group(1)
    steps = re.findall(r"\*prst = (\d);\s+tick\(true\);", active_high)
    # Asserted (1) for exactly one tick, then released (0) for exactly one tick.
    assert steps == ["1", "0"]
    assert steps.count("1") == clock["assertedResetCycles"] and steps.count("0") == clock["releasedResetCycles"]


def test_expected_signatures_follow_from_firmware_source():
    main = _source("firmware/main.c")
    assert "halt_with_verdict(0x600d600du);" in main and "halt_with_verdict(0xbad00000u | code);" in main
    assert re.search(r"ip_write\(REG_A, 0xffffffffu\);\s+ip_write\(REG_B, 2u\);", main)
    assert (0xFFFFFFFF + 2) & 0xFFFFFFFF == 1 and "mailbox->result != 1u" in main
    assert re.search(r"ip_write\(REG_A, 0x12345678u\);\s+ip_write\(REG_B, 0x11111111u\);", main)
    assert 0x12345678 + 0x11111111 == 0x23456789 and "mailbox->result != 0x23456789u" in main
    # Disconnected IRQ: stage 6 is the last stage before the IRQ wait, which fails with code 8.
    irq_wait = main.split("mailbox->stage = 6u;", 1)[1].split("mailbox->stage = 7u;", 1)[0]
    assert "fail(8u);" in irq_wait and 0xBAD00000 | 8 == 0xBAD00008
    assert main.rstrip().endswith("mailbox->stage = 8u;\n    halt_with_verdict(0x600d600du);\n}")
