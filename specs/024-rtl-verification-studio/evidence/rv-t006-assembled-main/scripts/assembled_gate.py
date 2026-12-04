#!/usr/bin/env python3
"""RV-T006 assembled verification of the merged platform main candidate, under A-002 errata E1/E2/E2a.

Usage: assembled_gate.py OUT        (env.sh sourced; GATE_OWN_WORKTREES=platform-main-integration)

Gate (STV-T010 evidence tooling, gate_v2 = the E2a-corrected E1 process check with the own-worktree exclusion):
- the host reservation marker <build root>/HOST-RESERVED (purpose and start time only) exists from before the first
  wait until the end;
- phase P (setup + static checks) starts when no process of another worktree of this build root (or its toolchains)
  runs (E1 only; not load-gated);
- phase T (test set) starts when, in addition, load1 <= 6.0 and load5 <= 6.0 (E2); load and other-worktree processes
  are sampled every 10 s; a run with any load1 sample > 8.0 is VOID, a run with any other-worktree process sample is
  INVALID under E1; both are retained and repeated, at most 3 runs; each gate wait is bounded at 3 h;
- otherwise the run counts as is and every failure counts.
"""
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(os.environ["VSDX_ROOT"])
sys.path.insert(0, str(ROOT / "scratch" / "stv-t010-r5"))
import gate_v2  # noqa: E402  (patches run_r1.classify_all / gate_run.dx_node_processes)

g, r1 = gate_v2.g, gate_v2.r1
ra = r1.ra
I = ROOT / "worktrees" / "platform-main-integration"
S = ROOT / "worktrees" / "studio-002"
MARKER = ROOT / "HOST-RESERVED"
HERE = Path(__file__).resolve().parent
START_MAX, VOID_ABOVE, SAMPLE_S, MAX_RUNS, WAIT_S = 6.0, 8.0, 10, 3, 3 * 3600


def state():
    seen = gate_v2.classify_all()
    l1, l5, l15 = g.loads()
    return {"t": ra.now(), "load1": l1, "load5": l5, "load15": l15, "ours": seen["ours"], "external": seen["external"]}


def wait_gate(path, load_gated):
    start = time.monotonic()
    with path.open("w") as f:
        while True:
            s = state()
            f.write(json.dumps(s, sort_keys=True) + "\n")
            f.flush()
            if not s["ours"] and (not load_gated or (s["load1"] <= START_MAX and s["load5"] <= START_MAX)):
                f.write(json.dumps({"t": ra.now(), "gate": "OPEN"}) + "\n")
                return True
            if time.monotonic() - start > WAIT_S:
                f.write(json.dumps({"t": ra.now(), "gate": "TIMEOUT"}) + "\n")
                return False
            time.sleep(10)


class Sampler:
    def __init__(self, path):
        self.path, self.stop, self.samples = path, threading.Event(), []

    def __enter__(self):
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()
        return self

    def loop(self):
        with self.path.open("w") as f:
            while not self.stop.is_set():
                s = state()
                self.samples.append(s)
                f.write(json.dumps(s, sort_keys=True) + "\n")
                f.flush()
                self.stop.wait(SAMPLE_S)

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join()


