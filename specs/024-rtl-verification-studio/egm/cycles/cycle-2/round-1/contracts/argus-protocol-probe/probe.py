"""Author protocol check only: real XDL/Argus APIs, synthetic nonexecution data.

This is a design verification aid, not a provider implementation or an RV-AC12
acceptance test. It never creates a runtime permit or starts native/Studio work.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
from pathlib import Path
import sys
import time


SDK_REVISION = "7e6f91e385f836f0f0e944b8c830aee930f5c771"
SCOPE = "AUTHOR_ARGUS_PROTOCOL_ONLY_SYNTHETIC_NONEXECUTION"
NS = "io.xverse.rtl.verification"
CONTRACT = "urn:xverse:verification:m55-apb3-reference:v1"
UNRESOLVED = "ARGUS2-REASON-UNRESOLVED-CAUSATION"
EXTENSION_KEYS = frozenset((
    "version", "stage", "runId", "snapshotId", "planDigest",
    "inputSemanticDigest", "contractRef", "providerId", "providerVersion",
    "implementationDigest", "installationDigest", "captureDigest",
    "provenanceDigest", "controlOperationId", "controlObservedElapsedNs",
    "artifacts", "reasonCodes",
))


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def substitute(value, values):
    if isinstance(value, str) and value.startswith("{{") and value.endswith("}}"):
        return values[value[2:-2]]
    if isinstance(value, list):
        return [substitute(item, values) for item in value]
    if isinstance(value, dict):
        return {key: substitute(item, values) for key, item in value.items()}
    return value


def file_facts(root):
    return {
        path.relative_to(root).as_posix(): {
            "sha256": digest(path.read_bytes()), "sizeBytes": path.stat().st_size,
        }
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    sdk = args.sdk_root.resolve()
    output = args.output_root.resolve()
    if output.exists():
        parser.error("output root must be fresh; existing evidence is never overwritten")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(sdk / "src"))
    import xverse_xdl
    import xverse.argus as argus
    from xverse_xdl import SourceInput, compile_experiment_sources
    from xverse.maestro.execution import (
        CanonicalSubmission, EffectiveConfiguration, ExperimentSelection,
        InspectionHost, SchemaPin, TargetBinding, prepare_execution,
    )

    contracts = Path(__file__).resolve().parent.parent
    template_root = contracts / "reference-xdl"
    paths = sorted(template_root.glob("*.template.json"))
    assert {p.name for p in paths} == {
        "component.xdl.template.json", "system.xdl.template.json",
        "deployment.xdl.template.json", "scenario.xdl.template.json",
        "experiment-lite-profile.xdl.template.json",
        "rtl-verification-profile.xdl.template.json",
    }
    # Same documented, explicitly nonexecutable substitutions as static-probe.py.
    fixture = {
        key + "_DIGEST": digest(("STATIC-NONEXECUTABLE-GRAPH-FIXTURE:" + key).encode())
        for key in ("FIRMWARE", "MODEL", "BUILD_RECEIPT")
    }
    fixture.update({
        key + "_URI": "urn:xverse:artifact:sha256:" + fixture[key + "_DIGEST"].split(":")[1]
        for key in ("FIRMWARE", "MODEL", "BUILD_RECEIPT")
    })
    fixture.update(CASE_ID="poll-and-irq", IRQ_CONNECTED=True, TRACE={"format": "none"})
    documents = tuple(
        (path.name.replace(".template", ""),
         encoded(substitute(json.loads(path.read_bytes()), fixture)) + b"\n")
        for path in paths
    )
    schemas = [sdk / "xdl/profiles/experiment-lite-v0.1.schema.json",
               contracts / "rtl-profile.schema.json"]
    compiled = compile_experiment_sources(
        [SourceInput(name, data) for name, data in documents],
        profile_schema_paths=schemas, run_id="static-graph-check",
    )
    assert compiled.is_valid, repr(compiled.diagnostics)
    plan = compiled.plan
    request = CanonicalSubmission(
        "static-graph-check", documents, "sha256:" + plan["digest"]["value"],
        "sha256:" + plan["provenance"]["inputSemanticDigest"]["value"],
        ExperimentSelection(*(plan["selection"][key]["uri"]
                              for key in ("system", "deployment", "scenario"))),
    )
    implementation_digest = digest(b"STATIC-GRAPH-ONLY-NO-RUNTIME-PROVIDER")
    host = InspectionHost(
        "synthetic-argus-protocol-host",
        (TargetBinding("rtl-process-target", "renode.verilator", implementation_digest,
                       ("simulated",), ("process",)),),
        tuple(SchemaPin(path, digest(path.read_bytes())) for path in schemas),
    )

    class StaticProvider:
        """Only the existing static probe's echo preparation, never execution."""
        provider_id = "renode.verilator"

        def prepare_effective_configuration(self, submission, inspection):
            return EffectiveConfiguration(submission.documents, b"{}")

    provider = StaticProvider()
    provider.implementation_digest = implementation_digest
    prepared = prepare_execution(request, host, (provider,))
    inspected = prepared.inspection.to_data()
    plan = inspected["plan"]  # Complete actual public-inspection output, never constructed by this probe.
    assert len(inspected["units"]) == 3
    assert "sha256:" + plan["digest"]["value"] == request.expected_plan_digest
    previous = json.loads((template_root / "static-probe.stdout.json").read_bytes())
    previous_record = next(item for item in previous["records"]
                           if item["caseId"] == "poll-and-irq" and item["trace"] == "none")
    source_digests = {name: digest(data) for name, data in documents}
    assert previous_record["planDigest"] == request.expected_plan_digest
    assert previous_record["inputSemanticDigest"] == request.expected_input_semantic_digest
    assert previous_record["sourceDigests"] == source_digests

    output.mkdir(parents=True)
    inputs = output / "synthetic-inputs"
    inputs.mkdir()
    for name, data in documents:
        (inputs / name).write_bytes(data)
    (output / "actual-compiled-plan.json").write_bytes(encoded(plan) + b"\n")
    (output / "SCOPE.json").write_bytes(encoded({
        "scope": SCOPE, "nativeExecution": "NOT_RUN", "studioExecution": "NOT_RUN",
        "firmwareVerdict": "unknown", "executionAllowed": False,
        "artifactContent": "Synthetic protocol fixtures, not valid hardware captures or provenance",
        "planOrigin": "Actual public compiler and inspection over exact six reference templates",
        "identityAuthority": "Synthetic fixture identities; no enrollment or trust admission",
    }) + b"\n")
    limits = argus.EvidenceLimits(
        max_events=128, max_event_bytes=8192, max_id_length=128, max_text_length=256,
        max_payload_bytes=4096, max_artifacts=16, max_obligations=16,
        max_diagnostic_count=128, max_manifest_bytes=262144,
        max_causal_index_entries=256, max_read_records=128,
    )

    def run_case(name, *, bad_correlation=False, with_control=False):
        started_ns = time.monotonic_ns()
        run_id = "synthetic-argus-protocol-" + name
        root = output / name
        elapsed = lambda: time.monotonic_ns() - started_ns
        source_clock = lambda ns: {"domain": "host-monotonic-elapsed", "unit": "ns", "value": ns}
        writer = argus.EvidenceStore.open_run(
            root, run_id=run_id, plan=plan,
            run_envelope={"runId": run_id, "openedAt": source_clock(elapsed())},
            source_byte_digests={key: value.split(":")[1] for key, value in source_digests.items()},
            limits=limits, obligations=(), clocks={"source": source_clock(elapsed())},
        )
        artifacts = []
        capture_digest = None
        provenance_digest = None
        operation_id = None
        observed_ns = None
        event_count = 0
        extension_sizes = []
        emitted = []

        def emit(stage):
            nonlocal event_count
            event_count += 1
            extension = {
                "version": "1.0", "stage": stage, "runId": run_id,
                "snapshotId": "synthetic-protocol-snapshot",
                "planDigest": request.expected_plan_digest,
                "inputSemanticDigest": request.expected_input_semantic_digest,
                "contractRef": CONTRACT, "providerId": "renode.verilator",
                "providerVersion": "0.1.0", "implementationDigest": implementation_digest,
                "installationDigest": digest(b"SYNTHETIC-PROTOCOL-FIXTURE-NO-INSTALLATION"),
                "captureDigest": capture_digest, "provenanceDigest": provenance_digest,
                "controlOperationId": operation_id, "controlObservedElapsedNs": observed_ns,
                "artifacts": list(artifacts),
                "reasonCodes": ["RTL_CANCELLED"] if operation_id else [],
            }
            assert set(extension) == EXTENSION_KEYS
            extension_size = len(encoded(extension))
            assert extension_size <= 4096
            extension_sizes.append(extension_size)
            event_clock = source_clock(elapsed())
            assert 0 <= event_clock["value"] <= 2**53 - 1
            assert event_count <= 120
            writer.append_event(
                event_id="hw-event-" + str(event_count), producer_id="renode.verilator",
                producer_sequence=event_count, event_kind="annotation",
                correlation_id=run_id if bad_correlation else None,
                clocks={"source": event_clock},
                annotation={"text": "RTL verification observation"},
                extensions={NS: extension},
            )  # Deliberately no causation_id argument.
            emitted.append(extension)

        emit("initialized")
        if with_control:
            # Fixture-selected intent only: no owner/user/Studio request was sent.
            operation_id = "synthetic-protocol-cancel-intent"
            observed_ns = str(elapsed())
            emit("control-observed")
        for role in ("capture", "provenance"):
            filename = role + ".json"
            data = encoded({
                "schemaVersion": "xverse.argus-protocol-fixture/1.0",
                "scope": SCOPE, "syntheticRole": role, "runId": run_id,
                "nativeExecution": "NOT_RUN", "studioExecution": "NOT_RUN",
                "firmwareVerdict": "unknown", "executionAllowed": False,
                "notAValidHardwareArtifact": True,
            }) + b"\n"
            (root / filename).write_bytes(data)
            artifact_digest = digest(data)
            indexed = writer.record_artifact(
                filename, media_type="application/json", schema_version="1.0", role="evidence",
            )
            assert indexed["sha256"] == artifact_digest.split(":")[1]
            assert indexed["bytes"] == len(data)
            artifacts.append({
                "artifactId": "a-" + digest(encoded([run_id, filename, artifact_digest])).split(":")[1][:32],
                "sha256": artifact_digest, "sizeBytes": len(data), "role": role,
            })
            if role == "capture":
                capture_digest = artifact_digest
            else:
                provenance_digest = artifact_digest
        emit("capture-retained")
        emit("run-finalized")
        writer.flush_buffer()
        final = writer.finalize(finalized_at=source_clock(elapsed()))
        reader = argus.EvidenceStore.read_run(root, limits=limits)
        records = reader.records()
        records_public, _checkpoint = argus.EvidenceStore.read_records(root, limits=limits)
        assert list(records_public) == records
        assert reader.manifest == final.data
        assert len(records) == event_count
        assert all(record["extensions"][NS] == extension
                   for record, extension in zip(records, emitted))
        assert all("causationId" not in record for record in records)
        assert [record["producerSequence"] for record in records] == list(range(1, event_count + 1))
        assert [record["eventId"] for record in records] == ["hw-event-" + str(i) for i in range(1, event_count + 1)]
        if bad_correlation:
            assert run_id not in {record["eventId"] for record in records}
            assert final.evidence_status == "incomplete"
            assert reader.assessed_evidence_status == "incomplete"
            assert UNRESOLVED in final.evidence_reasons
            assert UNRESOLVED in reader.assessed_evidence_reasons
        else:
            assert all("correlationId" not in record for record in records)
            assert final.evidence_status == "complete"
            assert reader.recorded_evidence_status == "complete"
            assert reader.assessed_evidence_status == "complete"
            assert final.evidence_reasons == []
            assert reader.assessed_evidence_reasons == []
            assert final.diagnostics == ()
            assert reader.diagnostics == ()
        if with_control:
            assert sum(item["stage"] == "control-observed" for item in emitted) == 1
            assert emitted[0]["controlOperationId"] is None
            assert all(item["controlOperationId"] == operation_id and
                       item["controlObservedElapsedNs"] == observed_ns for item in emitted[1:])
        return {
            "name": name, "protocolCheck": "PASS", "runId": run_id,
            "correlationArgument": "runId" if bad_correlation else None,
            "causationArgument": "omitted", "syntheticControlIntent": with_control,
            "eventCount": event_count, "extensionSizesBytes": extension_sizes,
            "writerState": final.writer_state,
            "recordedEvidenceStatus": reader.recorded_evidence_status,
            "assessedEvidenceStatus": reader.assessed_evidence_status,
            "recordedEvidenceReasons": reader.recorded_evidence_reasons,
            "assessedEvidenceReasons": reader.assessed_evidence_reasons,
            "writerDiagnosticCodes": [item.code for item in final.diagnostics],
            "readerDiagnosticCodes": [item.code for item in reader.diagnostics],
            "actualPublicManifest": reader.manifest, "actualPublicRecords": records,
            "retainedFiles": file_facts(root),
        }

    cases = [run_case("corrected-normal"),
             run_case("corrected-control", with_control=True),
             run_case("runid-negative", bad_correlation=True)]
    loaded_sources = {}
    for module_name, module in sorted(sys.modules.items()):
        path_value = getattr(module, "__file__", None)
        if path_value:
            path = Path(path_value).resolve()
            if path.is_relative_to(sdk) and path.suffix == ".py":
                loaded_sources[module_name] = {"path": path.relative_to(sdk).as_posix(),
                                               "sha256": digest(path.read_bytes())}
    dependencies = {}
    for package in ("jsonschema", "referencing", "ruamel.yaml", "rpds-py", "attrs"):
        dependencies[package] = importlib.metadata.version(package)
    print(json.dumps({
        "scope": SCOPE, "protocolCheck": "PASS",
        "nativeExecution": "NOT_RUN", "studioExecution": "NOT_RUN",
        "firmwareVerdict": "unknown", "providerAdmission": "NOT_IMPLEMENTED",
        "runtimeAcceptance": "NOT_CLAIMED", "rvAc12": "NOT_CLOSED",
        "identityAuthority": "All hardware/provider/installation identities are synthetic fixtures",
        "syntheticArtifactContent": "Not validated as capture/provenance; not hardware evidence",
        "sdkRevisionDeclared": SDK_REVISION,
        "moduleVersions": {"xverse_xdl": xverse_xdl.__version__, "argus": argus.ARGUS_VERSION,
                           "argusEventSchema": argus.EVENT_SCHEMA_VERSION,
                           "argusManifest": argus.MANIFEST_VERSION},
        "dependencyVersions": dependencies, "pythonVersion": platform.python_version(),
        "limits": limits.to_data(), "obligations": [],
        "plan": {"origin": "public compile_experiment_sources + prepare_execution inspection",
                 "caseId": "poll-and-irq", "trace": "none", "templateCount": 6,
                 "planDigest": request.expected_plan_digest,
                 "inputSemanticDigest": request.expected_input_semantic_digest,
                 "matchesExistingStaticProbe": True, "sourceDigests": source_digests,
                 "syntheticSubstitutions": fixture,
                 "templates": {p.name: digest(p.read_bytes()) for p in paths},
                 "schemaDigests": {"experiment-lite": digest(schemas[0].read_bytes()),
                                   "rtl-verification": digest(schemas[1].read_bytes())}},
        "checks": cases, "loadedSdkSources": loaded_sources,
        "retainedOutputFiles": file_facts(output),
    }, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
