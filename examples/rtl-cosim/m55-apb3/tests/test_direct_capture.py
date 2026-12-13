"""Direct no-listener Renode capture qualification (feature 024, RV-T004).

The two-phase cases, the unexpected-exit case and the watchdog case launch the
actual pinned Renode apphost with the fixed command shape, the built firmware
ELF and the Verilator model built from rtl/top.sv. Nothing here substitutes a
constant, a Robot result or a Python model for a native observation. The
malformed/stale/oversize cases are explicit software-boundary tests of the
shared capture validator and never stand in for native success evidence.

Under ``run.py qualify`` the qualifier passes --qualification-context; the two
normal cases then use its qualificationId and fresh nonces and retain their
original ready/capture bytes and stop facts in its evidence directory. Run
standalone, the native cases need RENODE_ROOT, RVI_ROOT and a completed build
in XVERSE_RTL_BUILD_DIR (default build/rtl-verification) and otherwise skip; a
skip never satisfies qualification.
"""

import importlib.util
import json
import os
from pathlib import Path
import secrets
import signal
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location("reference_runner", Path(__file__).parents[1] / "run.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

_CONTEXT = None


class _Context:
    def __init__(self, *, qualifying, qualification_id, inputs, nonces, build_dir, renode_root, output_dir,
                 templates):
        self.qualifying = qualifying
        self.qualification_id = qualification_id
        self.inputs = inputs
        self.nonces = nonces
        self.build_dir = build_dir
        self.renode_root = renode_root
        self.output_dir = output_dir
        self.templates = templates
        self.used = set(nonces.values())

    def fresh_nonce(self):
        nonce = secrets.token_hex(16)
        while nonce in self.used:
            nonce = secrets.token_hex(16)
        self.used.add(nonce)
        return nonce


def _templates():
    return {name: runner.read_beneath(runner.FIXTURE, relative, runner.TEXT_MEMBER_LIMIT)
            for name, relative in runner.TEMPLATE_SOURCES.items()}


def native_context():
    """The qualifier's context, or a non-qualifying measured local context."""
    global _CONTEXT
    if _CONTEXT is not None:
        return _CONTEXT
    selected = os.environ.get(runner.CONTEXT_ENV)
    if selected:
        path = Path(selected)
        value = runner.closed(runner.strict_loads(path.read_bytes(), 1024 * 1024, "qualification context"),
                              ("schemaVersion", "qualificationId", "inputs", "nonces", "buildDir", "renodeRoot",
                               "outputDir"), "qualification context")
        assert value["schemaVersion"] == "xverse.rtl-direct-qualification-context/1.0"
        _CONTEXT = _Context(qualifying=True, qualification_id=value["qualificationId"], inputs=value["inputs"],
                            nonces=value["nonces"], build_dir=Path(value["buildDir"]),
                            renode_root=Path(value["renodeRoot"]), output_dir=Path(value["outputDir"]),
                            templates=_templates())
        return _CONTEXT
    renode_root = os.environ.get("RENODE_ROOT")
    rvi_root = os.environ.get("RVI_ROOT")
    build_dir = Path(os.environ.get("XVERSE_RTL_BUILD_DIR", runner.REPO / "build" / "rtl-verification")).resolve()
    if not renode_root or not rvi_root or not all((build_dir / name).is_file()
                                                  for name, _limit in runner.ARTIFACTS.values()):
        return None
    tools = runner.ToolSelection(Path(renode_root), strict=False)
    measured = runner.Measurement(repo=runner.REPO, build_dir=build_dir, renode_root=Path(renode_root),
                                  rvi_root=Path(rvi_root), tools=tools, strict=False)
    output = Path(tempfile.mkdtemp(prefix="direct-capture-"))
    _CONTEXT = _Context(qualifying=False, qualification_id=runner.new_qualification_id(), inputs=measured.inputs,
                        nonces={case: secrets.token_hex(16) for case in runner.CASE_IDS}, build_dir=build_dir,
                        renode_root=Path(renode_root), output_dir=output, templates=_templates())
    return _CONTEXT


def synthetic_identity(case_id, nonce=None, qualification_id="20261127T000000Z-0badc0de"):
    inputs = {key: "sha256:" + runner.hashlib.sha256(key.encode()).hexdigest() for key in runner.INPUT_KEYS}
    inputs.update({"sourceRevision": "a" * 40, "dirtyDiffDigest": None, "helperRevision": runner.HELPER_REVISION,
                   "traceCapability": "none"})
    return runner.derive_identities(inputs, qualification_id, case_id, nonce or "1" * 32)


class _NativeCases:
    """Shared native launch helpers (not itself a TestCase)."""

    def native(self):
        context = native_context()
        if context is None:
            self.skipTest("native Renode/build context unavailable; qualification never accepts this skip")
        return context

    def run_case(self, context, case_id, nonce, work_name, **options):
        identity = runner.derive_identities(context.inputs, context.qualification_id, case_id, nonce)
        result = runner.run_direct_case(renode_root=context.renode_root, build_dir=context.build_dir,
                                        case_id=case_id, identity=identity,
                                        work_dir=context.output_dir / work_name, templates=context.templates,
                                        **options)
        return identity, result

    def assert_no_descendants_or_listeners(self, result, minimum_samples=3):
        # Sampled at every 10 ms poll from launch until capture: the direct
        # apphost must own no child process and no socket at all. Inspection
        # fails closed, and the harness is the subreaper, so a descendant
        # that outlived the apphost would appear as an orphan.
        self.assertGreaterEqual(len(result.inspections), minimum_samples)
        self.assertEqual(result.inspection_errors, [])
        self.assertEqual(result.orphans, [])
        for inspection in result.inspections:
            self.assertEqual(inspection["childPids"], [], inspection)
            self.assertEqual(inspection["listeners"], [], inspection)
            self.assertEqual(inspection["socketCount"], 0, inspection)

    def assert_released(self, result, *, within_ns=runner.CLEANUP_SECONDS * 10 ** 9):
        self.assertEqual(result.cleanup, "released", result.summary())
        self.assertTrue(result.stop["released"])
        self.assertLessEqual(result.intent_to_release_ns, within_ns)
        self.assertEqual(result.orphans, [])


class DirectCaptureTests(_NativeCases, unittest.TestCase):
    """The fixed seven-case direct-capture roster of the verification receipt."""

    def assert_normal_case(self, case_id):
        context = self.native()
        identity, result = self.run_case(context, case_id, context.nonces[case_id], case_id)
        self.assertIsNone(result.failure, result.summary())
        self.assertEqual(result.stop_reason, "completed")
        self.assertTrue(result.ready_before_capture)
        self.assertTrue(result.markers_fresh)
        self.assertEqual(runner.validate_ready(result.ready_bytes, identity), runner.expected_ready(identity))
        self.assertEqual(result.capture, runner.expected_capture(identity, case_id))
        self.assertEqual(result.capture_bytes, runner.canonical(result.capture))
        self.assert_no_descendants_or_listeners(result)
        facts = runner.validate_stop_facts(result.stop)
        self.assertTrue(facts["aliveAfterCapture"])
        self.assertFalse(facts["escalated"])
        self.assertLessEqual(int(facts["receiptToExitNs"]), runner.COOPERATIVE_STOP_NS)
        work = context.output_dir / case_id
        self.assertEqual((work / "stop.json").read_bytes(), runner.stop_marker(identity))
        # Closed child environment (amendment A-001): the launched environ
        # matched the exact table and the private <child-env> is gone.
        record = result.summary()["childEnvironment"]
        self.assertEqual(record["witness"], "matched")
        self.assertEqual(record["names"], ["DOTNET_EnableDiagnostics", "HOME", "TMPDIR", "XVERSE_TRACE_MODE"])
        self.assertFalse(os.path.lexists(context.build_dir.resolve() / "child-env" / identity["runId"]))
        self.assertFalse((work / "capture.json.tmp").exists() or (work / "ready.json.tmp").exists())
        if context.qualifying:
            runner.write_new_file(work / "stop-facts.json", runner.canonical(facts))
        return result

    def test_positive_two_phase_and_stop(self):
        result = self.assert_normal_case("poll-and-irq")
        for snapshot in result.capture["snapshots"]:
            self.assertEqual(snapshot["raw"]["verdictWord"], 0x600D600D)
            self.assertEqual(snapshot["raw"]["irqCount"], 1)
            self.assertEqual(snapshot["raw"]["ipResult"], 0x23456789)

    def test_negative_two_phase_and_stop(self):
        result = self.assert_normal_case("irq-disconnected")
        for snapshot in result.capture["snapshots"]:
            raw = snapshot["raw"]
            # Firmware FAIL (code 8, missing IRQ) is preserved; the RTL still
            # completed and holds its pending interrupt in both phases.
            self.assertEqual(raw["verdictWord"] & 0xFFF00000, 0xBAD00000)
            self.assertEqual(raw["verdictWord"], 0xBAD00008)
            self.assertEqual((raw["irqCount"], raw["stage"], raw["mailboxResult"]), (0, 6, 1))
            self.assertEqual((raw["ipStatus"], raw["ipResult"], raw["pending"]), (2, 0x23456789, 1))

    def test_capture_rejects_malformed(self):
        identity = synthetic_identity("poll-and-irq")
        valid = runner.expected_capture(identity, "poll-and-irq")
        runner.validate_capture(runner.canonical(valid), identity, "poll-and-irq")
        text = runner.canonical(valid).decode()

        def mutated(change):
            value = json.loads(text)
            change(value)
            return json.dumps(value).encode()

        invalid = {
            "truncated": text[:-1].encode(),
            "not-json": b"capture",
            "byte-order-mark": b"\xef\xbb\xbf" + text.encode(),
            "duplicate-key": text.replace('{"captureNonce"', '{"caseId":"poll-and-irq","captureNonce"', 1).encode(),
            "float-word": text.replace('"pending":0', '"pending":0.0', 1).encode(),
            "nonfinite-word": text.replace('"pending":0', '"pending":NaN', 1).encode(),
            "boolean-word": mutated(lambda v: v["snapshots"][0]["raw"].update(pending=False)),
            "negative-word": mutated(lambda v: v["snapshots"][0]["raw"].update(pending=-1)),
            "wide-word": mutated(lambda v: v["snapshots"][0]["raw"].update(pending=2 ** 32)),
            "extra-field": mutated(lambda v: v.update(verdict="pass")),
            "extra-raw-field": mutated(lambda v: v["snapshots"][1]["raw"].update(extra=1)),
            "missing-word": mutated(lambda v: v["snapshots"][1]["raw"].pop("stage")),
            "one-snapshot": mutated(lambda v: v["snapshots"].pop()),
            "three-snapshots": mutated(lambda v: v["snapshots"].append(v["snapshots"][1])),
            "phase-order": mutated(lambda v: v["snapshots"].reverse()),
            "wrong-time": mutated(lambda v: v["snapshots"][1].update(requestedVirtualTimeNs=100000000)),
            "unknown-version": mutated(lambda v: v.update(schemaVersion="xverse.hardware-capture/2.0")),
            "other-contract": mutated(lambda v: v.update(contractRef="urn:other")),
        }
        for name, data in invalid.items():
            with self.subTest(name), self.assertRaises(runner.RunFailure):
                runner.validate_capture(data, identity, "poll-and-irq")
        # A well-formed capture with a different observation fails the fixed
        # oracle with its own reason, distinct from a structural rejection.
        wrong = mutated(lambda v: v["snapshots"][1]["raw"].update(irqCount=2))
        with self.assertRaisesRegex(runner.RunFailure, "RTL_OBSERVATION_MISMATCH"):
            runner.validate_capture(wrong, identity, "poll-and-irq")
        with self.assertRaisesRegex(runner.RunFailure, "RTL_RESULT_INVALID"):
            runner.validate_capture(invalid["extra-field"], identity, "poll-and-irq")

    def test_capture_rejects_stale_identity(self):
        current = synthetic_identity("poll-and-irq", "2" * 32)
        stale_nonce = synthetic_identity("poll-and-irq", "3" * 32)
        stale_invocation = synthetic_identity("poll-and-irq", "2" * 32, "20261127T000001Z-0badc0de")
        other_case = synthetic_identity("irq-disconnected", "2" * 32)
        self.assertNotEqual(current["planDigest"], stale_invocation["planDigest"])
        for stale in (stale_nonce, stale_invocation):
            with self.subTest(stale["runId"]):
                with self.assertRaisesRegex(runner.RunFailure, "RTL_RESULT_IDENTITY_MISMATCH"):
                    runner.validate_capture(runner.canonical(runner.expected_capture(stale, "poll-and-irq")),
                                            current, "poll-and-irq")
                with self.assertRaisesRegex(runner.RunFailure, "RTL_RESULT_IDENTITY_MISMATCH"):
                    runner.validate_ready(runner.canonical(runner.expected_ready(stale)), current)
        relabeled = runner.expected_capture(other_case, "irq-disconnected")
        with self.assertRaises(runner.RunFailure):
            runner.validate_capture(runner.canonical(relabeled), current, "poll-and-irq")
        # Agreement between two stale files is not enough: each must equal the
        # in-memory expectation derived before launch.
        spliced = runner.expected_capture(current, "poll-and-irq")
        spliced["snapshotId"] = stale_nonce["snapshotId"]
        with self.assertRaisesRegex(runner.RunFailure, "RTL_RESULT_IDENTITY_MISMATCH"):
            runner.validate_capture(runner.canonical(spliced), current, "poll-and-irq")

    def test_capture_rejects_oversize(self):
        identity = synthetic_identity("irq-disconnected")
        data = runner.canonical(runner.expected_capture(identity, "irq-disconnected"))
        exact = data[:-1] + b" " * (runner.CAPTURE_LIMIT - len(data)) + b"}"
        self.assertEqual(len(exact), runner.CAPTURE_LIMIT)
        runner.validate_capture(exact, identity, "irq-disconnected")
        with self.assertRaisesRegex(runner.RunFailure, "RTL_RESULT_INVALID"):
            runner.validate_capture(exact[:-1] + b" }", identity, "irq-disconnected")
        with self.assertRaises(runner.RunFailure):
            runner.validate_capture(b"", identity, "irq-disconnected")
        ready = runner.canonical(runner.expected_ready(identity))
        with self.assertRaisesRegex(runner.RunFailure, "RTL_READY_INVALID"):
            runner.validate_ready(ready[:-1] + b" " * (runner.READY_LIMIT + 1 - len(ready)) + b"}", identity)

    def test_unexpected_child_exit(self):
        context = self.native()

        def inject_exit(process):
            os.kill(process.pid, signal.SIGKILL)
            process.wait(timeout=10)

        identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "unexpected-exit",
                                         after_capture=inject_exit)
        # The original capture remains a valid historical fact, yet success is
        # refused because the child exited before any owner stop intent.
        self.assertEqual(result.capture, runner.expected_capture(identity, "poll-and-irq"))
        self.assertEqual(result.failure, "RTL_PROCESS_EXITED_UNEXPECTEDLY")
        self.assertIsNone(result.stop)
        self.assertFalse((context.output_dir / "unexpected-exit" / "stop.json").exists())

    def test_owner_wait_watchdog(self):
        context = self.native()
        identity, result = self.run_case(context, "irq-disconnected", context.fresh_nonce(), "owner-watchdog",
                                         publish_stop=False, watchdog_wait_seconds=45)
        self.assertEqual(result.capture, runner.expected_capture(identity, "irq-disconnected"))
        self.assertTrue(result.exited_without_stop, result.summary())
        self.assertEqual(result.failure, "RTL_PROCESS_EXITED_UNEXPECTEDLY")
        self.assertIsNone(result.stop)
        # The fixed watchdog starts at script entry, after apphost start-up, so
        # the bounded self-exit happens no earlier than 30 s after launch.
        self.assertGreaterEqual(result.launch_to_exit_ns, 30 * 10 ** 9)
        self.assertLess(result.launch_to_exit_ns, 60 * 10 ** 9)
        self.assert_no_descendants_or_listeners(result)