def penv(tmp, **extra):
    env = dict(os.environ)
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH"):
        env.pop(key, None)
    env.update(PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(tmp), **extra)
    return env


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def phase_p(out):
    """Own platform venv (repository uv.lock, frozen/offline, plus pytest 8.4.2 as in the candidate venv), SDK native exchange, static checks."""
    tmp = out / "tmp-p"
    tmp.mkdir(parents=True, exist_ok=True)
    env = penv(tmp)
    codes = {}
    ra.git_state(I, out, "p-platform-git-before")
    codes["p1-sync"] = ra.run(out, "p1-sync", ["uv", "sync", "--frozen", "--offline", "--python", "3.13.13"], I, env)
    codes["p2-pytest"] = ra.run(out, "p2-pytest", ["uv", "pip", "install", "--offline", "--python", ".venv/bin/python",
                                                   "pytest==8.4.2"], I, env)
    ra.run(out, "p4-freeze", ["uv", "pip", "freeze", "--python", ".venv/bin/python"], I, env)
    tool = ROOT / "toolchains"
    build = out / "sdk-native-build"
    nenv = penv(tmp, XVERSE_XCOM_T025_TEST_TOOLCHAIN=str(Path.home() / ".cache/xverse-xcom-t025-gtest-prefix"))
    codes["p5-native-configure"] = ra.run(out, "p5-native-configure", [
        "cmake", "-S", str(I), "-B", str(build), "-G", "Ninja", f"-DXVERSE_XCOM_TOOLCHAIN={tool}/xcom-prefix-7e6",
        f"-DXVERSE_XCOM_PACKAGE_MANIFEST={tool}/xcom-packages-7e6/package-manifest.json"], I, nenv)
    codes["p6-native-build"] = ra.run(out, "p6-native-build", ["cmake", "--build", str(build), "--target",
                                                               "xverse_maestro_public_native_exchange", "--parallel", "8"],
                                      I, nenv)
    exchange = build / "tests/maestro_public/native/xverse_maestro_public_native_exchange"
    facts = {"exchangeSha256": sha(exchange) if exchange.exists() else None}
    codes["p7-static-checks"] = ra.run(out, "p7-static-checks", [sys.executable, "-I", str(HERE / "static_checks.py"),
                                                                 str(out)], HERE, env)
    sdir = tmp / "studio"
    sdir.mkdir(exist_ok=True)
    senv = penv(sdir, PYTHONPATH=str(S / "services/studio-api/src"))
    codes["p8-studio-checker"] = ra.run(out, "p8-studio-checker", [str(S / ".venv/bin/python"),
                                                                   "scripts/check_platform_compatibility.py"], S, senv)
    ra.git_state(I, out, "p-platform-git-after")
    ra.git_state(S, out, "p-studio-git-after")
    return codes, facts, exchange


