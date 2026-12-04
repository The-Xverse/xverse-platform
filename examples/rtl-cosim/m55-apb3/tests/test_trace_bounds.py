"""Bounded opt-in VCD trace qualification (feature 024, RV-T005, trace group).

Every case exercises the actual trace-capable model built by the qualifier
(its bytes are checked against the receipt's modelDigest first):

* Probe cases load that libVtop.so in a fresh interpreter and call its
  exported ``xverse_trace_probe``, which drives the same trace Session,
  bounded VerilatedVcdFile sink, evaluate hook, upstream APB3 bus code and
  ReferenceAPB3 sideband against a private model with caller-selected caps.
  This is how byte/cycle boundaries below the production 8 MiB / 110000 caps
  and real write failures (RLIMIT_FSIZE) are reached without changing the
  production constants. The export refuses unless XVERSE_TRACE_PROBE=1
  (amendment A-004), which only these tests set in their own probe process,
  and it locates its trace directory from its last argument exactly as
  Init() does (amendment A-003).
* Native cases launch the pinned Renode apphost with the fixed direct recipe
  in trace mode vcd or none (closed A-001 environment) and re-check the
  published status and waveform exactly as the backend would.

Under ``run.py qualify --trace-mode vcd`` the qualifier passes
--qualification-context. Run standalone, the cases need RENODE_ROOT, RVI_ROOT
and a completed vcd-capable build in XVERSE_RTL_BUILD_DIR (default
build/rtl-verification) and otherwise skip; a skip never satisfies
qualification.
"""

import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import threading
import time
import unittest

_spec = importlib.util.spec_from_file_location("direct_capture_support", Path(__file__).parent / "test_direct_capture.py")
direct = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(direct)
runner = direct.runner

PROBE_TICKS = 200
PROBE_FIXED_CYCLES = 14  # reset 2, three APB writes 3 x 3, one APB read 3
PROBE_MALFORMED_CYCLES = 9  # two forwarded writes 2 x 3, one reserved read 3
IP_RESULT = 0x23456789  # 0x12345678 + 0x11111111 computed by the RTL
PROBE = r"""
import ctypes, json, sys
library = ctypes.CDLL(sys.argv[1])
probe = library.xverse_trace_probe
probe.restype = ctypes.c_int
probe.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint32,
                  ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t]
out = (ctypes.c_uint64 * 8)()
code = probe(*[int(value) for value in sys.argv[2:7]], out, 8)
sys.stdout.write(json.dumps({"code": code, "out": list(out)}))
"""
# The probe locates its trace directory exactly like Init(): from its last
# argument, <command directory>/run.resc, next to a regular capture.py.
COMMAND_FILES = ["capture.py", "run.resc"]
CLOSE_LINE = "        monitor.Machine.SystemBus.WriteDoubleWord(_TRACE_CLOSE_ADDRESS, _TRACE_CLOSE_VALUE)\n"


def boundaries(data):
    """Start offsets of every committed dump transaction ("#<time>" lines)."""
    starts = [index + 1 for index in range(len(data) - 1) if data[index:index + 2] == b"\n#"]
    return starts, starts[1:] + [len(data)]


