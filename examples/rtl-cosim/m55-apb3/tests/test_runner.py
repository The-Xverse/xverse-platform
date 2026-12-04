"""Failure-semantic tests; these do not stand in for the live Renode suite."""

import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

spec = importlib.util.spec_from_file_location("reference_runner", Path(__file__).parents[1] / "run.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def result(self, statuses):
        path = self.root / "robot_output.xml"
        tests = "".join(f'<test name="{name}"><status status="{status}"/></test>'
                        for name, status in statuses)
        path.write_text(f"<robot><suite>{tests}</suite></robot>")
        return path

    def test_two_exact_tests_must_pass(self):
        path = self.result([(name, "PASS") for name in runner.EXPECTED_TESTS])
        self.assertEqual(set(runner.check_robot_result(path)), runner.EXPECTED_TESTS)

    def test_skipped_failed_missing_and_duplicate_tests_are_rejected(self):
        names = sorted(runner.EXPECTED_TESTS)
        for statuses in (
            [], [(names[0], "PASS")],
            [(names[0], "PASS"), (names[1], "SKIP")],
            [(names[0], "PASS"), (names[1], "FAIL")],
            [(names[0], "PASS"), (names[0], "PASS")],
        ):
            with self.subTest(statuses=statuses), self.assertRaises(runner.RunFailure):
                runner.check_robot_result(self.result(statuses))

    def test_invalid_xml_is_a_failure(self):
        path = self.root / "robot_output.xml"
        path.write_text("<broken")
        with self.assertRaises(runner.RunFailure):
            runner.check_robot_result(path)

    def test_negative_platform_removes_exactly_the_expected_irq(self):
        original = (runner.FIXTURE / "platform.repl").read_text()
        changed = runner.disconnect_irq(original)
        self.assertNotIn("0 -> nvic@0", changed)
        for invalid in (changed, original + "    0 -> nvic@0\n"):
            with self.assertRaises(runner.RunFailure):
                runner.disconnect_irq(invalid)

    def test_source_content_change_invalidates_identity(self):
        source = self.root / "ip.sv"
        source.write_text("module first; endmodule")
        before = runner.source_identity(self.root)
        source.write_text("module second; endmodule")
        self.assertNotEqual(before, runner.source_identity(self.root))

    def test_nonzero_command_is_not_success(self):
        report = {"commands": []}
        commands = runner.Commands(self.root, 2, report)
        with self.assertRaises(runner.RunFailure):
            commands.run("failing", [sys.executable, "-c", "raise SystemExit(7)"], self.root)
        self.assertEqual(report["commands"][0]["exit_code"], 7)

    def test_timeout_is_recorded_and_process_is_stopped(self):
        report = {"commands": []}
        commands = runner.Commands(self.root, 1, report)
        with self.assertRaises(runner.RunFailure):
            commands.run("timeout", [sys.executable, "-c", "import time; time.sleep(30)"], self.root)
        self.assertTrue(report["commands"][0]["timed_out"])

    def test_large_output_is_drained_but_log_is_bounded(self):
        report = {"commands": []}
        commands = runner.Commands(self.root, 5, report)
        commands.run("large", [sys.executable, "-c", f"print('x' * {runner.LOG_LIMIT + 100})"], self.root)
        self.assertEqual((self.root / "large.log").stat().st_size, runner.LOG_LIMIT)
        self.assertGreater(report["commands"][0]["log_truncated_bytes"], 0)

    def test_interrupt_stops_the_owned_child_before_returning(self):
        pid_file = self.root / "child.pid"
        output_file = self.root / "cancel-result.json"
        child = f"import os,time; open({str(pid_file)!r}, 'w').write(str(os.getpid())); time.sleep(30)"
        script = f'''
import importlib.util, json, os, signal, sys, threading
from pathlib import Path
spec = importlib.util.spec_from_file_location("fixture_runner", {str(runner.FIXTURE / "run.py")!r})
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
report = {{"commands": []}}
timer = threading.Timer(0.5, lambda: os.kill(os.getpid(), signal.SIGINT))
timer.start()
try:
    module.Commands(Path({str(self.root)!r}), 10, report).run("cancel", [sys.executable, "-c", {child!r}], Path({str(self.root)!r}))
except KeyboardInterrupt:
    Path({str(output_file)!r}).write_text(json.dumps(report))
finally:
    timer.cancel()
'''
        subprocess.run([sys.executable, "-c", script], check=True, timeout=12)
        result = json.loads(output_file.read_text())
        self.assertTrue(result["commands"][0]["cancelled"])
        pid = int(pid_file.read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_cancellation_kills_descendant_that_ignores_term(self):
        descendant_file = self.root / "descendant.pid"
        leader_file = self.root / "leader.pid"
        output_file = self.root / "descendant-result.json"
        descendant = (
            "import os,signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
            f"open({str(descendant_file)!r}, 'w').write(str(os.getpid())); time.sleep(30)"
        )
        leader = (
            f"import os,subprocess,sys,time; open({str(leader_file)!r}, 'w').write(str(os.getpid())); "
            f"subprocess.Popen([sys.executable, '-c', {descendant!r}], "
            "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(30)"
        )
        script = f'''
import importlib.util, json, os, signal, sys, threading
from pathlib import Path
spec = importlib.util.spec_from_file_location("fixture_runner", {str(runner.FIXTURE / "run.py")!r})
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
report = {{"commands": []}}
timer = threading.Timer(0.75, lambda: os.kill(os.getpid(), signal.SIGINT))
timer.start()
try:
    module.Commands(Path({str(self.root)!r}), 10, report).run("descendant", [sys.executable, "-c", {leader!r}], Path({str(self.root)!r}))
except KeyboardInterrupt:
    Path({str(output_file)!r}).write_text(json.dumps(report))
finally:
    timer.cancel()
'''
        try:
            subprocess.run([sys.executable, "-c", script], check=True, timeout=12)
            result = json.loads(output_file.read_text())
            self.assertTrue(result["commands"][0]["cancelled"])
            pid = int(descendant_file.read_text())
            state_file = Path(f"/proc/{pid}/stat")
            # An orphan may remain briefly as a zombie until its reaper collects it.
            if state_file.exists():
                state = state_file.read_text().split(") ", 1)[1].split()[0]
                self.assertIn(state, {"Z", "X"})
            # If this test process is a child subreaper, the killed orphan was
            # re-parented here: reap it so no zombie child outlives the test.
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                try:
                    if os.waitpid(pid, os.WNOHANG)[0] == pid:
                        break
                except ChildProcessError:
                    break  # not our child: init or another reaper collects it
                time.sleep(0.01)
        finally:
            if leader_file.exists():
                try:
                    os.killpg(int(leader_file.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass


if __name__ == "__main__":
    # The native qualifier runs this file directly with --result-json so the
    # exact executed/skipped/failed method roster is recorded structurally.
    raise SystemExit(runner.unittest_main(sys.modules[__name__], sys.argv[1:]))