def _wait_for_file(path, timeout=20.0):
    deadline = time.monotonic() + timeout
    while not path.exists():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.001)
    return True


class DirectRecipeRegressionTests(_NativeCases, unittest.TestCase):
    """Native capture/wait/stop recipe exercises beyond the closed roster.

    Each test launches the real fixed apphost. A user control is modelled by
    selecting the owner's first-wins terminal intent from another thread,
    exactly where the fixed protocol places the owner boundary.
    """

    def control(self, owner, reason, *, after=None, delay=0.0):
        """Select ``reason`` on a thread ``delay`` seconds after ``after`` exists (or after launch)."""
        outcome = {}

        def act():
            if after is not None:
                _wait_for_file(after)
            if delay:
                time.sleep(delay)
            outcome["won"] = owner.select(reason)
            outcome["at"] = time.monotonic_ns()

        thread = threading.Thread(target=act, daemon=True)
        thread.start()
        return thread, outcome

    def test_stop_before_ready(self):
        context = self.native()
        owner = runner.DirectOwner()
        thread, outcome = self.control(owner, "user-stop", delay=0.2)
        identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "stop-before-ready",
                                         owner=owner)
        thread.join(5)
        self.assertTrue(outcome["won"])
        self.assertEqual(owner.refused, [])
        self.assertEqual((result.stop_reason, result.failure), ("user-stop", "RTL_CANCELLED"))
        self.assertIsNone(result.ready_bytes)
        self.assertIsNone(result.capture)
        self.assertTrue(result.stop["stopMarkerPublished"])
        self.assert_released(result)
        self.assert_no_descendants_or_listeners(result, minimum_samples=1)
        # A marker arriving after cancellation cannot turn it into success.
        self.assertFalse(owner.select("completed"))
        self.assertEqual(owner.reason, "user-stop")

    def test_stop_during_run_for(self):
        context = self.native()
        owner = runner.DirectOwner()
        work = context.output_dir / "stop-during-run-for"
        thread, outcome = self.control(owner, "user-stop", after=work / "ready.json")
        identity, result = self.run_case(context, "irq-disconnected", context.fresh_nonce(), "stop-during-run-for",
                                         owner=owner)
        thread.join(5)
        self.assertTrue(outcome["won"])
        self.assertEqual((result.stop_reason, result.failure), ("user-stop", "RTL_CANCELLED"))
        self.assertIsNone(result.capture)  # an observation after the control is never accepted
        # The script cannot preempt RunFor; it reaches the owned wait, finds the
        # marker and quits cooperatively within the one-second interval.
        self.assertFalse(result.stop["escalated"], result.summary())
        self.assertLessEqual(int(result.stop["receiptToExitNs"]), runner.COOPERATIVE_STOP_NS)
        self.assertEqual(result.exit_code, 0)
        self.assert_released(result)
        self.assert_no_descendants_or_listeners(result)

    def test_delayed_readiness(self):
        context = self.native()
        owner = runner.DirectOwner()
        identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "delayed-readiness",
                                         owner=owner, startup_seconds=0.5)
        # Readiness later than the startup budget fails startup; it is not
        # accepted late, and later controls cannot replace the reason.
        self.assertEqual((result.stop_reason, result.failure), ("startup-timeout", "RTL_STARTUP_TIMEOUT"))
        self.assertIsNone(result.ready_bytes)
        self.assert_released(result)
        self.assertFalse(owner.select("user-cancel"))
        self.assertEqual(owner.reason, "startup-timeout")
        self.assert_no_descendants_or_listeners(result, minimum_samples=1)

    def test_wall_timeout(self):
        context = self.native()
        identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "wall-timeout",
                                         wall_seconds=0.02)
        self.assertEqual((result.stop_reason, result.failure), ("wall-timeout", "RTL_WALL_TIMEOUT"))
        self.assertIsNotNone(result.ready_bytes)
        self.assertIsNone(result.capture)
        self.assert_released(result)
        self.assert_no_descendants_or_listeners(result, minimum_samples=1)

    def test_capture_control_races(self):
        context = self.native()
        seen = set()
        # The control lands immediately, inside, or just after the harness's
        # 10 ms observation of the capture, so both orderings are exercised.
        for attempt, delay in enumerate((0.0, 0.008, 0.03)):
            owner = runner.DirectOwner()
            name = f"race-{attempt}"
            thread, outcome = self.control(owner, "user-cancel", after=context.output_dir / name / "capture.json",
                                           delay=delay)
            identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), name, owner=owner)
            thread.join(5)
            with self.subTest(attempt=attempt, reason=result.stop_reason):
                # Exactly one terminal reason wins; the loser is refused and
                # recorded, and one exact stop marker releases the child.
                self.assertIn(result.stop_reason, {"completed", "user-cancel"})
                self.assertEqual(owner.reason, result.stop_reason)
                if result.stop_reason == "completed":
                    self.assertEqual(owner.refused, ["user-cancel"])
                else:
                    # The harness may not yet have attempted completion.
                    self.assertIn(owner.refused, ([], ["completed"]))
                self.assertEqual(outcome["won"], result.stop_reason == "user-cancel")
                self.assertEqual((context.output_dir / name / "stop.json").read_bytes(), runner.stop_marker(identity))
                self.assertFalse(result.stop["escalated"])
                self.assert_released(result)
                self.assert_no_descendants_or_listeners(result)
                if result.stop_reason == "completed":
                    self.assertIsNone(result.failure, result.summary())
                    runner.validate_stop_facts(result.stop)
                else:
                    self.assertEqual(result.failure, "RTL_CANCELLED")
                seen.add(result.stop_reason)
        self.race_outcomes = sorted(seen)
        # A control delivered after completion was selected is refused
        # (the RUN_TERMINAL_BEFORE_COMMAND situation), never re-run.
        owner = runner.DirectOwner()
        identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "late-control", owner=owner)
        self.assertIsNone(result.failure, result.summary())
        self.assertFalse(owner.select("user-stop"))
        self.assertEqual(owner.reason, "completed")

    def test_stale_markers_on_disk(self):
        context = self.native()
        previous = runner.derive_identities(context.inputs, context.qualification_id, "poll-and-irq",
                                            context.fresh_nonce())
        # A stale ready marker of a previous run is refused, never adopted.
        identity, result = self.run_case(
            context, "poll-and-irq", context.fresh_nonce(), "stale-ready",
            preseed={"ready.json": runner.canonical(runner.expected_ready(previous))})
        self.assertEqual(result.failure, "RTL_RESULT_IDENTITY_MISMATCH")
        self.assertIsNone(result.capture)
        self.assert_released(result)
        # A stale stop marker does not end the run: the script keeps waiting
        # for its own exact marker, which only this owner then publishes.
        alive_after_stale = {}

        def still_waiting(process):
            time.sleep(0.5)
            alive_after_stale["alive"] = process.poll() is None

        identity, result = self.run_case(context, "irq-disconnected", context.fresh_nonce(), "stale-stop",
                                         preseed={"stop.json": runner.stop_marker(previous)},
                                         after_capture=still_waiting)
        self.assertTrue(alive_after_stale["alive"])
        self.assertIsNone(result.failure, result.summary())
        self.assertEqual(result.capture, runner.expected_capture(identity, "irq-disconnected"))
        self.assertEqual((context.output_dir / "stale-stop" / "stop.json").read_bytes(), runner.stop_marker(identity))
        runner.validate_stop_facts(result.stop)
        self.assert_no_descendants_or_listeners(result)

    def test_inspection_fails_closed(self):
        # Software boundary: an unreadable /proc fact must not read as "no
        # children / no listeners". Uses this live process as the subject.
        pid = os.getpid()
        self.assertEqual(runner.inspect_direct_process(pid)["childPids"], runner.own_children())
        original = Path.read_text

        def unreadable(path, *arguments, **options):
            if path.name == "children" or path.parent.name == "net":
                raise PermissionError(13, "Permission denied", str(path))
            return original(path, *arguments, **options)

        with mock.patch.object(Path, "read_text", unreadable):
            with self.assertRaises(runner.InspectionUnavailable):
                runner.inspect_direct_process(pid)
        with self.assertRaises(ProcessLookupError):
            runner.inspect_direct_process(2 ** 22 + 1)
        result = runner.DirectCaseResult()
        result.inspection_errors.append("unreadable")
        self.assertFalse(result.clean)

    # -- closed child environment (amendment A-001) ---------------------------

    def child_env_paths(self, context, identity):
        parent = runner.ensure_child_env_parent(context.build_dir)
        return parent, parent / identity["runId"]

    def assert_refused_before_launch(self, context, identity, result, failure):
        parent, child_env = self.child_env_paths(context, identity)
        self.assertEqual(result.failure, failure, result.summary())
        self.assertEqual(result.child_environment["witness"], "unread")
        self.assertEqual(runner.own_children(), [])
        self.assertEqual(result.inspections, [])
        self.assertFalse(os.path.lexists(child_env))
        self.assertTrue(parent.is_dir())

    def refuse_with(self, name, change):
        context = self.native()
        nonce = context.fresh_nonce()
        identity = runner.derive_identities(context.inputs, context.qualification_id, "poll-and-irq", nonce)
        self.child_env_paths(context, identity)

        def override(environment):
            change(environment)
            return environment

        _identity, result = self.run_case(context, "poll-and-irq", nonce, name, environment_override=override)
        self.assert_refused_before_launch(context, identity, result, "RTL_INSTALLATION_CHANGED")
        self.assertFalse((context.output_dir / name / "harness-observations.json").exists())

    def test_child_environment_refuses_extra_entry(self):
        self.refuse_with("env-extra", lambda environment: environment.update(PATH="/usr/bin"))

    def test_child_environment_refuses_missing_entry(self):
        self.refuse_with("env-missing", lambda environment: environment.pop("TMPDIR"))

    def test_child_environment_refuses_wrong_value(self):
        self.refuse_with("env-wrong-value", lambda environment: environment.update(DOTNET_EnableDiagnostics="1"))

    def test_child_environment_refuses_wrong_mode(self):
        self.refuse_with("env-wrong-mode", lambda environment: environment.update(XVERSE_TRACE_MODE="vcd"))

    def test_child_environment_refuses_wrong_home(self):
        other = Path(tempfile.mkdtemp(prefix="other-home-"))
        os.chmod(other, 0o700)
        try:
            self.refuse_with("env-wrong-home", lambda environment: environment.update(HOME=str(other)))
        finally:
            other.rmdir()

    def test_child_environment_refuses_preexisting_child_env(self):
        context = self.native()
        nonce = context.fresh_nonce()
        identity = runner.derive_identities(context.inputs, context.qualification_id, "poll-and-irq", nonce)
        parent, child_env = self.child_env_paths(context, identity)
        os.mkdir(child_env, 0o700)
        try:
            _identity, result = self.run_case(context, "poll-and-irq", nonce, "env-preexisting")
            self.assertEqual(result.failure, "RTL_ARTIFACT_UNAVAILABLE", result.summary())
            self.assertEqual(result.child_environment["witness"], "unread")
            self.assertEqual(runner.own_children(), [])
            self.assertEqual(result.inspections, [])
            self.assertTrue(child_env.is_dir())  # never removed: this call did not create it
        finally:
            child_env.rmdir()

    def assert_witness_failure(self, context, identity, result, failure, witness):
        self.assertEqual(result.failure, failure, result.summary())
        self.assertEqual(result.child_environment["witness"], witness)
        self.assertEqual(result.stop_reason, "result-invalid")
        self.assertEqual(result.cleanup, "released")
        self.assertFalse(os.path.lexists(self.child_env_paths(context, identity)[1]))

    def test_child_environment_witness_mismatch(self):
        context = self.native()
        identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "env-witness-mismatch",
                                         environ_reader=lambda pid: runner.read_proc_environ(pid) + b"EXTRA=1\0")
        self.assert_witness_failure(context, identity, result, "RTL_INSTALLATION_CHANGED", "mismatched")

    def test_child_environment_witness_unreadable(self):
        context = self.native()

        def unreadable(pid):
            raise PermissionError(13, "Permission denied", f"/proc/{pid}/environ")

        identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "env-witness-unreadable",
                                         environ_reader=unreadable)
        self.assert_witness_failure(context, identity, result, "RTL_INSPECTION_UNAVAILABLE", "unread")

    def test_child_environment_shared_tmp_escape_detected(self):
        context = self.native()
        created = []

        def plant_escape(pid):
            path = Path(f"/tmp/renode-{pid}")
            path.mkdir()
            created.append(path)
            return runner.read_proc_environ(pid)

        try:
            identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "env-shared-tmp",
                                             environ_reader=plant_escape)
            self.assertEqual(result.failure, "RTL_INSTALLATION_CHANGED", result.summary())
            self.assertEqual(result.child_environment["witness"], "matched")
            self.assertIs(result.child_environment["sharedTmpEscape"], True)
            self.assertEqual(result.cleanup, "released")
            self.assertFalse(os.path.lexists(self.child_env_paths(context, identity)[1]))
        finally:
            for path in created:
                path.rmdir()

    def test_final_marker_freshness(self):
        context = self.native()
        identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), "freshness")
        self.assertIsNone(result.failure, result.summary())
        self.assertTrue(result.markers_fresh and result.ready_before_capture)
        work = context.output_dir / "freshness"
        self.assertEqual(result.ready_bytes, (work / "ready.json").read_bytes())
        self.assertEqual(result.capture_bytes, (work / "capture.json").read_bytes())
        self.assertEqual((work / "stop.json").read_bytes(), runner.stop_marker(identity))
        # The retained originals cannot satisfy a successor run's expectation.
        successor = runner.derive_identities(context.inputs, context.qualification_id, "poll-and-irq",
                                             context.fresh_nonce())
        with self.assertRaisesRegex(runner.RunFailure, "RTL_RESULT_IDENTITY_MISMATCH"):
            runner.validate_ready(result.ready_bytes, successor)
        with self.assertRaisesRegex(runner.RunFailure, "RTL_RESULT_IDENTITY_MISMATCH"):
            runner.validate_capture(result.capture_bytes, successor, "poll-and-irq")
        self.assertEqual(sorted(path.name for path in work.iterdir() if path.name.endswith(".tmp")), [])


if __name__ == "__main__":
    raise SystemExit(runner.unittest_main(sys.modules[__name__], sys.argv[1:]))