def test_set(out, n, exchange):
    d = out / f"t-run{n}"
    tmp = d / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = penv(tmp, XVERSE_MPX_NATIVE_EXCHANGE=str(exchange))
    py = str(I / ".venv/bin/python")
    sel = json.loads((I / "specs/024-rtl-verification-studio/contracts/linux-regression-selection.json").read_text())
    base = ["-m", "pytest", "-q", "-p", "no:cacheprovider"]
    rr = ["--renode-root", os.environ["RENODE_ROOT"], "--rvi-root", os.environ["RVI_ROOT"],
          "--build-dir", "build/rtl-verification"]
    runner = ["python3", "examples/rtl-cosim/m55-apb3/run.py"]
    codes = {}
    ra.git_state(I, d, "git-before")
    with Sampler(d / "load-and-process.jsonl") as log:
        codes["t1-sdk-selection"] = ra.run(d, "t1-sdk-selection", [py, *base, f"--junitxml={tmp}/t1.xml",
                                                                   *sel["python"]["xverse-platform"]["nodeIds"]], I, env,
                                           timeout=3600)
        codes["t2-rtl-profile"] = ra.run(d, "t2-rtl-profile", [py, *base, f"--junitxml={tmp}/t2.xml",
                                                               "tests/test_rtl_verification_profile.py"], I, env,
                                         timeout=3600)
        codes["t3-qualify-none"] = ra.run(d, "t3-qualify-none", [*runner, "qualify", *rr, "--trace-mode", "none",
                                                                 "--timeout-seconds", "600"], I, env, timeout=3600)
        (I / "build/rtl-verification/bundles").mkdir(parents=True, exist_ok=True)
        receipt = sorted((I / "build/rtl-verification/evidence").glob("*/verification-receipt.json"),
                         key=lambda p: p.stat().st_mtime)
        if codes["t3-qualify-none"] == 0 and receipt:
            codes["t4-package-none"] = ra.run(d, "t4-package-none", [
                *runner, "package", *rr, "--verification-receipt", str(receipt[-1].relative_to(I)),
                "--output", f"build/rtl-verification/bundles/assembled-r{n}-none"], I, env, timeout=1800)
        codes["t5-qualify-vcd"] = ra.run(d, "t5-qualify-vcd", [*runner, "qualify", *rr, "--trace-mode", "vcd",
                                                               "--timeout-seconds", "600"], I, env, timeout=3600)
        receipt = sorted((I / "build/rtl-verification/evidence").glob("*/verification-receipt.json"),
                         key=lambda p: p.stat().st_mtime)
        if codes["t5-qualify-vcd"] == 0 and receipt:
            codes["t6-package-vcd"] = ra.run(d, "t6-package-vcd", [
                *runner, "package", *rr, "--verification-receipt", str(receipt[-1].relative_to(I)),
                "--output", f"build/rtl-verification/bundles/assembled-r{n}-vcd"], I, env, timeout=1800)
        codes["t7-m55-tests"] = ra.run(d, "t7-m55-tests", [py, *base, f"--junitxml={tmp}/t7.xml",
                                                           "examples/rtl-cosim/m55-apb3/tests/"], I, env, timeout=3600)
    ra.git_state(I, d, "git-after")
    for xml in tmp.glob("*.xml"):
        (d / xml.name).write_bytes(xml.read_bytes())
    peak = max((s["load1"] for s in log.samples), default=None)
    overlap = [s for s in log.samples if s["ours"]]
    verdict = {"run": n, "samples": len(log.samples), "maxLoad1": peak,
               "maxLoad5": max((s["load5"] for s in log.samples), default=None),
               "void": peak is None or peak > VOID_ABOVE, "e1Invalid": bool(overlap),
               "e1Overlap": [{"t": s["t"], "ours": s["ours"]} for s in overlap], "exitCodes": codes,
               "loadLogSha256": sha(d / "load-and-process.jsonl")}
    (out / f"gate-t-run{n}.json").write_text(json.dumps(verdict, indent=1) + "\n")
    return verdict


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    started = ra.now()
    MARKER.write_text("purpose: RV-T006 assembled verification of the merged platform main candidate "
                      f"(A-002 E1/E2/E2a)\nstarted: {started}\n")
    summary = {"markerCreated": started, "ownWorktrees": sorted(gate_v2.OWN), "runs": []}
    try:
        if not wait_gate(out / "gate-wait-p.jsonl", load_gated=False):
            summary["result"] = "NOT_RUN: E1 gate timeout before phase P"
            return
        with Sampler(out / "p-load-and-process.jsonl") as plog:
            pcodes, pfacts, exchange = phase_p(out)
        summary["phaseP"] = {"exitCodes": pcodes, **pfacts,
                             "e1Overlap": [{"t": s["t"], "ours": s["ours"]} for s in plog.samples if s["ours"]],
                             "maxLoad1": max((s["load1"] for s in plog.samples), default=None)}
        if any(c != 0 for k, c in pcodes.items() if k != "p7-static-checks" and k != "p8-studio-checker") \
                or not exchange.exists():
            summary["result"] = "SETUP_FAILED"
            return
        for n in range(1, MAX_RUNS + 1):
            if not wait_gate(out / f"gate-wait-t-run{n}.jsonl", load_gated=True):
                summary["runs"].append({"run": n, "gate": "TIMEOUT"})
                break
            v = test_set(out, n, exchange)
            summary["runs"].append(v)
            if not v["void"] and not v["e1Invalid"]:
                break
        counted = [r for r in summary["runs"] if "void" in r and not r["void"] and not r["e1Invalid"]]
        summary["countedRun"] = counted[0]["run"] if counted else None
        summary["result"] = "COUNTED" if counted else "NOT_RUN: no counting run within the caps"
    finally:
        MARKER.unlink(missing_ok=True)
        summary["markerRemoved"] = ra.now()
        (out / "gate-summary.json").write_text(json.dumps(summary, indent=1) + "\n")


if __name__ == "__main__":
    main()
