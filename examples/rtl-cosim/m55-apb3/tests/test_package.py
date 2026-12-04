"""Package validator and publication tests (feature 024, RV-T004).

These use inert, visibly synthetic fixtures of the receipt validator, outer
receipt checks and transactional publication. They never call ``package``
against a qualified build and need no successful receipt to exist, which keeps
qualification and packaging acyclic. Each test first proves its synthetic
fixture is accepted, so every refusal below is caused by the single mutation.
"""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location("reference_runner", Path(__file__).parents[1] / "run.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

QUALIFICATION_ID = "20261127T000000Z-5e1f7e57"
NONCES = {"poll-and-irq": "1" * 32, "irq-disconnected": "2" * 32}
COMMAND_IDS = ["configure", "compile", "rtl", "runner", "robot", "direct-capture", "package-validator"]
SOURCE_REVISION = "a" * 40
ORIGIN_REVISION = "b" * 40


def pin(data):
    return {"sizeBytes": len(data), "sha256": runner.bytes_digest(data)}


class SyntheticWorld:
    """A complete, self-consistent synthetic build root, receipt and bundle."""

    def __init__(self, root: Path):
        self.root = root
        self.build = root / "build"
        self.evidence = self.build / "evidence" / QUALIFICATION_ID
        (self.evidence / "commands").mkdir(parents=True)
        fixture = runner.FIXTURE_REL
        self.templates = {
            "capture.py.in": b"# SYNTHETIC capture template\n",
            "platform.repl": b"SYNTHETIC platform\n    0 -> nvic@0\n",
            "platform-no-irq.repl": b"SYNTHETIC platform\n    // Deliberately disconnected for the negative test.\n",
            "run.resc.in": b"# SYNTHETIC run template\n",
        }
        sources = {f"{fixture}/{relative}": self.templates[name] for name, relative in runner.TEMPLATE_SOURCES.items()}
        sources[f"{fixture}/rtl/top.sv"] = b"module top; endmodule // SYNTHETIC\n"
        sources[f"{fixture}/run.py"] = b"# SYNTHETIC runner\n"
        covered = sorted(({"path": path, **pin(data)} for path, data in sources.items()), key=lambda i: i["path"])
        self.provenance = json.dumps({
            "schemaVersion": "xverse.rtl-source-provenance/1.0", "referenceRevision": runner.REFERENCE_REVISION,
            "successorRevision": ORIGIN_REVISION, "dirtyDiffDigest": None,
            "files": [{**item, "sourceRevision": ORIGIN_REVISION} for item in covered],
            "limitations": ["SYNTHETIC test fixture; not a source statement."]}, indent=2).encode() + b"\n"
        sources[runner.PROVENANCE_REL] = self.provenance
        self.binaries = {"firmware.elf": b"\x7fELF SYNTHETIC firmware", "libVtop.so": b"\x7fELF SYNTHETIC model",
                         "rtl_test": b"\x7fELF SYNTHETIC rtl_test", "compat/renode_bus.cpp": b"// SYNTHETIC compat\n".ljust(
                             8834 + len(runner.COMPAT_NEW) - len(runner.COMPAT_OLD), b" ")}
        closure = {"files": [{"path": "plugins/IntegrationLibrary/src/renode_bus.cpp", "sizeBytes": 8834,
                              "sha256": runner.COMPAT_ORIGINAL_SHA256},
                             {"path": "renode", **pin(b"SYNTHETIC apphost")}], "links": runner.RENODE_LINKS}
        self.measurement = SimpleNamespace(
            source_revision=SOURCE_REVISION,
            source_files=sorted(({"path": path, **pin(data)} for path, data in sources.items()),
                                key=lambda item: item["path"]),
            tools=[{"name": name, "version": "SYNTHETIC", "executableSha256": runner.bytes_digest(name.encode())}
                   for name in runner.TOOL_NAMES],
            helper_revision=runner.HELPER_REVISION, integration=runner.integration_manifest(closure),
            closure=closure, templates={name: pin(data) for name, data in sorted(self.templates.items())},
            artifacts={key: {"path": relative, **pin(self.binaries[relative])}
                       for key, (relative, _limit) in runner.ARTIFACTS.items()},
            provenance_bytes=self.provenance, rtl_source_digest=None)
        self.measurement.rtl_source_digest = runner.rtl_source_digest(self.measurement.source_files)
        m = self.measurement
        self.inputs = {
            "sourceRevision": SOURCE_REVISION, "dirtyDiffDigest": None,
            "sourceFilesDigest": runner.object_digest(m.source_files),
            "toolIdentityDigest": runner.object_digest(m.tools), "helperRevision": runner.HELPER_REVISION,
            "integrationSourceDigest": runner.object_digest(m.integration),
            "compatibilitySourceDigest": m.artifacts["compatibilitySource"]["sha256"],
            "renodeClosureDigest": runner.object_digest(closure),
            "firmwareDigest": m.artifacts["firmware"]["sha256"], "modelDigest": m.artifacts["model"]["sha256"],
            "rtlTestDigest": m.artifacts["rtlTest"]["sha256"], "templateDigest": runner.object_digest(m.templates),
            "traceCapability": "none"}
        self.receipt = self.make_receipt()
        self.path = self.evidence / "verification-receipt.json"
        self.write(self.receipt)

    def make_receipt(self, inputs=None, nonces=None):
        inputs = inputs or self.inputs
        nonces = nonces or NONCES
        commands = []
        for command_id in COMMAND_IDS + (["trace"] if inputs["traceCapability"] == "vcd" else []):
            logs = {}
            for stream in ("stdout", "stderr"):
                data = f"SYNTHETIC {command_id} {stream}\n".encode()
                path = self.evidence / "commands" / f"{command_id}.{stream}.log"
                path.write_bytes(data)
                logs[stream] = {**{"sha256": runner.bytes_digest(data), "sizeBytes": len(data)}, "truncatedBytes": 0}
            commands.append({"commandId": command_id, "argv": ["${PYTHON}", "SYNTHETIC-NOT-EXECUTED"],
                             "workingDirectoryRole": "repo-root", "startedAt": "2026-11-27T00:00:00.000Z",
                             "finishedAt": "2026-11-27T00:00:01.000Z", "exitCode": 0, "timedOut": False,
                             "cancelled": False, **logs})
        cases = []
        for case_id in runner.CASE_IDS:
            identity = runner.derive_identities(inputs, QUALIFICATION_ID, case_id, nonces[case_id])
            cases.append({"caseId": case_id,
                          "ready": self.blob(runner.canonical(runner.expected_ready(identity))),
                          "capture": self.blob(runner.canonical(runner.expected_capture(identity, case_id))),
                          "stop": {"aliveAfterCapture": True, "stopMarkerPublished": True, "released": True,
                                   "exitCode": 0, "escalated": False, "receiptToExitNs": "50000000"}})
        return {"schemaVersion": "xverse.rtl-verification-receipt/1.0", "qualificationId": QUALIFICATION_ID,
                "operation": "qualify", "status": "pass", "startedAt": "2026-11-27T00:00:00.000Z",
                "finishedAt": "2026-11-27T00:01:00.000Z", "inputs": inputs,
                "checks": [{"checkId": check, "caseIds": runner.REQUIRED_CASE_IDS[check],
                            "expectedCount": len(runner.REQUIRED_CASE_IDS[check]),
                            "passedCount": len(runner.REQUIRED_CASE_IDS[check]), "failedCount": 0,
                            "skippedCount": 0, "status": "pass", "commandIds": runner.CHECK_COMMANDS[check]}
                           for check in runner.check_order(inputs["traceCapability"])],
                "commands": commands, "directCases": cases}

    @staticmethod
    def blob(data):
        return {"sha256": runner.bytes_digest(data), "sizeBytes": len(data),
                "contentBase64": runner.base64.b64encode(data).decode()}

    def write(self, receipt=None, data=None):
        self.path.write_bytes(data if data is not None else runner.canonical(receipt))

    def validate(self, inputs=None, path=None, build=None):
        return runner.validate_verification_receipt(build or self.build, path or self.path, inputs or self.inputs)

    def members(self):
        receipt = runner.build_outer_receipt(self.measurement, self.receipt)
        receipt_bytes = runner.canonical(receipt)
        members = {"firmware.elf": self.binaries["firmware.elf"], "libVtop.so": self.binaries["libVtop.so"],
                   "build-receipt.json": receipt_bytes, "reference-provenance.json": self.provenance,
                   **self.templates}
        manifest = runner.bundle_manifest(SOURCE_REVISION, runner.bytes_digest(receipt_bytes), members)
        return {**members, "bundle-manifest.json": runner.canonical(manifest)}


GIT_ENVIRONMENT = {**os.environ, "GIT_AUTHOR_NAME": "synthetic", "GIT_AUTHOR_EMAIL": "synthetic@invalid",
                   "GIT_COMMITTER_NAME": "synthetic", "GIT_COMMITTER_EMAIL": "synthetic@invalid"}


def git_run(repo, *arguments):
    return subprocess.run([shutil.which("git"), "-C", str(repo), *arguments], check=True, env=GIT_ENVIRONMENT,
                          capture_output=True, text=True).stdout.strip()


def synthetic_runtime(root: Path) -> Path:
    """A tiny runtime tree with the one admitted link and an IntegrationLibrary file."""
    runtime = root / "runtime"
    (runtime / "plugins/IntegrationLibrary/libs/socket-cpp").mkdir(parents=True)
    (runtime / "plugins/IntegrationLibrary/libs/socket-cpp/Socket.h").write_bytes(b"// SYNTHETIC\n")
    (runtime / "plugins/IntegrationLibrary/src").mkdir()
    (runtime / "plugins/IntegrationLibrary/src/renode_bus.cpp").write_bytes(b"// SYNTHETIC bus\n")
    (runtime / "plugins/SystemCModule/lib").mkdir(parents=True)
    os.symlink("../../IntegrationLibrary/libs/socket-cpp", runtime / "plugins/SystemCModule/lib/socket-cpp")
    (runtime / "renode").write_bytes(b"SYNTHETIC apphost")
    return runtime


class PackageValidatorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.world = SyntheticWorld(Path(self.directory.name))
        receipt, data = self.world.validate()
        self.assertEqual(data, runner.canonical(receipt))

    def tearDown(self):
        self.directory.cleanup()

    def mutate(self, change):
        receipt = json.loads(runner.canonical(self.world.receipt))
        change(receipt)
        self.world.write(receipt)

    def test_changed_input_refused(self):
        # Any current source/tool/runtime/artifact/template change after
        # qualification makes the explicitly selected receipt stale.
        for key in runner.INPUT_KEYS:
            if key in {"dirtyDiffDigest", "traceCapability"}:
                continue
            current = dict(self.world.inputs)
            current[key] = ("c" * 40) if key.endswith("Revision") else runner.bytes_digest(b"changed " + key.encode())
            with self.subTest(key), self.assertRaisesRegex(runner.RunFailure, f"Receipt input {key} differs"):
                self.world.validate(inputs=current)
        # Trace capability is measured from the current model bytes: a receipt
        # for the other capability (trace upgrade or downgrade) is stale.
        with self.subTest("trace-upgrade"), self.assertRaisesRegex(runner.RunFailure,
                                                                   "Receipt input traceCapability differs"):
            self.world.validate(inputs={**self.world.inputs, "traceCapability": "vcd"})
        vcd_inputs = {**self.world.inputs, "traceCapability": "vcd"}
        self.world.write(self.world.make_receipt(inputs=vcd_inputs))
        with self.subTest("trace-downgrade"), self.assertRaisesRegex(runner.RunFailure,
                                                                     "Receipt input traceCapability differs"):
            self.world.validate()
        self.world.write(self.world.receipt)
        self.world.validate()
        for name, model in {"none": b"\x7fELF..xverse-trace-capability:none\0..",
                            "vcd": b"\x7fELF..xverse-trace-capability:vcd\0.."}.items():
            self.assertEqual(runner.model_trace_capability(model), name)
        for name, model in {"missing": b"\x7fELF SYNTHETIC model",
                            "unknown": b"xverse-trace-capability:fst\0",
                            "duplicate": b"xverse-trace-capability:none\0xverse-trace-capability:vcd\0"}.items():
            with self.subTest(marker=name), self.assertRaisesRegex(runner.RunFailure, "trace capability marker"):
                runner.model_trace_capability(model)
        # A changed outer source/template/artifact fact also breaks the
        # mandatory outer cross-checks even when the embedded receipt is intact.
        receipt = runner.build_outer_receipt(self.world.measurement, self.world.receipt)
        for path, value in ((("artifacts", "rtlTest", "sha256"), runner.bytes_digest(b"other rtl_test")),
                            (("templates", "capture.py.in", "sha256"), runner.bytes_digest(b"other template")),
                            (("sourceFiles", 0, "sha256"), runner.bytes_digest(b"other source"))):
            changed = json.loads(runner.canonical(receipt))
            target = changed
            for part in path[:-1]:
                target = target[part]
            target[path[-1]] = value
            with self.subTest(path), self.assertRaises(runner.RunFailure):
                runner.check_outer_receipt(changed)
        # Generated compatibility size must follow the exact transformation
        # (build-receipt example case compatibility-generated-size-mismatch).
        manifest = json.loads(runner.canonical(receipt))
        bus = [item for item in manifest["integrationSourceManifest"]["files"] if item["path"] == "src/renode_bus.cpp"]
        expected = bus[0]["sizeBytes"] + len(runner.COMPAT_NEW) - len(runner.COMPAT_OLD)
        manifest["artifacts"]["compatibilitySource"]["sizeBytes"] = expected + 1
        with self.assertRaisesRegex(runner.RunFailure, "COMPATIBILITY_TRANSFORM"):
            runner.check_outer_receipt(manifest)
        for mutate in (lambda r: r["sourceFiles"][0].update(extra=1), lambda r: r["sourceFiles"][0].update(path="../x"),
                       lambda r: r["tools"][0].update(version=""), lambda r: r["tools"].reverse(),
                       lambda r: r["integrationSourceManifest"]["files"][0].update(sizeBytes=16 * 1024 * 1024 + 1)):
            changed = json.loads(runner.canonical(receipt))
            mutate(changed)
            with self.subTest("entry-shape"), self.assertRaises(runner.RunFailure):
                runner.check_outer_receipt(changed)

        # The RTL source identity is the one-member composite, never the raw
        # leaf, and the member set is closed.
        files = world.measurement.source_files if (world := self.world) else None
        composite = runner.rtl_source_digest(files)
        raw = [item for item in files if item["path"] == runner.RTL_MEMBER][0]["sha256"]
        self.assertNotEqual(composite, raw)
        self.assertEqual(composite, runner.bytes_digest(runner.canonical([[runner.RTL_MEMBER, raw]])))
        member = [item for item in files if item["path"] == runner.RTL_MEMBER][0]
        variants = {
            "missing": [item for item in files if item["path"] != runner.RTL_MEMBER],
            "extra": sorted(files + [{**member, "path": runner.FIXTURE_REL + "/rtl/extra.sv"}], key=lambda i: i["path"]),
            "renamed": [{**item, "path": runner.FIXTURE_REL + "/rtl/Top.sv"} if item is member else item
                        for item in files],
            "duplicate": files + [member],
        }
        for name, variant in variants.items():
            with self.subTest(rtl_member=name), self.assertRaises(runner.RunFailure):
                runner.rtl_source_digest(variant)
        crlf = [{**item, "sha256": runner.bytes_digest(b"module top; endmodule // SYNTHETIC\r\n")}
                if item is member else item for item in files]
        self.assertNotEqual(runner.rtl_source_digest(crlf), composite)

        # Runtime closure: exactly the regular files plus the one admitted link.
        runtime = synthetic_runtime(world.root)
        closure = runner.renode_closure(runtime)
        self.assertEqual(closure["links"], runner.RENODE_LINKS)
        self.assertEqual(runner.integration_manifest(closure)["files"][1]["path"], "src/renode_bus.cpp")
        hostile = {
            "unexpected-link": lambda: os.symlink("renode", runtime / "alias"),
            "hard-link": lambda: os.link(runtime / "renode", runtime / "renode-copy"),
            "interpreter-cache": lambda: (runtime / "__pycache__").mkdir(),
            "special-file": lambda: os.mkfifo(runtime / "fifo"),
            "sparse-integration-file": lambda: os.truncate(runtime / "plugins/IntegrationLibrary/src/sparse.cpp", 1 << 20)
            if (runtime / "plugins/IntegrationLibrary/src/sparse.cpp").write_bytes(b"") is not None else None,
        }
        for name, create in hostile.items():
            create()
            with self.subTest(runtime=name), self.assertRaises(runner.RunFailure):
                runner.renode_closure(runtime)
            for leftover in ("alias", "renode-copy", "__pycache__", "fifo", "plugins/IntegrationLibrary/src/sparse.cpp"):
                path = runtime / leftover
                if path.is_dir() and not path.is_symlink():
                    path.rmdir()
                elif os.path.lexists(path):
                    path.unlink()
        self.assertEqual(runner.renode_closure(runtime), closure)
        link = runtime / "plugins/SystemCModule/lib/socket-cpp"
        link.unlink()
        os.symlink("../../IntegrationLibrary/libs", link)
        with self.assertRaisesRegex(runner.RunFailure, "Unexpected runtime link"):
            runner.renode_closure(runtime)

        # Compatibility transformation: exact original hash and exactly one match.
        with self.assertRaisesRegex(runner.RunFailure, "Unrecognized"):
            runner.compatibility_bytes(b"// SYNTHETIC renode_bus.cpp\n")
        for text, count in ((b"no call here\n", 0), (runner.COMPAT_OLD + b"\n" + runner.COMPAT_OLD, 2)):
            with self.subTest(matches=count), mock.patch.object(runner, "COMPAT_ORIGINAL_SHA256",
                                                                runner.bytes_digest(text)):
                with self.assertRaisesRegex(runner.RunFailure, "exactly once"):
                    runner.compatibility_bytes(text)
        prefix = b"  int x;\r\n    " + runner.COMPAT_OLD + b"\r\n"
        with mock.patch.object(runner, "COMPAT_ORIGINAL_SHA256", runner.bytes_digest(prefix)):
            self.assertEqual(runner.compatibility_bytes(prefix), b"  int x;\r\n    " + runner.COMPAT_NEW + b"\r\n")

        # Fixed-template rendering admits only the declared typed tokens.
        template = b"load @%%MODEL_PATH%% run %%RUN_ID%%\n"
        good = {"MODEL_PATH": "/staging/libVtop.so", "RUN_ID": "nq-run-abc"}
        self.assertEqual(runner.render_template(template, good), b"load @/staging/libVtop.so run nq-run-abc\n")
        for name, values in {
            "missing-token": {"MODEL_PATH": "/a"},
            "unknown-token": {**good, "EXTRA": "x"},
            "relative-path": {**good, "MODEL_PATH": "staging/libVtop.so"},
            "traversal": {**good, "MODEL_PATH": "/staging/../etc/x"},
            "space": {**good, "MODEL_PATH": "/my dir/libVtop.so"},
            "quote": {**good, "RUN_ID": 'nq"; quit'},
            "newline": {**good, "RUN_ID": "nq\nquit"},
            "monitor-punctuation": {**good, "MODEL_PATH": "/staging/lib;quit"},
        }.items():
            with self.subTest(template=name), self.assertRaises(runner.RunFailure):
                runner.render_template(template, values)

    def test_missing_receipt_refused(self):
        world = self.world
        legacy = world.evidence / "result.json"
        legacy.write_text(json.dumps({"schema_version": 1, "status": "pass"}))
        with self.assertRaisesRegex(runner.RunFailure, "verification-receipt.json"):
            world.validate(path=legacy)
        world.path.unlink()
        with self.assertRaisesRegex(runner.RunFailure, "Cannot open"):
            world.validate()
        # A symlinked receipt or evidence alias is never followed.
        other = world.root / "elsewhere.json"
        other.write_bytes(runner.canonical(world.receipt))
        world.path.symlink_to(other)
        with self.assertRaisesRegex(runner.RunFailure, "Cannot open"):
            world.validate()
        alias = world.build / "evidence" / "20261127T000001Z-0000abcd"
        alias.symlink_to(world.evidence)
        with self.assertRaises(runner.RunFailure):
            world.validate(path=alias / "verification-receipt.json")
        # A relative selection resolves lexically; one escaping the selected
        # build root is refused.
        world.path.unlink()
        world.write(world.receipt)
        cwd = os.getcwd()
        try:
            os.chdir(world.root)
            world.validate(path=Path("build/evidence") / QUALIFICATION_ID / "verification-receipt.json")
            with self.assertRaises(runner.RunFailure):
                world.validate(path=Path("build/evidence/../other/evidence") / QUALIFICATION_ID /
                               "verification-receipt.json")
        finally:
            os.chdir(cwd)
        # No implicit latest receipt is searched for when the path is absent.
        with self.assertRaises(runner.RunFailure):
            world.validate(path=world.build / "evidence" / "20261127T000009Z-0000ffff" / "verification-receipt.json")

    def test_wrong_build_refused(self):
        world = self.world
        other_build = world.root / "other-build"
        (other_build / "evidence").mkdir(parents=True)
        with self.assertRaisesRegex(runner.RunFailure, "selected build root"):
            world.validate(build=other_build)
        moved = world.build / "evidence" / "20261127T000002Z-00001111"
        shutil.copytree(world.evidence, moved)
        with self.assertRaisesRegex(runner.RunFailure, "qualificationId differs"):
            world.validate(path=moved / "verification-receipt.json")
        # A receipt from another source/build whose inputs are rewritten to
        # match today's build still carries markers derived from the old
        # inputs; the native identity derivation refuses it.
        stale = world.make_receipt(inputs={**world.inputs, "firmwareDigest": runner.bytes_digest(b"old firmware")})
        stale["inputs"] = dict(world.inputs)
        world.write(stale)
        with self.assertRaisesRegex(runner.RunFailure, "RTL_RESULT_IDENTITY_MISMATCH"):
            world.validate()

    def test_incomplete_checks_refused(self):
        mutations = {
            "missing-check": lambda r: r["checks"].pop(3),
            "skipped-case": lambda r: r["checks"][4].update(skippedCount=1),
            "failed-case": lambda r: r["checks"][2].update(failedCount=1, passedCount=9),
            "short-roster": lambda r: r["checks"][1].update(caseIds=r["checks"][1]["caseIds"][:5], expectedCount=5,
                                                            passedCount=5),
            "renamed-case": lambda r: r["checks"][3]["caseIds"].__setitem__(0, "Some Other Robot Test"),
            "boolean-count": lambda r: r["checks"][0].update(failedCount=False),
            "reordered": lambda r: r["checks"].reverse(),
            "trace-group-for-none": lambda r: r["checks"].append({**r["checks"][5], "checkId": "trace",
                                                                  "caseIds": runner.REQUIRED_CASE_IDS["trace"]}),
            "unknown-command-reference": lambda r: r["checks"][0].update(commandIds=["build"]),
            "failed-command": lambda r: r["commands"][2].update(exitCode=1),
            "timed-out-command": lambda r: r["commands"][2].update(timedOut=True),
            "truncated-log": lambda r: r["commands"][0]["stdout"].update(truncatedBytes=1),
            "unsafe-command-id": lambda r: r["commands"][0].update(commandId="../configure"),
            "early-exit-stop": lambda r: r["directCases"][0]["stop"].update(aliveAfterCapture=False),
            "escalated-stop": lambda r: r["directCases"][1]["stop"].update(escalated=True),
            "slow-stop": lambda r: r["directCases"][1]["stop"].update(receiptToExitNs="1000000001"),
            "missing-witness": lambda r: r["directCases"].pop(),
            "status-fail": lambda r: r.update(status="fail"),
        }
        for name, change in mutations.items():
            with self.subTest(name):
                self.mutate(change)
                with self.assertRaises(runner.RunFailure):
                    self.world.validate()
        # A vcd receipt needs exactly the seven groups ending with the trace
        # roster; the same mutations apply, plus a missing or altered trace group.
        vcd_inputs = {**self.world.inputs, "traceCapability": "vcd"}
        vcd = self.world.make_receipt(inputs=vcd_inputs)
        self.assertEqual([check["checkId"] for check in vcd["checks"]], list(runner.CHECK_ORDER_VCD))
        self.world.write(vcd)
        self.world.validate(inputs=vcd_inputs)
        outer = runner.build_outer_receipt(self.world.measurement, vcd)
        self.assertTrue(any(item.startswith("Trace capability is vcd") for item in outer["limitations"]))
        self.assertFalse(any(item.startswith("Trace capability is none") for item in outer["limitations"]))
        for name, change in {
            "vcd-without-trace": lambda r: r["checks"].pop(),
            "vcd-short-trace-roster": lambda r: r["checks"][6].update(caseIds=r["checks"][6]["caseIds"][:7],
                                                                      expectedCount=7, passedCount=7),
            "vcd-skipped-trace": lambda r: r["checks"][6].update(skippedCount=1, passedCount=7),
            "vcd-unknown-capability": lambda r: r["inputs"].update(traceCapability="fst"),
        }.items():
            with self.subTest(name):
                changed = json.loads(runner.canonical(vcd))
                change(changed)
                self.world.write(changed)
                with self.assertRaises(runner.RunFailure):
                    self.world.validate(inputs=vcd_inputs)
        self.world.write(self.world.receipt)
        # The rtl group admits exactly one passing CTest test, rtl_contract,
        # whose fixed source executes the six roster scenarios in order.
        source = (runner.FIXTURE / "sim" / "rtl_test.cpp").read_bytes()
        def suite(cases, tests="1", failures="0", skipped="0"):
            junit = self.world.root / f"ctest-junit-{runner.secrets.token_hex(4)}.xml"
            junit.write_text(f'<testsuite tests="{tests}" failures="{failures}" skipped="{skipped}" disabled="0">'
                             f'{cases}</testsuite>')
            return junit

        passing = ('<testcase name="rtl_contract" status="run"><system-out>PASS: six RTL contract scenarios '
                   '(reset, APB, arithmetic, busy, IRQ, W1C)</system-out></testcase>')
        runner.check_ctest_junit(suite(passing), source)
        for name, path in {
            "two-tests": suite(passing + passing.replace("rtl_contract", "other"), tests="2"),
            "failed": suite(passing.replace('status="run"', 'status="fail"'), failures="1"),
            "skipped": suite(passing.replace("</testcase>", "<skipped/></testcase>"), skipped="1"),
            "renamed": suite(passing.replace("rtl_contract", "rtl_other")),
            "no-pass-line": suite('<testcase name="rtl_contract" status="run"><system-out></system-out></testcase>'),
        }.items():
            with self.subTest(ctest=name), self.assertRaises(runner.RunFailure):
                runner.check_ctest_junit(path, source)
        for name, changed in {
            "missing-scenario": source.replace(b"        completion_wins_over_w1c();\n", b""),
            "reordered": source.replace(b"        reset_and_reserved_registers();\n        completion_latency_and_overflow();",
                                        b"        completion_latency_and_overflow();\n        reset_and_reserved_registers();"),
        }.items():
            self.assertNotEqual(changed, source)
            with self.subTest(rtl_source=name), self.assertRaises(runner.RunFailure):
                runner.check_ctest_junit(suite(passing), changed)
        junit = self.world.root / "broken-junit.xml"
        junit.write_text("<testsuite")
        with self.assertRaisesRegex(runner.RunFailure, "Invalid CTest"):
            runner.check_ctest_junit(junit, source)

        # A missing or changed original command log is refused at package time.
        self.world.write(self.world.receipt)
        log = self.world.evidence / "commands" / "robot.stdout.log"
        log.write_bytes(log.read_bytes() + b"x")
        with self.assertRaisesRegex(runner.RunFailure, "robot stdout log"):
            self.world.validate()
        log.unlink()
        with self.assertRaises(runner.RunFailure):
            self.world.validate()

    def test_dirty_source_refused(self):
        git = shutil.which("git")
        repo = Path(self.directory.name) / "repo"
        (repo / runner.FIXTURE_REL).mkdir(parents=True)
        source = repo / runner.FIXTURE_REL / "top.sv"
        source.write_text("module top; endmodule\n")
        environment = {**os.environ, "GIT_AUTHOR_NAME": "synthetic", "GIT_AUTHOR_EMAIL": "synthetic@invalid",
                       "GIT_COMMITTER_NAME": "synthetic", "GIT_COMMITTER_EMAIL": "synthetic@invalid"}
        for command in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "synthetic"]):
            subprocess.run([git, "-C", str(repo), *command], check=True, env=environment)
        wrapper = runner.Git(git, repo)
        runner.require_clean_source(wrapper)
        revision = wrapper.revision()
        self.assertEqual(len(runner.committed_source_files(wrapper, revision)), 1)
        source.write_text("module changed; endmodule\n")
        with self.assertRaisesRegex(runner.RunFailure, "dirty"):
            runner.require_clean_source(wrapper)
        with self.assertRaisesRegex(runner.RunFailure, "differs from committed"):
            runner.committed_source_files(wrapper, revision)
        subprocess.run([git, "-C", str(repo), "checkout", "-q", "--", "."], check=True)
        (repo / runner.FIXTURE_REL / "untracked.sv").write_text("module extra; endmodule\n")
        with self.assertRaisesRegex(runner.RunFailure, "dirty"):
            runner.require_clean_source(wrapper)
        # Interpreter caches inside the fixture are ignored files that could be
        # executed instead of committed source; they are refused as well.
        cache = repo / runner.FIXTURE_REL / "__pycache__"
        (repo / ".gitignore").write_text("__pycache__/\n")
        git_run(repo, "add", ".gitignore")
        git_run(repo, "commit", "-q", "-m", "ignore caches")
        (repo / runner.FIXTURE_REL / "untracked.sv").unlink()
        runner.require_clean_source(wrapper)
        cache.mkdir()
        (cache / "run.cpython-313.pyc").write_bytes(b"cached")
        with self.assertRaisesRegex(runner.RunFailure, "Ignored files"):
            runner.require_clean_source(wrapper)
        shutil.rmtree(cache)
        self.check_provenance_origin(repo, wrapper)
        self.mutate(lambda r: r["inputs"].update(dirtyDiffDigest=runner.bytes_digest(b"diff")))
        with self.assertRaisesRegex(runner.RunFailure, "clean"):
            self.world.validate()

    def check_provenance_origin(self, repo, wrapper):
        """rtl-source-identity.md section 2 agreement against real Git history."""
        fixture = repo / runner.FIXTURE_REL
        (fixture / "rtl").mkdir()
        (fixture / "rtl" / "top.sv").write_text("module top; endmodule\n")
        git_run(repo, "add", ".")
        git_run(repo, "commit", "-q", "-m", "source origin")
        origin = wrapper.revision()

        def statement(successor, *, revision=None, drop=None):
            entries = [entry for entry in wrapper.tree(origin, runner.FIXTURE_REL) if entry[2] != runner.PROVENANCE_REL]
            blobs = wrapper.blobs([obj for _mode, obj, _path in entries])
            files = sorted(({"path": path, "sizeBytes": len(blobs[obj]), "sha256": runner.bytes_digest(blobs[obj]),
                             "sourceRevision": revision or successor or runner.REFERENCE_REVISION}
                            for _mode, obj, path in entries if path != drop), key=lambda item: item["path"])
            return json.dumps({"schemaVersion": "xverse.rtl-source-provenance/1.0",
                               "referenceRevision": runner.REFERENCE_REVISION, "successorRevision": successor,
                               "dirtyDiffDigest": None, "files": files, "limitations": ["SYNTHETIC"]}).encode()

        (repo / runner.PROVENANCE_REL).write_bytes(statement(origin))
        git_run(repo, "add", ".")
        git_run(repo, "commit", "-q", "-m", "provenance")
        containing = wrapper.revision()
        sources = runner.committed_source_files(wrapper, containing)
        runner.validate_provenance(statement(origin), sources, containing, wrapper)
        # A tree-identical origin that is not part of this history.
        orphan = git_run(repo, "commit-tree", git_run(repo, "rev-parse", origin + "^{tree}"), "-m", "orphan")
        earlier = git_run(repo, "rev-parse", origin + "~1")
        refusals = {
            "successor-is-containing": (statement(containing), "distinct earlier"),
            "successor-is-reference": (statement(runner.REFERENCE_REVISION), "distinct earlier"),
            "origin-not-ancestor": (statement(orphan), "not an ancestor"),
            "origin-tree-differs": (statement(earlier), "differs from origin commit"),
            "entry-revision-differs": (statement(origin, revision=earlier), "Invalid provenance entry"),
            "inventory-missing-file": (statement(origin, drop=runner.RTL_MEMBER), "inventory differs"),
            "unknown-key": (statement(origin).replace(b'"limitations"', b'"rtlSourceDigest":"x","limitations"'),
                            "must have exactly"),
            "dirty-provenance": (statement(origin).replace(b'"dirtyDiffDigest": null', b'"dirtyDiffDigest": "x"'),
                                 "dirtyDiffDigest"),
        }
        for name, (data, reason) in refusals.items():
            with self.subTest(provenance=name), self.assertRaisesRegex(runner.RunFailure, reason):
                runner.validate_provenance(data, sources, containing, wrapper)
        # The null form names the external reference: its exact tree and bytes
        # are compared, without requiring that it be an ancestor.
        with mock.patch.object(runner, "REFERENCE_REVISION", orphan):
            runner.validate_provenance(statement(None), sources, containing, wrapper)
        with mock.patch.object(runner, "REFERENCE_REVISION", earlier):
            with self.assertRaisesRegex(runner.RunFailure, "differs from origin commit"):
                runner.validate_provenance(statement(None), sources, containing, wrapper)

    def test_receipt_digest_mismatch_refused(self):
        world = self.world
        original = runner.object_digest(world.receipt)
        # Changed original capture bytes without re-wrapping: size/hash refusal.
        self.mutate(lambda r: r["directCases"][0]["capture"].update(
            contentBase64=runner.base64.b64encode(b'{"tampered":true}').decode()))
        with self.assertRaisesRegex(runner.RunFailure, "original bytes"):
            world.validate()
        # Re-wrapped changed observation: size/hash agree, the oracle refuses.
        identity = runner.derive_identities(world.inputs, QUALIFICATION_ID, "poll-and-irq", NONCES["poll-and-irq"])
        capture = runner.expected_capture(identity, "poll-and-irq")
        capture["snapshots"][1]["raw"]["irqCount"] = 2
        self.mutate(lambda r: r["directCases"][0].update(capture=world.blob(runner.canonical(capture))))
        with self.assertRaisesRegex(runner.RunFailure, "RTL_OBSERVATION_MISMATCH"):
            world.validate()
        # Duplicate nonces with every dependent identity recomputed.
        world.write(world.make_receipt(nonces={case: "3" * 32 for case in runner.CASE_IDS}))
        with self.assertRaisesRegex(runner.RunFailure, "reuse a capture nonce"):
            world.validate()
        # Package embeds the selected original unchanged: an outer receipt
        # whose embedded verification differs from those original bytes (here
        # a consistently re-validated but different receipt) is refused. The
        # independent trust-entry comparison itself belongs to STV-T002.
        world.write(world.receipt)
        accepted, data = world.validate()
        self.assertEqual(runner.object_digest(accepted), original)
        outer = runner.build_outer_receipt(world.measurement, accepted)
        runner.check_embedded_original(outer, data)
        changed = json.loads(runner.canonical(accepted))
        changed["finishedAt"] = "2026-11-27T00:02:00.000Z"
        runner.validate_receipt_structure(changed)
        with self.assertRaisesRegex(runner.RunFailure, "Embedded verification differs"):
            runner.check_embedded_original(runner.build_outer_receipt(world.measurement, changed), data)

    def test_noncanonical_receipt_refused(self):
        world = self.world
        data = runner.canonical(world.receipt)
        variants = {
            "trailing-newline": data + b"\n",
            "pretty": json.dumps(world.receipt, indent=1, sort_keys=True).encode(),
            "unsorted": json.dumps(world.receipt, separators=(",", ":")).encode(),
            "byte-order-mark": b"\xef\xbb\xbf" + data,
            "duplicate-key": data.replace(b'{"checks"', b'{"status":"pass","checks"', 1),
            "float-count": data.replace(b'"expectedCount":2', b'"expectedCount":2.0', 1),
            "unknown-version": data.replace(b"xverse.rtl-verification-receipt/1.0",
                                            b"xverse.rtl-verification-receipt/2.0"),
            "oversize": data[:-1] + b" " * runner.RECEIPT_LIMIT + b"}",
        }
        self.assertNotEqual(variants["unsorted"], data)
        for name, variant in variants.items():
            with self.subTest(name):
                world.write(data=variant)
                with self.assertRaises(runner.RunFailure):
                    world.validate()

    def test_partial_publication_refused(self):
        world = self.world
        members = world.members()
        output = world.root / "bundle"
        with self.assertRaisesRegex(runner.RunFailure, "Injected"):
            runner.publish_bundle(output, members, fail_after=3)
        self.assertFalse(os.path.lexists(output))
        self.assertEqual([name for name in os.listdir(world.root) if "staging" in name], [])
        with self.assertRaisesRegex(runner.RunFailure, "eight members"):
            runner.publish_bundle(output, {**members, "extra.txt": b"ninth"})
        existing = world.root / "existing"
        existing.mkdir()
        with self.assertRaisesRegex(runner.RunFailure, "already exists"):
            runner.publish_bundle(existing, members)
        self.assertEqual(os.listdir(existing), [])
        runner.publish_bundle(output, members)
        manifest = runner.verify_bundle(output)
        self.assertEqual(sorted(item["path"] for item in manifest["files"]), sorted(runner.BUNDLE_ROLES))
        self.assertNotIn("bundle-manifest.json", [item["path"] for item in manifest["files"]])
        with self.assertRaisesRegex(runner.RunFailure, "already exists"):
            runner.publish_bundle(output, members)
        # A mutated published artifact is refused by the inert re-reader.
        model = output / "libVtop.so"
        model.write_bytes(model.read_bytes() + b"\0")
        with self.assertRaises(runner.RunFailure):
            runner.verify_bundle(output)


if __name__ == "__main__":
    raise SystemExit(runner.unittest_main(sys.modules[__name__], sys.argv[1:]))