class TraceBoundsTests(direct._NativeCases, unittest.TestCase):
    """The fixed eight-case trace roster of a vcd verification receipt."""

    def setUp(self):
        context = self.native()
        if context.inputs["traceCapability"] != "vcd":
            self.skipTest("the selected build is not trace-capable; qualification never accepts this skip")
        model = runner.read_beneath(context.build_dir, "libVtop.so", 16 * 1024 * 1024)
        self.assertEqual(runner.bytes_digest(model), context.inputs["modelDigest"])
        self.context = context
        self.model = model

    # -- probe helpers ---------------------------------------------------------

    def probe(self, name, *, max_bytes=runner.TRACE_MAX_BYTES, max_cycles=runner.TRACE_MAX_CYCLES,
              ticks=PROBE_TICKS, closes=1, malformed=0, file_size_limit=None, mode="vcd", run_id=None,
              nonce=None, gate=True, interpreter=None, command_dir=None):
        work = self.context.output_dir / name
        work.mkdir(parents=True)
        cwd = command_dir or work / "cwd"
        cwd.mkdir(parents=True, exist_ok=True)
        for member in COMMAND_FILES:
            (cwd / member).write_bytes(b"# probe command-directory placeholder\n")
        library = work / "libVtop.so"
        runner.write_new_file(library, self.model)
        identity = {"runId": run_id or f"probe-{name}", "captureNonce": nonce or self.context.fresh_nonce()}
        environment = {"XVERSE_TRACE_MODE": mode, "XVERSE_TRACE_RUN_ID": identity["runId"],
                       "XVERSE_TRACE_NONCE": identity["captureNonce"]}
        if gate:
            environment["XVERSE_TRACE_PROBE"] = "1"

        def limits():
            if file_size_limit is not None:
                signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
                resource.setrlimit(resource.RLIMIT_FSIZE, (file_size_limit, file_size_limit))

        completed = subprocess.run(
            [str(interpreter or sys.executable), "-I", "-B", "-c", PROBE, str(library), str(max_bytes),
             str(max_cycles), str(ticks), str(closes), str(malformed), str(cwd / "run.resc")],
            cwd=work, env=environment, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120, preexec_fn=limits)
        self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace")[-2000:])
        reply = json.loads(completed.stdout)
        out = reply["out"]
        trace = runner.observe_trace_outputs(cwd, identity, "vcd", max_cycles=max_cycles)
        waveform = (cwd / "trace.vcd").read_bytes() if (cwd / "trace.vcd").exists() else None
        # Nothing is written to the probe's process working directory.
        self.assertEqual([path.name for path in work.iterdir() if path.name.startswith("trace")], [])
        return {"code": reply["code"], "observed": out[0], "ipResult": out[1], "refused": out[2],
                "statusBeforeClose": out[3], "reservedRead": out[4], "trace": trace, "waveform": waveform,
                "cwd": cwd, "identity": identity}

    def reference(self, ticks=PROBE_TICKS):
        """An uncapped probe run: complete trace, its bytes and transaction boundaries."""
        result = self.probe(f"reference-{self.id().rsplit('.', 1)[-1]}", ticks=ticks)
        self.assertEqual(result["code"], 0)
        self.assert_complete(result, ticks + PROBE_FIXED_CYCLES)
        data = result["waveform"]
        starts, ends = boundaries(data)
        self.assertEqual(len(starts), 2 * (ticks + PROBE_FIXED_CYCLES) + 1)  # t=0 plus every transition
        return result, data, starts, ends

    def assert_hal_unaffected(self, result, total):
        # The RTL computed the same result and saw every clock edge, whatever
        # happened to the optional trace.
        self.assertEqual(result["code"], 0)
        self.assertEqual(result["ipResult"], IP_RESULT)
        self.assertEqual(result["observed"], total)
        self.assertEqual(result["trace"]["native"]["lastObservedCycle"], str(total))

    def assert_complete(self, result, total):
        trace = result["trace"]
        self.assertEqual((trace["status"], trace["reason"]), ("complete", None), trace)
        self.assertEqual(trace["native"]["lastCycle"], str(total))
        self.assertEqual(trace["vcd"]["leaves"], sorted(runner.TRACE_SIGNALS))
        self.assertEqual(trace["vcd"]["unexpected"], [])
        self.assertEqual(trace["vcd"]["timescale"], "1ns")
        self.assert_hal_unaffected(result, total)

    def assert_truncated(self, result, *, status, reason, size, last_cycle, reference=None):
        trace = result["trace"]
        self.assertEqual((trace["status"], trace["reason"]), (status, reason), trace)
        self.assertEqual(trace["native"]["sizeBytes"], size)
        self.assertEqual(len(result["waveform"]), size)
        self.assertEqual(trace["native"]["lastCycle"], None if last_cycle is None else str(last_cycle))
        self.assertEqual(trace["filesPresent"], ["trace-status.json", "trace.vcd"])
        if reference is not None:
            # Only complete transactions reached the file: a byte prefix of the
            # uncapped waveform ending at a transaction boundary, never a
            # fabricated or partial sample.
            self.assertEqual(result["waveform"], reference[:size])

    # -- the fixed roster --------------------------------------------------------

    def test_cap_below_header(self):
        reference, data, starts, _ends = self.reference()
        total = PROBE_TICKS + PROBE_FIXED_CYCLES
        header = starts[0]
        self.assertTrue(data[:header].endswith(b"$enddefinitions $end\n\n\n"))
        for cap in (0, 1, header - 1):
            with self.subTest(cap=cap):
                result = self.probe(f"below-header-{cap}", max_bytes=cap)
                self.assert_truncated(result, status="unavailable", reason="byte-cap", size=0, last_cycle=None)
                self.assertIsNone(result["trace"]["native"]["vcdTimescale"])
                self.assert_hal_unaffected(result, total)

    def test_cap_below_dump(self):
        reference, data, starts, ends = self.reference()
        total = PROBE_TICKS + PROBE_FIXED_CYCLES
        header = starts[0]
        for cap in (header, ends[0] - 1):
            with self.subTest(cap=cap):
                # The header fits, the initial t=0 dump does not: no sample.
                result = self.probe(f"below-first-dump-{cap}", max_bytes=cap)
                self.assert_truncated(result, status="unavailable", reason="byte-cap", size=header, last_cycle=None,
                                      reference=data)
                self.assertEqual(result["trace"]["native"]["vcdTimescale"], "1ns")
                self.assertEqual(result["trace"]["vcd"]["samples"], 0)
                self.assert_hal_unaffected(result, total)
        result = self.probe("first-dump-only", max_bytes=ends[0])
        self.assert_truncated(result, status="partial", reason="byte-cap", size=ends[0], last_cycle=0, reference=data)
        self.assert_hal_unaffected(result, total)
        for k in (101, 2 * total - 7):
            with self.subTest(transition=k):
                # Dump k is one byte too large; dumps 0..k-1 remain.
                result = self.probe(f"below-dump-{k}", max_bytes=ends[k] - 1)
                self.assert_truncated(result, status="partial", reason="byte-cap", size=ends[k - 1],
                                      last_cycle=k // 2, reference=data)
                self.assertEqual(result["trace"]["vcd"]["lastTimestamp"], (k - 1) * runner.TRACE_HALF_PERIOD_NS)
                self.assert_hal_unaffected(result, total)

    def test_exact_byte_boundary(self):
        reference, data, starts, ends = self.reference()
        total = PROBE_TICKS + PROBE_FIXED_CYCLES
        exact = self.probe("exact-full", max_bytes=len(data))
        self.assert_complete(exact, total)
        self.assertEqual(exact["waveform"], data)
        short = self.probe("exact-full-minus-one", max_bytes=len(data) - 1)
        self.assert_truncated(short, status="partial", reason="byte-cap", size=ends[-2],
                              last_cycle=(len(starts) - 2 + 1) // 2, reference=data)
        self.assert_hal_unaffected(short, total)
        for k in (100, 101):
            with self.subTest(transition=k):
                result = self.probe(f"exact-dump-{k}", max_bytes=ends[k])
                self.assert_truncated(result, status="partial", reason="byte-cap", size=ends[k],
                                      last_cycle=(k + 1) // 2, reference=data)
        # Exact cycle boundary: the cap equal to every observed rising edge is
        # complete; one less stops after the falling edge of that cycle.
        at_cap = self.probe("cycle-cap-exact", max_cycles=total)
        self.assert_complete(at_cap, total)
        self.assertEqual(at_cap["waveform"], data)
        below = self.probe("cycle-cap-minus-one", max_cycles=total - 1)
        self.assert_truncated(below, status="partial", reason="cycle-cap", size=ends[2 * (total - 1)],
                              last_cycle=total - 1, reference=data)
        self.assertEqual(below["trace"]["vcd"]["lastTimestamp"], 2 * (total - 1) * runner.TRACE_HALF_PERIOD_NS)
        self.assert_hal_unaffected(below, total)
        # The production bounds are the reviewed constants.
        self.assertEqual((runner.TRACE_MAX_BYTES, runner.TRACE_MAX_CYCLES), (8 * 1024 * 1024, 110000))

    def test_trace_write_failure(self):
        reference, data, starts, ends = self.reference()
        total = PROBE_TICKS + PROBE_FIXED_CYCLES
        header = starts[0]
        limit = ends[150] + 7  # the file-size limit falls inside dump 151
        result = self.probe("write-failure-dump", file_size_limit=limit)
        self.assert_truncated(result, status="partial", reason="io-error", size=ends[150], last_cycle=151 // 2,
                              reference=data)
        self.assertLessEqual(len(result["waveform"]), limit)
        self.assert_hal_unaffected(result, total)
        result = self.probe("write-failure-header", file_size_limit=header - 10)
        self.assert_truncated(result, status="unavailable", reason="io-error", size=0, last_cycle=None)
        self.assert_hal_unaffected(result, total)

    def test_cancel_before_close(self):
        total = PROBE_TICKS + PROBE_FIXED_CYCLES
        # Probe: the run ends without the sideband close; only the unfinalized
        # temporary waveform exists and is never trusted.
        result = self.probe("probe-no-close", closes=0)
        self.assertEqual(result["code"], 0)
        self.assertEqual(result["observed"], total)
        trace = result["trace"]
        self.assertEqual((trace["status"], trace["reason"]), ("unavailable", "missing-status"))
        self.assertEqual(trace["filesPresent"], ["trace.vcd.tmp"])
        self.assertIsNone(trace["native"])
        self.assertIsNone(trace["waveform"])
        # Native: a user cancel selected right after readiness, enforced with
        # the public handle's SIGTERM path before the script reaches the close.
        context = self.context
        owner = runner.DirectOwner()
        pids = []

        def remember(pid):
            pids.append(pid)
            return runner.read_proc_environ(pid)

        work = context.output_dir / "trace-cancel-before-close"

        def cancel():
            direct._wait_for_file(work / "ready.json")
            owner.select("user-cancel")
            os.kill(pids[0], signal.SIGTERM)

        thread = threading.Thread(target=cancel, daemon=True)
        thread.start()
        identity, native = self.run_case(context, "poll-and-irq", context.fresh_nonce(), work.name, owner=owner,
                                         environ_reader=remember)
        thread.join(10)
        self.assertEqual((native.stop_reason, native.failure), ("user-cancel", "RTL_CANCELLED"), native.summary())
        self.assertEqual(native.cleanup, "released")
        self.assertIsNone(native.capture)
        self.assert_no_descendants_or_listeners(native, minimum_samples=1)
        trace = native.trace
        self.assertEqual((trace["status"], trace["reason"]), ("unavailable", "missing-status"), trace)
        self.assertNotIn("trace-status.json", trace["filesPresent"])
        self.assertNotIn("trace.vcd", trace["filesPresent"])
        self.assertIn("trace.vcd.tmp", trace["filesPresent"])
        self.assertIsNone(trace["native"])
        self.assertIsNone(trace["waveform"])

    def test_repeated_close(self):
        total = PROBE_TICKS + PROBE_FIXED_CYCLES
        run_id, nonce = "probe-repeated-close", self.context.fresh_nonce()
        results = {count: self.probe(f"close-x{count}", closes=count, run_id=run_id, nonce=nonce)
                   for count in (1, 2, 3)}
        once = results[1]
        self.assert_complete(once, total)
        for count in (2, 3):
            with self.subTest(closes=count):
                # A repeated close neither ticks the RTL nor republishes: the
                # same observed cycles, status bytes and waveform bytes.
                self.assert_complete(results[count], total)
                self.assertEqual(results[count]["observed"], once["observed"])
                self.assertEqual((results[count]["cwd"] / "trace-status.json").read_bytes(),
                                 (once["cwd"] / "trace-status.json").read_bytes())
                self.assertEqual(results[count]["waveform"], once["waveform"])
                self.assertEqual(sorted(path.name for path in results[count]["cwd"].iterdir()),
                                 COMMAND_FILES + ["trace-status.json", "trace.vcd"])
        # Native: the fixed script with its close issued twice.
        template = self.context.templates["capture.py.in"].decode("ascii")
        self.assertEqual(template.count(CLOSE_LINE), 1)
        templates = dict(self.context.templates)
        templates["capture.py.in"] = template.replace(CLOSE_LINE, CLOSE_LINE + CLOSE_LINE).encode("ascii")
        identity, native = self.run_case(self.context, "poll-and-irq", self.context.fresh_nonce(),
                                         "trace-repeated-close", templates=templates, trace_mode="vcd")
        self.assertIsNone(native.failure, native.summary())
        self.assertEqual(native.capture, runner.expected_capture(identity, "poll-and-irq"))
        direct.assert_normal_reference_trace(self, native.trace)

    def test_trace_disabled_equivalence(self):
        context = self.context
        runs = {}
        for mode in ("none", "vcd"):
            identity, result = self.run_case(context, "poll-and-irq", context.fresh_nonce(), f"trace-equivalence-{mode}",
                                             trace_mode=mode)
            self.assertIsNone(result.failure, result.summary())
            self.assertEqual(result.capture, runner.expected_capture(identity, "poll-and-irq"))
            self.assertEqual(result.child_environment["names"], runner.CHILD_ENVIRONMENT_NAMES[mode])
            runs[mode] = result
        # Trace-off on the trace-capable model: no trace or status file at all,
        # and the HAL observation equals the traced run's and the fixed oracle.
        self.assertEqual((runs["none"].trace["status"], runs["none"].trace["filesPresent"]), ("disabled", []))
        self.assertEqual([snapshot["raw"] for snapshot in runs["none"].capture["snapshots"]],
                         [snapshot["raw"] for snapshot in runs["vcd"].capture["snapshots"]])
        direct.assert_normal_reference_trace(self, runs["vcd"].trace)
        # Native modes that must not trace: none, an unknown mode and invalid
        # metadata create no file and leave the sideband an ordinary write.
        for name, mode, nonce in (("probe-mode-none", "none", None), ("probe-mode-upper", "VCD", None),
                                  ("probe-bad-nonce", "vcd", "NOT-A-NONCE")):
            with self.subTest(name):
                result = self.probe(name, mode=mode, nonce=nonce)
                self.assertEqual(result["code"], 2)
                self.assertEqual(sorted(path.name for path in result["cwd"].iterdir()), COMMAND_FILES)
        # A-004: without XVERSE_TRACE_PROBE=1 (never in the closed child
        # environment) the probe export refuses and creates nothing.
        result = self.probe("probe-not-enabled", gate=False)
        self.assertEqual(result["code"], 6)
        self.assertEqual(sorted(path.name for path in result["cwd"].iterdir()), COMMAND_FILES)
        # A-003 / R5-01: the command directory is refused, creating nothing,
        # when it equals or lies inside the runtime root (the directory of
        # realpath(/proc/self/exe), here a copied interpreter) or when any
        # path component is a symlink; the production check is independent
        # of the process working directory.
        work = self.context.output_dir / "probe-directory-refusals"
        fake_root = work / "fake-runtime-root"
        (fake_root / "nested" / "cmd").mkdir(parents=True)
        interpreter = fake_root / "python3"
        shutil.copy2(os.path.realpath(sys.executable), interpreter)
        real = work / "real"
        (real / "cmd").mkdir(parents=True)
        (work / "linked").symlink_to(real, target_is_directory=True)
        for name, command_dir in (("probe-in-runtime-root", fake_root / "nested" / "cmd"),
                                  ("probe-is-runtime-root", fake_root),
                                  ("probe-symlink-component", work / "linked" / "cmd")):
            with self.subTest(name):
                result = self.probe(name, interpreter=interpreter, command_dir=command_dir)
                self.assertEqual(result["code"], 5)
                self.assertEqual([path.name for path in command_dir.iterdir() if path.name.startswith("trace")], [])
                self.assertEqual(result["trace"]["reason"], "missing-status")
        # The same copied interpreter traces normally outside its root, so the
        # refusals above come from the directory rules alone.
        result = self.probe("probe-outside-runtime-root", interpreter=interpreter)
        self.assert_complete(result, PROBE_TICKS + PROBE_FIXED_CYCLES)

    def test_malformed_close_command(self):
        total = PROBE_TICKS + PROBE_FIXED_CYCLES
        result = self.probe("malformed-close", malformed=1)
        # Three wrong-width/out-of-range/misaligned closes and one 16-bit
        # reserved read are refused by the existing access check; a wrong
        # address and a wrong value are forwarded as ordinary reserved writes
        # (ticking the RTL). None of them closed or published the trace, and
        # the reserved register still reads zero.
        self.assertEqual(result["refused"], 4)
        self.assertEqual(result["statusBeforeClose"], 0)
        self.assertEqual(result["reservedRead"], 0)
        self.assert_complete(result, total + PROBE_MALFORMED_CYCLES)
        # Native: malformed close commands issued before the first RunFor do
        # not end the trace; it still covers the whole run up to the cap.
        template = self.context.templates["capture.py.in"].decode("ascii")
        run_for = '    _run_for("0.1")\n'
        self.assertEqual(template.count(run_for), 1)
        malformed = ("    monitor.Machine.SystemBus.WriteDoubleWord(_TRACE_CLOSE_ADDRESS, _TRACE_CLOSE_VALUE ^ 1)\n"
                     "    monitor.Machine.SystemBus.WriteDoubleWord(_TRACE_CLOSE_ADDRESS - 4, _TRACE_CLOSE_VALUE)\n")
        templates = dict(self.context.templates)
        templates["capture.py.in"] = template.replace(run_for, malformed + run_for).encode("ascii")
        identity, native = self.run_case(self.context, "irq-disconnected", self.context.fresh_nonce(),
                                         "trace-malformed-close", templates=templates, trace_mode="vcd")
        self.assertIsNone(native.failure, native.summary())
        self.assertEqual(native.capture, runner.expected_capture(identity, "irq-disconnected"))
        # The trace still runs to the cycle cap: no malformed close ended it.
        direct.assert_normal_reference_trace(self, native.trace)


if __name__ == "__main__":
    raise SystemExit(runner.unittest_main(sys.modules[__name__], sys.argv[1:]))
