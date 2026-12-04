#!/usr/bin/env python3
"""Build and verify the bounded M55/APB3 reference experiment (Linux only).

This is a fixture runner, not a generic X-Verse runtime provider. Every command
is fixed here; XDL, RTL, and firmware metadata never supply executable commands.

Operations check/build/test-rtl/test-cosim/all are the retained standalone
recipe. ``qualify`` runs the fixed native qualification of feature 024 and
publishes a closed verification receipt; ``package`` turns an explicitly
selected receipt plus the current clean build into the eight-member reference
bundle, its separate manifest and a trust-record candidate. Neither operation
downloads anything, enrolls a bundle, or overwrites existing output.
"""

from __future__ import annotations

import argparse
import base64
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
import unittest
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Callable

FIXTURE = Path(__file__).resolve().parent
REPO = FIXTURE.parents[2]
LOG_LIMIT = 2 * 1024 * 1024
EXPECTED_TESTS = {
    "Firmware Should Verify Registers And Receive RTL Interrupt",
    "Disconnected RTL Interrupt Should Fail Firmware",
}
LIMITATIONS = [
    "Reference IP and firmware only; the user's IP/HAL has not been run.",
    "Cortex-M55 CPU timing is modeled, not RTL cycle accurate.",
    "APB3 envelope: aligned 32-bit MMIO, 256-byte window, always-ready slave, one IRQ.",
    "No DMA, full-SoC timing, four-state, power, safety-coverage or Palladium-parity claim.",
    "Standalone fixture; not an admitted X-Verse runtime provider.",
]


class RunFailure(RuntimeError):
    """An expected actionable build, dependency, or verification failure."""


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def source_identity(root: Path) -> dict[str, str]:
    """Hash supplied source inputs, excluding caches and generated build files."""
    result = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in {".git", "__pycache__", "build"} for part in relative.parts):
            continue
        if path.is_file() and path.suffix not in {".pyc", ".pyo"}:
            result[relative.as_posix()] = digest(path)
    return result


def disconnect_irq(text: str) -> str:
    """Generate only the documented negative fixture; reject ambiguous input."""
    mapping = "    0 -> nvic@0\n"
    if text.count(mapping) != 1:
        raise RunFailure("Expected exactly one reference IRQ0 mapping in platform.repl")
    return text.replace(mapping, "    // Deliberately disconnected for the negative test.\n")


def check_robot_result(path: Path) -> dict[str, str]:
    """An exit status or an empty/skipped suite never proves co-simulation."""
    if not path.is_file():
        raise RunFailure("Renode did not produce robot_output.xml")
    try:
        tests = ET.parse(path).getroot().findall(".//test")
    except ET.ParseError as error:
        raise RunFailure(f"Invalid Robot result XML: {error}") from error
    names = [test.attrib.get("name", "") for test in tests]
    if len(names) != len(EXPECTED_TESTS) or set(names) != EXPECTED_TESTS:
        raise RunFailure(f"Unexpected Robot tests: {names!r}")
    outcomes = {}
    for test in tests:
        status = test.find("status")
        outcome = status.attrib.get("status") if status is not None else None
        if outcome != "PASS":
            raise RunFailure(f"Test {test.attrib['name']!r} is {outcome!r}, not PASS")
        outcomes[test.attrib["name"]] = outcome
    return outcomes


class Commands:
    def __init__(self, evidence: Path, timeout: int, report: dict):
        self.evidence = evidence
        self.timeout = timeout
        self.report = report

    def run(self, name: str, command: list[str], cwd: Path) -> str:
        log = self.evidence / f"{name}.log"
        record = {"name": name, "argv": command, "cwd": str(cwd), "log": log.name}
        self.report["commands"].append(record)
        started = time.monotonic()
        timed_out = False
        cancelled = False
        output = bytearray()
        dropped = 0
        try:
            process = subprocess.Popen(
                command, cwd=cwd, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
            )
        except OSError as error:
            record.update({"error": str(error), "exit_code": None})
            raise RunFailure(f"Cannot start {name}: {error}") from error

        def drain() -> None:
            nonlocal dropped
            assert process.stdout is not None
            with log.open("wb") as stream:
                while block := process.stdout.read(8192):
                    kept = block[: max(0, LOG_LIMIT - len(output))]
                    output.extend(kept)
                    stream.write(kept)
                    dropped += len(block) - len(kept)

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()

        def stop_owned_group() -> int:
            deadline = time.monotonic() + 3
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                code = process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                code = None
            # The group can outlive its leader, even with no inherited pipe open.
            # Preserve the grace period, then kill any remaining owned descendants.
            try:
                os.killpg(process.pid, 0)
                time.sleep(max(0, deadline - time.monotonic()))
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            return process.wait(timeout=3) if code is None else code

        try:
            code = process.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            code = stop_owned_group()
        except KeyboardInterrupt:
            cancelled = True
            code = stop_owned_group()
        reader.join(timeout=5)
        if reader.is_alive():
            # A child may have retained the inherited pipe after its parent exited.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            reader.join(timeout=3)
            if reader.is_alive():
                raise RunFailure(f"Output pipe for {name} did not close")
        if process.stdout is not None:
            process.stdout.close()
        record.update({
            "exit_code": code, "timed_out": timed_out, "cancelled": cancelled,
            "duration_seconds": round(time.monotonic() - started, 3),
            "log_truncated_bytes": dropped, "log_sha256": digest(log),
        })
        text = output.decode("utf-8", errors="replace")
        if cancelled:
            raise KeyboardInterrupt
        if timed_out or code != 0:
            reason = f"timed out after {self.timeout}s" if timed_out else f"exited {code}"
            raise RunFailure(f"{name} {reason}; see {log}\n{text[-3000:]}")
        return text.strip()


def checked_tool(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise RunFailure(f"Missing {name}; install the documented prerequisite and add it to PATH")
    return executable


def preflight(args: argparse.Namespace, commands: Commands, lock: dict) -> dict:
    if platform.system() != "Linux" or platform.machine() not in {"x86_64", "AMD64"}:
        raise RunFailure("The validated reference host is Linux x86-64")
    renode = args.renode_root / "renode"
    renode_test = args.renode_root / "renode-test"
    for executable in (renode, renode_test):
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise RunFailure(f"Missing executable {executable}; supply a Renode portable root")
    integration = args.renode_root / "plugins" / "IntegrationLibrary"
    version_file = integration / "integration-library.cmake"
    if not version_file.is_file():
        raise RunFailure("Renode's bundled IntegrationLibrary is missing")
    wanted = lock["renode"]["integration_version"]
    if f"set(COSIM_VERSION {wanted})" not in version_file.read_text():
        raise RunFailure(f"Expected IntegrationLibrary {wanted} from the pinned Renode release")
    tools = {name: checked_tool(name) for name in (
        "git", "cmake", "ctest", "verilator", "arm-none-eabi-gcc", "gcc", "g++", "make",
    )}
    versions = {}
    for tool in ("cmake", "verilator", "arm-none-eabi-gcc", "gcc", "g++"):
        versions[tool] = commands.run(f"version-{tool}", [tools[tool], "--version"], FIXTURE).splitlines()[0]
    versions["renode"] = commands.run("version-renode", [str(renode), "--version"], FIXTURE)
    expected = re.escape(lock["renode"]["version"])
    if not re.search(rf"(?<![\d.]){expected}(?![\d.])", versions["renode"]):
        raise RunFailure(f"Expected Renode {lock['renode']['version']}; got {versions['renode']}")
    helper_commit = commands.run("helper-revision", [tools["git"], "-C", str(args.rvi_root), "rev-parse", "HEAD"], FIXTURE)
    if helper_commit != lock["renode_verilator_integration"]["commit"]:
        raise RunFailure(f"Build helper revision mismatch: {helper_commit}")
    commands.run("helper-clean", [tools["git"], "-C", str(args.rvi_root), "diff", "--exit-code", "HEAD"], FIXTURE)
    if not (args.rvi_root / "cmake" / "configure-and-verilate.cmake").is_file():
        raise RunFailure("Build helper CMake entry point is missing")
    versions["python"] = sys.version
    versions["robot"] = commands.run("version-robot", [sys.executable, "-c", "import robot; print(robot.__version__)"], FIXTURE)
    return {
        "tools": tools, "versions": versions, "renode_test": str(renode_test),
        "tool_executables_sha256": {name: digest(Path(path)) for name, path in tools.items()},
        "renode_launcher_sha256": digest(renode),
        "helper_commit": helper_commit, "integration_sha256": source_identity(integration),
    }


# ---------------------------------------------------------------------------
# Feature 024 RV-T004: native qualification, package and trust candidate.
#
# Contracts: specs/024-rtl-verification-studio/contracts/verification-receipt.md,
# build-receipt.md, qualification-identities.md, rtl-source-identity.md,
# runtime-and-evidence.md and trust-record.md. Everything below uses only the
# Python standard library and fixed recipe constants; no receipt, XDL or
# caller field selects a command, compiler flag, test roster or path.
#
# Portable command records replace host prefixes with role placeholders that
# are data only (no reader expands or executes them): ${REPO} (repository
# root), ${BUILD} (selected build root), ${QUALIFICATION} (the qualification
# evidence directory), ${RENODE_ROOT}, ${RVI_ROOT}, ${PYTHON} (the qualifying
# interpreter as invoked) and ${TOOL:<name>} (the selected executable of the
# named receipt tool).
# ---------------------------------------------------------------------------

CONTRACT_REF = "urn:xverse:verification:m55-apb3-reference:v1"
FIXTURE_REL = "examples/rtl-cosim/m55-apb3"
PROVENANCE_REL = FIXTURE_REL + "/reference-provenance.json"
RTL_MEMBER = FIXTURE_REL + "/rtl/top.sv"
REFERENCE_REVISION = "70ca4217a417bd67c3a6d84a8010319c40812266"
HELPER_REVISION = "c9692ca32c8c160e0c268bd0f5207359cee1626d"
RENODE_VERSION = "1.17.0"
RENODE_ARCHIVE_SHA256 = "sha256:4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f"
RENODE_LINKS = [{"path": "plugins/SystemCModule/lib/socket-cpp",
                 "target": "../../IntegrationLibrary/libs/socket-cpp"}]
INTEGRATION_PREFIX = "plugins/IntegrationLibrary/"
COMPAT_ORIGINAL_SHA256 = "sha256:4ec89bb22cbcb85b000ea4635fa7bff2cc90f729d4a120dce9a7381a7e32f2e2"
COMPAT_OLD = b"channel->connect(receiverPort, senderPort, address);"
COMPAT_NEW = b"SocketConnectionArgs args{receiverPort, senderPort, address, 3000};\n    channel->connect(&args);"
COMPAT_PATCH_CONSTANTS = {
    "sourcePath": "plugins/IntegrationLibrary/src/renode_bus.cpp",
    "originalSha256": COMPAT_ORIGINAL_SHA256,
    "generatedPath": "compat/renode_bus.cpp",
    "reason": "Adapt the pinned Renode 1.17.0 socket connect call to SocketConnectionArgs in a build-local copy.",
}
ARTIFACTS = {  # receipt key -> (build-relative path, maximum bytes)
    "firmware": ("firmware.elf", 1024 * 1024),
    "model": ("libVtop.so", 16 * 1024 * 1024),
    "rtlTest": ("rtl_test", 16 * 1024 * 1024),
    "compatibilitySource": ("compat/renode_bus.cpp", 1024 * 1024),
}
TEMPLATE_SOURCES = {  # bundle member name -> fixture-relative source
    "capture.py.in": "capture/capture.py.in",
    "platform-no-irq.repl": "capture/platform-no-irq.repl",
    "platform.repl": "platform.repl",
    "run.resc.in": "capture/run.resc.in",
}
BUNDLE_ROLES = {
    "build-receipt.json": "build-receipt",
    "capture.py.in": "capture-template",
    "firmware.elf": "firmware",
    "libVtop.so": "native-model",
    "platform-no-irq.repl": "platform",
    "platform.repl": "platform",
    "reference-provenance.json": "source-provenance",
    "run.resc.in": "capture-template",
}
BUNDLE_MEMBER_LIMITS = {
    "firmware.elf": 1024 * 1024, "libVtop.so": 16 * 1024 * 1024,
}
TEXT_MEMBER_LIMIT = 1024 * 1024
BUNDLE_TOTAL_LIMIT = 32 * 1024 * 1024
RECEIPT_LIMIT = 256 * 1024
BUILD_RECEIPT_LIMIT = 1024 * 1024
PROVENANCE_LIMIT = 64 * 1024
READY_LIMIT = 4096
CAPTURE_LIMIT = 16384
STOP_LIMIT = 1024
COMMAND_LOG_LIMIT = 2 * 1024 * 1024
TOOL_NAMES = ("arm-none-eabi-gcc", "cmake", "ctest", "g++", "gcc", "git", "make", "python",
              "renode", "renode-test", "robot", "verilator")
CASE_IDS = ("poll-and-irq", "irq-disconnected")
REQUIRED_CASE_IDS = {
    "build": ["configure", "compile"],
    "rtl": ["reset_and_reserved_registers", "completion_latency_and_overflow",
            "busy_start_and_operand_snapshot", "interrupt_mask_and_acknowledge",
            "completion_wins_over_w1c", "reset_aborts_operation"],
    "runner": ["test_two_exact_tests_must_pass",
               "test_skipped_failed_missing_and_duplicate_tests_are_rejected",
               "test_invalid_xml_is_a_failure", "test_negative_platform_removes_exactly_the_expected_irq",
               "test_source_content_change_invalidates_identity", "test_nonzero_command_is_not_success",
               "test_timeout_is_recorded_and_process_is_stopped",
               "test_large_output_is_drained_but_log_is_bounded",
               "test_interrupt_stops_the_owned_child_before_returning",
               "test_cancellation_kills_descendant_that_ignores_term"],
    "robot": ["Firmware Should Verify Registers And Receive RTL Interrupt",
              "Disconnected RTL Interrupt Should Fail Firmware"],
    "direct-capture": ["test_positive_two_phase_and_stop", "test_negative_two_phase_and_stop",
                       "test_capture_rejects_malformed", "test_capture_rejects_stale_identity",
                       "test_capture_rejects_oversize", "test_unexpected_child_exit",
                       "test_owner_wait_watchdog"],
    "package-validator": ["test_changed_input_refused", "test_missing_receipt_refused",
                          "test_wrong_build_refused", "test_incomplete_checks_refused",
                          "test_dirty_source_refused", "test_receipt_digest_mismatch_refused",
                          "test_noncanonical_receipt_refused", "test_partial_publication_refused"],
    "trace": ["test_cap_below_header", "test_cap_below_dump", "test_exact_byte_boundary",
              "test_trace_write_failure", "test_cancel_before_close", "test_repeated_close",
              "test_trace_disabled_equivalence", "test_malformed_close_command"],
}
CHECK_ORDER_NONE = ("build", "rtl", "runner", "robot", "direct-capture", "package-validator")
CHECK_ORDER_VCD = CHECK_ORDER_NONE + ("trace",)
CHECK_COMMANDS = {
    "build": ["configure", "compile"], "rtl": ["rtl"], "runner": ["runner"], "robot": ["robot"],
    "direct-capture": ["direct-capture"], "package-validator": ["package-validator"], "trace": ["trace"],
}
TRACE_CAPABILITIES = ("none", "vcd")


def check_order(trace_capability: str) -> tuple[str, ...]:
    """The exact ordered check groups for a build's trace capability."""
    need(trace_capability in TRACE_CAPABILITIES, f"Unsupported traceCapability {trace_capability!r}")
    return CHECK_ORDER_VCD if trace_capability == "vcd" else CHECK_ORDER_NONE
RECIPE = {
    "schemaVersion": "xverse.native-qualification-recipe/1.0",
    "contractRef": CONTRACT_REF,
    "cpu": {"model": "cortex-m55", "endian": "little", "performanceMips": 100},
    "memory": {"rom": {"base": 0, "size": 65536}, "ram": {"base": 536870912, "size": 65536},
               "mailbox": {"base": 536870912, "size": 16}},
    "bus": {"kind": "apb3", "base": 1073741824, "size": 256, "dataBits": 32, "addressBits": 8,
            "alignment": 4, "waitStates": False, "errorResponse": False},
    "clock": {"ipHz": 1000000, "resetPolarity": "active-high", "assertedResetCycles": 1,
              "releasedResetCycles": 1},
    "irq": {"modelLine": 0, "nvicLine": 0},
    "phases": [
        {"phase": "after-run", "runForDecimalSeconds": "0.1", "requestedVirtualTimeNs": 100000000},
        {"phase": "after-settle", "runForDecimalSeconds": "0.01", "requestedVirtualTimeNs": 110000000},
    ],
    "reads": [
        {"name": "verdictWord", "address": 536870912}, {"name": "irqCount", "address": 536870916},
        {"name": "mailboxResult", "address": 536870920}, {"name": "stage", "address": 536870924},
        {"name": "ipStatus", "address": 1073741840}, {"name": "ipResult", "address": 1073741844},
        {"name": "pending", "address": 1073741848},
    ],
    "captureLifecycle": {"stopSchemaVersion": "xverse.hardware-stop/1.0", "pollIntervalMs": 10,
                         "ownerWatchdogSeconds": 30, "normalStopMaximumNs": "1000000000"},
    "trace": {"maxBytes": 8388608, "maxCycles": 110000, "signalSet": "reference-public-v1",
              "closeWhen": "vcd-after-second-snapshot-last-read", "closeAddress": 1073742076,
              "closeWidthBits": 32, "closeValue": 1482052675},
}
CASES = {
    "poll-and-irq": {"caseId": "poll-and-irq", "platformTemplate": "platform.repl", "irqConnected": True},
    "irq-disconnected": {"caseId": "irq-disconnected", "platformTemplate": "platform-no-irq.repl",
                         "irqConnected": False},
}
# Fixed functional oracle (design section 8), identical in both phases.
ORACLE = {
    "poll-and-irq": {"verdictWord": 0x600D600D, "irqCount": 1, "mailboxResult": 0x23456789, "stage": 8,
                     "ipStatus": 2, "ipResult": 0x23456789, "pending": 0},
    "irq-disconnected": {"verdictWord": 0xBAD00008, "irqCount": 0, "mailboxResult": 1, "stage": 6,
                         "ipStatus": 2, "ipResult": 0x23456789, "pending": 1},
}
RAW_FIELDS = ("verdictWord", "irqCount", "mailboxResult", "stage", "ipStatus", "ipResult", "pending")
PHASES = (("after-run", 100000000), ("after-settle", 110000000))
INPUT_KEYS = ("sourceRevision", "dirtyDiffDigest", "sourceFilesDigest", "toolIdentityDigest",
              "helperRevision", "integrationSourceDigest", "compatibilitySourceDigest",
              "renodeClosureDigest", "firmwareDigest", "modelDigest", "rtlTestDigest",
              "templateDigest", "traceCapability")
IDENTITY_KEYS = ("runId", "snapshotId", "captureNonce", "planDigest", "inputSemanticDigest",
                 "installationDigest", "firmwareDigest", "modelDigest")
STOP_FACT_KEYS = ("aliveAfterCapture", "stopMarkerPublished", "released", "exitCode", "escalated",
                  "receiptToExitNs")
# Fixed direct command shape (design section 7). Its environment is the
# closed child environment of runtime-and-evidence.md amendment A-001.
DIRECT_OPTIONS = ("--disable-xwt", "--plain", "-P", "-1", "--hide-log", "--hide-analyzers")
# A-001 table: the source constant, the per-mode name sets and the measured
# digest of the runtime library the apphost extracts into its private TMPDIR.
CHILD_ENVIRONMENT_CONSTANTS = {"DOTNET_EnableDiagnostics": "0"}
CHILD_ENVIRONMENT_NAMES = {
    "none": ["DOTNET_EnableDiagnostics", "HOME", "TMPDIR", "XVERSE_TRACE_MODE"],
    "vcd": ["DOTNET_EnableDiagnostics", "HOME", "TMPDIR", "XVERSE_TRACE_MODE", "XVERSE_TRACE_NONCE",
            "XVERSE_TRACE_RUN_ID"],
}
CHILD_ENVIRONMENT_PER_RUN = {
    "none": ["HOME", "TMPDIR", "XVERSE_TRACE_MODE"],
    "vcd": ["HOME", "TMPDIR", "XVERSE_TRACE_MODE", "XVERSE_TRACE_NONCE", "XVERSE_TRACE_RUN_ID"],
}
EXTRACTED_LIBRARY_SHA256 = "2e0950d917a7adf862c57907231caa53b28a39590d261c93fd966fb660a4d8ac"
# CLOCK_REALTIME_COARSE (Linux clock id 5) is the clock the kernel uses for
# file timestamps; CPython 3.13 does not export the named constant.
CLOCK_REALTIME_COARSE = getattr(time, "CLOCK_REALTIME_COARSE", 5)
TMP_WALK_ENTRY_LIMIT = 64
TMP_WALK_BYTE_LIMIT = 32 * 1024 * 1024
STARTUP_SECONDS = 10
WALL_SECONDS = 30
COOPERATIVE_STOP_NS = 1_000_000_000
CLEANUP_SECONDS = 5
POLL_SECONDS = 0.01
CONTEXT_ENV = "XVERSE_RTL_QUALIFICATION_CONTEXT"
UNITTEST_RESULT_SCHEMA = "xverse.rtl-unittest-result/1.0"
# Supplementary native recipe exercises retained outside the closed roster.
DIRECT_REGRESSION_CASES = ["test_stop_before_ready", "test_stop_during_run_for", "test_delayed_readiness",
                           "test_wall_timeout", "test_capture_control_races", "test_stale_markers_on_disk",
                           "test_final_marker_freshness", "test_inspection_fails_closed",
                           "test_child_environment_refuses_extra_entry", "test_child_environment_refuses_missing_entry",
                           "test_child_environment_refuses_wrong_value", "test_child_environment_refuses_wrong_mode",
                           "test_child_environment_refuses_wrong_home",
                           "test_child_environment_refuses_preexisting_child_env",
                           "test_child_environment_witness_mismatch", "test_child_environment_witness_unreadable",
                           "test_child_environment_shared_tmp_escape_detected",
                           "test_child_environment_post_create_failure_removes_directory",
                           "test_exec_environment_wait_honours_owner_intent", "test_shared_tmp_escape_ctime_comparison",
                           "test_child_environment_escape_check_unavailable", "test_child_tmp_walk_limits",
                           "test_child_environment_validator_order"]
# M2 bounded VCD trace (runtime-and-evidence.md "M2 native trace configuration
# and closure"); the adapter enforces these natively, the harness re-checks them.
TRACE_MAX_BYTES = 8388608
TRACE_MAX_CYCLES = 110000
TRACE_HALF_PERIOD_NS = 500
TRACE_STATUS_LIMIT = 4096
TRACE_SIGNALS = ("clk", "rst", "paddr", "psel", "penable", "pwrite", "pwdata", "prdata", "pready", "pslverr",
                 "irq", "operand_a", "operand_b", "operation_result", "result", "remaining", "done", "pending",
                 "irq_enable", "busy")
TRACE_SCOPES = ("TOP", "TOP.top")  # generated scope prefixes normalized for identity checking
TRACE_FILES = ("trace-status.json", "trace-status.json.tmp", "trace.vcd", "trace.vcd.tmp")
TRACE_STATUS_KEYS = ("schemaVersion", "runId", "captureNonce", "signalSet", "status", "reason", "sizeBytes",
                     "lastCycle", "lastObservedCycle", "clockDomain", "origin", "includesReset", "tickMeaning",
                     "vcdTimescale")
TRACE_CAPABILITY_MARKER = b"xverse-trace-capability:"
PORTABLE_TOKEN = re.compile(r"[A-Za-z0-9_./-]+")
DIGEST = re.compile(r"sha256:(?!0{64}$)[0-9a-f]{64}")
NONCE = re.compile(r"[0-9a-f]{32}")
REVISION = re.compile(r"[0-9a-f]{40}")
QUALIFICATION_ID = re.compile(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}")
COMMAND_ID = re.compile(r"[a-z][a-z0-9-]{0,63}")
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z")
FILE_PIN_PATH = re.compile(r"(?!/)(?!.*(?:^|/)\.\.?(?:/|$))[A-Za-z0-9_+.-]+(?:/[A-Za-z0-9_+.-]+)*")
BUILD_LIMITATIONS = [
    "Reference IP and firmware only; the user's IP/HAL has not been run and no Palladium equivalence is claimed.",
    "Native qualification identities are test-context identities; they carry no Studio snapshot, Maestro plan, execution permit or Argus admission.",
    "The direct Renode child ran with the closed child environment of runtime-and-evidence.md amendment A-001 (DOTNET_EnableDiagnostics=0, private HOME and TMPDIR, XVERSE_TRACE_MODE); no host environment was inherited.",
    "Robot XML was validated locally by qualify; this format carries no independent Robot XML digest.",
    "Trace capability is none; optional VCD tracing is the separate M2 recipe and is not qualified here.",
    "Renode archive identity is the pinned constant; this qualifier measured the extracted runtime closure, not the archive bytes.",
]


def utc_timestamp() -> str:
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def bytes_digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def object_digest(value: object) -> str:
    return bytes_digest(canonical(value))


def strict_loads(data: bytes, limit: int, what: str) -> object:
    """Parse bounded UTF-8 JSON, rejecting BOM, duplicates, floats and nonfinite values."""
    if len(data) > limit:
        raise RunFailure(f"{what} exceeds {limit} bytes")
    if data.startswith(b"\xef\xbb\xbf"):
        raise RunFailure(f"{what} has a byte-order mark")

    def pairs(items: list[tuple[str, object]]) -> dict:
        result: dict = {}
        for key, value in items:
            if key in result:
                raise RunFailure(f"{what} repeats key {key!r}")
            result[key] = value
        return result

    def reject_constant(name: str) -> object:
        raise RunFailure(f"{what} contains nonfinite {name}")

    def reject_float(text: str) -> object:
        raise RunFailure(f"{what} contains non-integer number {text}")

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=reject_constant, parse_float=reject_float)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RunFailure(f"{what} is not valid JSON: {error}") from error


def closed(value: object, keys: tuple | list | set, what: str) -> dict:
    if not isinstance(value, dict) or set(value) != set(keys):
        found = sorted(value) if isinstance(value, dict) else type(value).__name__
        raise RunFailure(f"{what} must have exactly {sorted(keys)}; found {found}")
    return value


def need(condition: bool, message: str) -> None:
    if not condition:
        raise RunFailure(message)


def is_int(value: object, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def is_digest(value: object) -> bool:
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def valid_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not TIMESTAMP.fullmatch(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError:
        return False
    return True


def valid_qualification_id(value: object) -> bool:
    if not isinstance(value, str) or not QUALIFICATION_ID.fullmatch(value):
        return False
    try:
        datetime.strptime(value[:16], "%Y%m%dT%H%M%SZ")
    except ValueError:
        return False
    return True


def new_qualification_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)


# -- bounded no-follow file access -------------------------------------------

def _open_parent(root: Path, parts: list[str]) -> int:
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in parts:
            need(part not in {"", ".", ".."}, f"Unsafe path component {part!r}")
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_beneath(root: Path, relative: str, limit: int) -> bytes:
    """Read one regular file below root without following any link component."""
    parts = relative.split("/")
    try:
        parent = _open_parent(root, parts[:-1])
        try:
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        finally:
            os.close(parent)
    except OSError as error:
        raise RunFailure(f"Cannot open {relative} as a regular no-follow file: {error.strerror}") from error
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode), f"{relative} is not a regular file")
        need(before.st_size <= limit, f"{relative} exceeds {limit} bytes")
        chunks = []
        remaining = limit + 1
        while remaining > 0:
            block = os.read(fd, min(1024 * 1024, remaining))
            if not block:
                break
            chunks.append(block)
            remaining -= len(block)
        data = b"".join(chunks)
        after = os.fstat(fd)
        need(len(data) == before.st_size and (before.st_ino, before.st_size, before.st_mtime_ns)
             == (after.st_ino, after.st_size, after.st_mtime_ns), f"{relative} changed while reading")
        return data
    finally:
        os.close(fd)


def file_pin(root: Path, relative: str, limit: int) -> dict:
    data = read_beneath(root, relative, limit)
    return {"sizeBytes": len(data), "sha256": bytes_digest(data)}


def hash_regular(path: Path, limit: int, expected: os.stat_result | None = None) -> tuple[int, str]:
    """Hash a regular file through a no-follow descriptor in bounded chunks."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode), f"{path} is not a regular file")
        need(before.st_size <= limit, f"{path} exceeds {limit} bytes")
        if expected is not None:
            need((before.st_dev, before.st_ino) == (expected.st_dev, expected.st_ino), f"{path} was replaced")
        hasher = hashlib.sha256()
        size = 0
        while block := os.read(fd, 1024 * 1024):
            size += len(block)
            need(size <= limit, f"{path} exceeds {limit} bytes")
            hasher.update(block)
        after = os.fstat(fd)
        need(size == before.st_size and (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
             f"{path} changed while hashing")
        return size, "sha256:" + hasher.hexdigest()
    finally:
        os.close(fd)


def rename_noreplace(source: Path, destination: Path) -> None:
    """Atomically publish source at destination, refusing any existing entry."""
    libc = ctypes.CDLL(None, use_errno=True)
    function = getattr(libc, "renameat2", None)
    need(function is not None, "renameat2 is unavailable; cannot publish without overwrite")
    if function(-100, os.fsencode(source), -100, os.fsencode(destination), 1) != 0:
        error = ctypes.get_errno()
        raise RunFailure(f"Cannot publish {destination.name}: {os.strerror(error)}")


def write_new_file(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o644)
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
        os.fsync(fd)
    finally:
        os.close(fd)


def fsync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish_file(path: Path, data: bytes) -> None:
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    write_new_file(temporary, data)
    try:
        rename_noreplace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    fsync_directory(path.parent)


# -- git and committed fixture source ------------------------------------------

class Git:
    def __init__(self, executable: str, repository: Path):
        self.executable = executable
        self.repository = repository

    def run(self, *arguments: str, data: bytes | None = None, check: bool = True) -> bytes:
        completed = subprocess.run(
            [self.executable, "-C", str(self.repository), *arguments], input=data,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120,
            env={**os.environ, "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0"},
        )
        if check and completed.returncode != 0:
            raise RunFailure(f"git {' '.join(arguments[:2])} failed: {completed.stderr.decode(errors='replace')[-500:]}")
        return completed.stdout

    def revision(self, name: str = "HEAD") -> str:
        value = self.run("rev-parse", "--verify", name + "^{commit}").decode().strip()
        need(REVISION.fullmatch(value) is not None, f"Unexpected revision {value!r}")
        return value

    def tree(self, revision: str, prefix: str) -> list[tuple[str, str, str]]:
        """Return (mode, object, path) for every entry below prefix at revision."""
        result = []
        for record in self.run("ls-tree", "-r", "-z", "--full-tree", revision, "--", prefix + "/").split(b"\0"):
            if not record:
                continue
            meta, path = record.split(b"\t", 1)
            mode, kind, obj = meta.decode().split()
            need(kind == "blob" and mode in {"100644", "100755"},
                 f"Tracked fixture entry {path.decode()!r} is not a regular file ({mode} {kind})")
            result.append((mode, obj, path.decode("ascii")))
        return result

    def blobs(self, objects: list[str]) -> dict[str, bytes]:
        output = self.run("cat-file", "--batch", data="".join(f"{obj}\n" for obj in objects).encode())
        result = {}
        position = 0
        for obj in objects:
            end = output.index(b"\n", position)
            header = output[position:end].decode().split()
            need(len(header) == 3 and header[0] == obj and header[1] == "blob", f"Unexpected git object {header}")
            size = int(header[2])
            result[obj] = output[end + 1:end + 1 + size]
            position = end + 2 + size
        return result

    def dirty_entries(self) -> list[str]:
        records = self.run("status", "--porcelain=v1", "-z", "--untracked-files=all").split(b"\0")
        return [record.decode(errors="replace") for record in records if record]

    def ignored_fixture_entries(self) -> list[str]:
        records = self.run("status", "--porcelain=v1", "-z", "--ignored=matching", "--untracked-files=all",
                           "--", FIXTURE_REL).split(b"\0")
        return [record[3:].decode(errors="replace") for record in records if record.startswith(b"!! ")]


def git_blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def committed_source_files(git: Git, revision: str, *, strict: bool = True) -> list[dict]:
    """Every tracked regular fixture file at revision, verified against current bytes."""
    entries = git.tree(revision, FIXTURE_REL)
    need(1 <= len(entries) <= 128, f"Fixture has {len(entries)} tracked files; expected 1-128")
    result = []
    total = 0
    for _mode, obj, path in entries:
        need(FILE_PIN_PATH.fullmatch(path) is not None and len(path) <= 240, f"Unsafe source path {path!r}")
        data = read_beneath(git.repository, path, 16 * 1024 * 1024)
        if strict:
            need(git_blob_id(data) == obj, f"Working file {path} differs from committed revision {revision}")
        total += len(data)
        result.append({"path": path, "sizeBytes": len(data), "sha256": bytes_digest(data)})
    need(total <= 64 * 1024 * 1024, "Fixture source exceeds 64 MiB")
    return sorted(result, key=lambda item: item["path"])


def require_clean_source(git: Git) -> None:
    dirty = git.dirty_entries()
    need(not dirty, f"Source is dirty ({len(dirty)} entries, e.g. {dirty[:3]}); commit first")
    # Interpreter caches are refused too: a matching cached module would be
    # executed instead of the committed source.
    ignored = git.ignored_fixture_entries()
    need(not ignored, f"Ignored files inside the fixture could be build/test inputs: {ignored[:5]}")


def rtl_source_digest(source_files: list[dict]) -> str:
    members = [item for item in source_files if item["path"].startswith(FIXTURE_REL + "/rtl/")]
    need([item["path"] for item in members] == [RTL_MEMBER], f"RTL closure must be exactly {RTL_MEMBER}")
    return bytes_digest(canonical([[RTL_MEMBER, members[0]["sha256"]]]))


def validate_provenance(data: bytes, source_files: list[dict], containing: str, git: Git | None) -> dict:
    """Check the committed source statement under rtl-source-identity.md section 2."""
    value = closed(strict_loads(data, PROVENANCE_LIMIT, "reference-provenance.json"),
                   ("schemaVersion", "referenceRevision", "successorRevision", "dirtyDiffDigest", "files",
                    "limitations"), "reference-provenance.json")
    need(value["schemaVersion"] == "xverse.rtl-source-provenance/1.0", "Unsupported provenance version")
    need(value["referenceRevision"] == REFERENCE_REVISION, "Provenance referenceRevision is not 70ca421")
    successor = value["successorRevision"]
    need(successor is None or (isinstance(successor, str) and REVISION.fullmatch(successor) is not None
                               and successor not in {REFERENCE_REVISION, containing}),
         "Provenance successorRevision must be null or a distinct earlier clean commit")
    need(value["dirtyDiffDigest"] is None, "Provenance dirtyDiffDigest must be null")
    limitations = value["limitations"]
    need(isinstance(limitations, list) and len(limitations) <= 16 and all(
        isinstance(item, str) and 0 < len(item) <= 256 for item in limitations), "Invalid provenance limitations")
    origin = successor or REFERENCE_REVISION
    files = value["files"]
    need(isinstance(files, list) and 1 <= len(files) <= 127, "Provenance files must have 1-127 entries")
    for item in files:
        closed(item, ("path", "sizeBytes", "sha256", "sourceRevision"), "provenance file entry")
        need(isinstance(item["path"], str) and FILE_PIN_PATH.fullmatch(item["path"]) is not None
             and is_int(item["sizeBytes"], 0, 16 * 1024 * 1024) and is_digest(item["sha256"])
             and item["sourceRevision"] == origin, f"Invalid provenance entry {item.get('path')!r}")
    paths = [item["path"] for item in files]
    need(paths == sorted(set(paths)), "Provenance files are not sorted and unique")
    projection = [{key: item[key] for key in ("path", "sizeBytes", "sha256")} for item in files]
    expected = [item for item in source_files if item["path"] != PROVENANCE_REL]
    need(projection == expected, "Provenance inventory differs from the build source inventory")
    need(rtl_source_digest(projection) == rtl_source_digest(source_files), "RTL closure disagreement")
    if git is not None:
        entries = [entry for entry in git.tree(origin, FIXTURE_REL) if entry[2] != PROVENANCE_REL]
        blobs = git.blobs([obj for _mode, obj, _path in entries])
        historical = sorted(({"path": path, "sizeBytes": len(blobs[obj]), "sha256": bytes_digest(blobs[obj])}
                             for _mode, obj, path in entries), key=lambda item: item["path"])
        need(historical == projection, f"Provenance inventory differs from origin commit {origin}")
        if successor is not None:
            # A successor must be an earlier commit of this history. The null
            # form names the external 70ca421 reference, which need not be an
            # ancestor; its exact tree and bytes were compared above.
            ancestor = subprocess.run([git.executable, "-C", str(git.repository), "merge-base", "--is-ancestor",
                                       origin, containing], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            need(ancestor.returncode == 0, f"Provenance origin {origin} is not an ancestor of {containing}")
    return value


# -- runtime closure, helper and tools ---------------------------------------

def renode_closure(root: Path, *, strict: bool = True) -> dict:
    """Enumerate every regular file and the single admitted link of the runtime.

    Interpreter caches are never archive members: strict (qualifying) use
    refuses them; a non-qualifying local test context merely omits them.
    """
    files = []
    links = []
    total = 0
    root_fd_stat = os.stat(root)
    need(stat.S_ISDIR(root_fd_stat.st_mode), f"Renode root {root} is not a directory")
    for directory, directories, names in os.walk(root, followlinks=False):
        base = Path(directory)
        for name in sorted(directories + names):
            path = base / name
            relative = path.relative_to(root).as_posix()
            info = os.lstat(path)
            if stat.S_ISLNK(info.st_mode):
                target = os.readlink(path)
                need({"path": relative, "target": target} in RENODE_LINKS,
                     f"Unexpected runtime link {relative} -> {target}")
                need(os.path.isdir(path) and os.path.realpath(path).startswith(os.path.realpath(root) + "/"),
                     f"Runtime link {relative} escapes the runtime root")
                links.append({"path": relative, "target": target})
                if name in directories:
                    directories.remove(name)
                continue
            if not strict and (name == "__pycache__" or name.endswith((".pyc", ".pyo"))):
                if name in directories:
                    directories.remove(name)
                continue
            if stat.S_ISDIR(info.st_mode):
                need(name != "__pycache__", f"Runtime root contains interpreter cache {relative}; "
                     "mutable caches are not archive members (remove it or select a clean extraction)")
                continue
            need(stat.S_ISREG(info.st_mode), f"Runtime entry {relative} is not a regular file")
            need(not name.endswith((".pyc", ".pyo")), f"Runtime root contains interpreter cache {relative}")
            need(info.st_nlink == 1, f"Runtime file {relative} has hard-link aliases")
            need(FILE_PIN_PATH.fullmatch(relative) is not None and len(relative) <= 240,
                 f"Unsupported runtime path {relative!r}")
            need(not (relative.startswith(INTEGRATION_PREFIX) and info.st_size > 4096
                      and info.st_blocks * 512 < info.st_size), f"IntegrationLibrary file {relative} is sparse")
            size, value = hash_regular(path, 256 * 1024 * 1024, info)
            total += size
            files.append({"path": relative, "sizeBytes": size, "sha256": value})
    need(1 <= len(files) <= 4096 and total <= 1024 * 1024 * 1024, "Runtime closure exceeds its bounds")
    need(links == RENODE_LINKS, f"Runtime links {links} differ from the admitted declaration")
    files.sort(key=lambda item: item["path"])
    return {"files": files, "links": links}


def check_pins(entries: object, what: str, *, maximum_entries: int, file_limit: int, total_limit: int) -> None:
    """Closed {path,sizeBytes,sha256} FilePin entries, sorted/unique, with conjunctive bounds."""
    need(isinstance(entries, list) and 1 <= len(entries) <= maximum_entries, f"{what} has an invalid entry count")
    total = 0
    for item in entries:
        closed(item, ("path", "sizeBytes", "sha256"), f"{what} entry")
        need(isinstance(item["path"], str) and len(item["path"]) <= 240 and FILE_PIN_PATH.fullmatch(item["path"])
             and is_int(item["sizeBytes"], 0, file_limit) and is_digest(item["sha256"]),
             f"{what} entry {item.get('path')!r} is malformed or out of bounds")
        total += item["sizeBytes"]
    paths = [item["path"] for item in entries]
    need(paths == sorted(set(paths)), f"{what} is not sorted and unique")
    need(total <= total_limit, f"{what} exceeds its aggregate byte bound")


def check_integration_bounds(files: list[dict]) -> None:
    check_pins(files, "IntegrationLibrary source manifest", maximum_entries=1024, file_limit=16 * 1024 * 1024,
               total_limit=64 * 1024 * 1024)
    need(len(canonical({"schemaVersion": "xverse.integration-library-source/1.0", "root": "plugins/IntegrationLibrary",
                        "files": files})) <= 262144, "IntegrationLibrary source manifest exceeds 256 KiB")


def integration_manifest(closure: dict) -> dict:
    files = [{"path": item["path"][len(INTEGRATION_PREFIX):], "sizeBytes": item["sizeBytes"],
              "sha256": item["sha256"]} for item in closure["files"] if item["path"].startswith(INTEGRATION_PREFIX)]
    check_integration_bounds(files)
    need(all(not link["path"].startswith(INTEGRATION_PREFIX) for link in closure["links"]),
         "A runtime link lies inside IntegrationLibrary")
    return {"schemaVersion": "xverse.integration-library-source/1.0", "root": "plugins/IntegrationLibrary",
            "files": sorted(files, key=lambda item: item["path"])}


def compatibility_bytes(original: bytes) -> bytes:
    need(bytes_digest(original) == COMPAT_ORIGINAL_SHA256, "Unrecognized IntegrationLibrary renode_bus.cpp")
    need(original.count(COMPAT_OLD) == 1, "Compatibility call must occur exactly once")
    return original.replace(COMPAT_OLD, COMPAT_NEW)


class ToolSelection:
    """Resolve each recipe executable once, then measure its bytes and version."""

    def __init__(self, renode_root: Path, *, strict: bool = True):
        self.renode_root = renode_root
        self.strict = strict
        self.invoke: dict[str, str] = {}
        self.resolved: dict[str, str] = {}
        for name in ("arm-none-eabi-gcc", "cmake", "ctest", "g++", "gcc", "git", "make", "verilator"):
            found = shutil.which(name)
            need(found is not None, f"Missing {name}; add the pinned prerequisite to PATH")
            self.resolved[name] = os.path.realpath(found)
            self.invoke[name] = self.resolved[name]
        # The interpreter is invoked as selected (a venv entry point needs its
        # own path); its executable identity is the resolved regular file.
        self.invoke["python"] = sys.executable
        self.resolved["python"] = os.path.realpath(sys.executable)
        python3 = shutil.which("python3")
        if strict:
            need(python3 is not None and os.path.abspath(python3) == os.path.abspath(sys.executable),
                 "renode-test runs 'python3' from PATH; run this qualifier with that same interpreter")
        self.invoke["robot"] = sys.executable
        self.resolved["robot"] = self.resolved["python"]
        for name, relative in (("renode", "renode"), ("renode-test", "renode-test")):
            path = renode_root / relative
            need(path.is_file() and not path.is_symlink() and os.access(path, os.X_OK), f"Missing executable {path}")
            self.invoke[name] = str(path)
            self.resolved[name] = str(path)
        self.versions = self.observe_versions()

    def _first_line(self, argv: list[str]) -> str:
        completed = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, timeout=60)
        lines = [line.strip() for line in completed.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
        need(completed.returncode == 0 and lines, f"Cannot observe version of {Path(argv[0]).name}")
        return lines[0][:512]

    def observe_versions(self) -> dict[str, str]:
        versions = {name: self._first_line([self.invoke[name], "--version"])
                    for name in ("arm-none-eabi-gcc", "cmake", "ctest", "g++", "gcc", "git", "make", "verilator")}
        completed = subprocess.run([self.invoke["renode"], "--version"], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        text = "; ".join(line.strip() for line in completed.stdout.decode("utf-8", "replace").splitlines()
                         if line.strip())[:512]
        need(completed.returncode == 0 and re.search(r"(?<![\d.])1\.17\.0(?![\d.])", text) is not None,
             f"Expected Renode 1.17.0; observed {text!r}")
        versions["renode"] = text
        versions["renode-test"] = text  # shipped script of the same portable root
        versions["python"] = " ".join(sys.version.split())[:512]
        robot = subprocess.run([sys.executable, "-c", "import robot; print(robot.__version__)"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
        robot_version = robot.stdout.decode().strip()
        if self.strict:
            need(robot.returncode == 0 and robot_version, "Robot Framework is not importable by this interpreter")
        versions["robot"] = robot_version or "unavailable-in-non-qualifying-test-context"
        for name, value in versions.items():
            need(re.search(r"(?:^|[\s=:(\[])/", value) is None, f"{name} version string contains a host path")
        return versions

    def records(self, *, reobserve: bool = False) -> list[dict]:
        if reobserve:
            need(self.observe_versions() == self.versions, "A selected tool version changed")
            for name in ("arm-none-eabi-gcc", "cmake", "ctest", "g++", "gcc", "git", "make", "verilator"):
                need(os.path.realpath(shutil.which(name) or "") == self.resolved[name], f"{name} selection changed")
        result = []
        for name in TOOL_NAMES:
            _size, value = hash_regular(Path(self.resolved[name]), 512 * 1024 * 1024)
            result.append({"name": name, "version": self.versions[name], "executableSha256": value})
        return result


def check_helper(git_executable: str, rvi_root: Path) -> str:
    helper = Git(git_executable, rvi_root)
    revision = helper.revision()
    need(revision == HELPER_REVISION, f"Build helper revision mismatch: {revision}")
    need(not helper.dirty_entries(), "Build helper worktree or index is not clean")
    need((rvi_root / "cmake" / "configure-and-verilate.cmake").is_file(), "Build helper CMake entry point missing")
    return revision


# -- complete measured inputs -------------------------------------------------

class Measurement:
    """All facts behind verification.inputs and the outer build receipt."""

    def __init__(self, *, repo: Path, build_dir: Path, renode_root: Path, rvi_root: Path,
                 tools: ToolSelection, strict: bool = True, artifacts: bool = True):
        git = Git(tools.invoke["git"], repo)
        self.source_revision = git.revision()
        if strict:
            require_clean_source(git)
        self.source_files = committed_source_files(git, self.source_revision, strict=strict)
        by_path = {item["path"]: item for item in self.source_files}
        self.rtl_source_digest = rtl_source_digest(self.source_files)
        self.provenance_bytes = None
        if strict:
            need(PROVENANCE_REL in by_path, f"{PROVENANCE_REL} is not committed")
            self.provenance_bytes = read_beneath(repo, PROVENANCE_REL, PROVENANCE_LIMIT)
            validate_provenance(self.provenance_bytes, self.source_files, self.source_revision, git)
        self.templates = {}
        self.template_bytes = {}
        for name, relative in sorted(TEMPLATE_SOURCES.items()):
            path = f"{FIXTURE_REL}/{relative}"
            need(path in by_path or not strict, f"Template source {path} is not tracked")
            data = read_beneath(repo, path, TEXT_MEMBER_LIMIT)
            pin = {"sizeBytes": len(data), "sha256": bytes_digest(data)}
            need(len(data) >= 1 and (path not in by_path or pin == {key: by_path[path][key] for key in pin}),
                 f"Template {path} changed")
            self.templates[name] = pin
            self.template_bytes[name] = data
        need(self.template_bytes["platform-no-irq.repl"].decode()
             == disconnect_irq(self.template_bytes["platform.repl"].decode()),
             "capture/platform-no-irq.repl is not exactly platform.repl without the IRQ0 mapping")
        self.tools = tools.records(reobserve=False)
        self.helper_revision = check_helper(tools.invoke["git"], rvi_root)
        self.closure = renode_closure(renode_root, strict=strict)
        self.integration = integration_manifest(self.closure)
        original = read_beneath(renode_root, COMPAT_PATCH_CONSTANTS["sourcePath"], 1024 * 1024)
        self.compatibility_expected = compatibility_bytes(original)
        self.artifacts = {}
        self.trace_capability = None
        if artifacts:
            for key, (relative, limit) in ARTIFACTS.items():
                data = read_beneath(build_dir, relative, limit)
                need(len(data) >= 1, f"Build artifact {relative} is empty")
                self.artifacts[key] = {"path": relative, "sizeBytes": len(data), "sha256": bytes_digest(data)}
                if key == "model":
                    self.trace_capability = model_trace_capability(data)
            need(bytes_digest(self.compatibility_expected) == self.artifacts["compatibilitySource"]["sha256"]
                 and len(self.compatibility_expected) == self.artifacts["compatibilitySource"]["sizeBytes"],
                 "Generated compatibility source differs from the exact recorded transformation")

    @property
    def inputs(self) -> dict:
        return {
            "sourceRevision": self.source_revision,
            "dirtyDiffDigest": None,
            "sourceFilesDigest": object_digest(self.source_files),
            "toolIdentityDigest": object_digest(self.tools),
            "helperRevision": self.helper_revision,
            "integrationSourceDigest": object_digest(self.integration),
            "compatibilitySourceDigest": self.artifacts["compatibilitySource"]["sha256"],
            "renodeClosureDigest": object_digest(self.closure),
            "firmwareDigest": self.artifacts["firmware"]["sha256"],
            "modelDigest": self.artifacts["model"]["sha256"],
            "rtlTestDigest": self.artifacts["rtlTest"]["sha256"],
            "templateDigest": object_digest(self.templates),
            "traceCapability": self.trace_capability,
        }


def model_trace_capability(data: bytes) -> str:
    """The trace capability compiled into the actual model bytes (renode_adapter.cpp marker)."""
    found = re.findall(re.escape(TRACE_CAPABILITY_MARKER) + rb"(none|vcd)\0", data)
    need(len(found) == 1 and data.count(TRACE_CAPABILITY_MARKER) == 1,
         "The native model does not carry exactly one trace capability marker")
    return found[0].decode("ascii")


# -- native qualification identities and markers ------------------------------

def derive_identities(inputs: dict, qualification_id: str, case_id: str, nonce: str) -> dict:
    """Exact preimages of qualification-identities.md section 4."""
    closed(inputs, INPUT_KEYS, "verification.inputs")
    need(case_id in CASES and NONCE.fullmatch(nonce) is not None, "Invalid direct case or nonce")
    installation = object_digest({"schemaVersion": "xverse.native-qualification-installation/1.0",
                                  "inputs": inputs})
    semantic = object_digest({"schemaVersion": "xverse.native-qualification-input/1.0",
                              "installationDigest": installation, "recipe": RECIPE, "case": CASES[case_id],
                              "traceMode": inputs["traceCapability"]})
    plan = object_digest({"schemaVersion": "xverse.native-qualification-plan/1.0", "inputSemanticDigest": semantic,
                          "qualificationId": qualification_id, "captureNonce": nonce})
    run_id = "nq-run-" + hashlib.sha256(canonical({
        "schemaVersion": "xverse.native-qualification-run/1.0", "qualificationId": qualification_id,
        "caseId": case_id, "captureNonce": nonce, "planDigest": plan})).hexdigest()
    snapshot_id = "nq-snapshot-" + hashlib.sha256(canonical({
        "schemaVersion": "xverse.native-qualification-snapshot/1.0", "runId": run_id,
        "planDigest": plan})).hexdigest()
    return {"runId": run_id, "snapshotId": snapshot_id, "captureNonce": nonce, "planDigest": plan,
            "inputSemanticDigest": semantic, "installationDigest": installation,
            "firmwareDigest": inputs["firmwareDigest"], "modelDigest": inputs["modelDigest"]}


def expected_ready(identity: dict) -> dict:
    return {"schemaVersion": "xverse.hardware-ready/1.0", **{key: identity[key] for key in IDENTITY_KEYS}}


def expected_capture(identity: dict, case_id: str) -> dict:
    return {"schemaVersion": "xverse.hardware-capture/1.0", **{key: identity[key] for key in IDENTITY_KEYS},
            "contractRef": CONTRACT_REF, "caseId": case_id,
            "snapshots": [{"phase": phase, "requestedVirtualTimeNs": requested, "raw": dict(ORACLE[case_id])}
                          for phase, requested in PHASES]}


def stop_marker(identity: dict) -> bytes:
    return canonical({"schemaVersion": "xverse.hardware-stop/1.0", "runId": identity["runId"],
                      "captureNonce": identity["captureNonce"]})


def _coded(code: str, function, *arguments):
    """Run a structural check, prefixing an uncoded refusal with its reason code."""
    try:
        return function(*arguments)
    except RunFailure as error:
        if re.match(r"RTL_[A-Z_]+:", str(error)):
            raise
        raise RunFailure(f"{code}: {error}") from error


def validate_ready(data: bytes, identity: dict) -> dict:
    need(1 <= len(data) <= READY_LIMIT, "RTL_READY_INVALID: ready marker size out of bounds")
    value = _coded("RTL_READY_INVALID", lambda: closed(strict_loads(data, READY_LIMIT, "ready.json"),
                                                       ("schemaVersion",) + IDENTITY_KEYS, "ready.json"))
    need(value == expected_ready(identity), "RTL_RESULT_IDENTITY_MISMATCH: ready marker identity differs")
    return value


def parse_capture(data: bytes) -> dict:
    """Closed capture.schema.json structure, without any oracle decision."""
    return _coded("RTL_RESULT_INVALID", _parse_capture, data)


def _parse_capture(data: bytes) -> dict:
    need(1 <= len(data) <= CAPTURE_LIMIT, "RTL_RESULT_INVALID: capture size out of bounds")
    value = closed(strict_loads(data, CAPTURE_LIMIT, "capture.json"),
                   ("schemaVersion",) + IDENTITY_KEYS + ("contractRef", "caseId", "snapshots"), "capture.json")
    need(value["schemaVersion"] == "xverse.hardware-capture/1.0" and value["contractRef"] == CONTRACT_REF
         and value["caseId"] in CASES, "RTL_RESULT_INVALID: unsupported capture version, contract or case")
    for key in ("runId", "snapshotId"):
        need(isinstance(value[key], str) and len(value[key]) <= 128
             and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value[key]) is not None, f"RTL_RESULT_INVALID: {key}")
    need(isinstance(value["captureNonce"], str) and NONCE.fullmatch(value["captureNonce"]) is not None,
         "RTL_RESULT_INVALID: captureNonce")
    for key in ("planDigest", "inputSemanticDigest", "installationDigest", "firmwareDigest", "modelDigest"):
        need(isinstance(value[key], str) and re.fullmatch(r"sha256:[0-9a-f]{64}", value[key]) is not None,
             f"RTL_RESULT_INVALID: {key}")
    snapshots = value["snapshots"]
    need(isinstance(snapshots, list) and len(snapshots) == 2, "RTL_RESULT_INVALID: exactly two snapshots required")
    for snapshot, (phase, requested) in zip(snapshots, PHASES):
        closed(snapshot, ("phase", "requestedVirtualTimeNs", "raw"), "capture snapshot")
        need(snapshot["phase"] == phase and type(snapshot["requestedVirtualTimeNs"]) is int
             and snapshot["requestedVirtualTimeNs"] == requested, "RTL_RESULT_INVALID: snapshot phase order")
        raw = closed(snapshot["raw"], RAW_FIELDS, "capture raw words")
        need(all(is_int(raw[name], 0, 0xFFFFFFFF) for name in RAW_FIELDS), "RTL_RESULT_INVALID: raw word")
    return value


def validate_capture(data: bytes, identity: dict, case_id: str) -> dict:
    value = parse_capture(data)
    need({key: value[key] for key in IDENTITY_KEYS} == {key: identity[key] for key in IDENTITY_KEYS}
         and value["caseId"] == case_id, "RTL_RESULT_IDENTITY_MISMATCH: capture identity differs")
    for snapshot in value["snapshots"]:
        need(snapshot["raw"] == ORACLE[case_id],
             f"RTL_OBSERVATION_MISMATCH: {snapshot['phase']} observed {snapshot['raw']}")
    return value


def validate_stop_facts(value: object) -> dict:
    facts = closed(value, STOP_FACT_KEYS, "direct stop facts")
    need(facts["aliveAfterCapture"] is True and facts["stopMarkerPublished"] is True and facts["released"] is True
         and type(facts["exitCode"]) is int and facts["exitCode"] == 0 and facts["escalated"] is False,
         "Direct case was not a normal cooperative stop")
    elapsed = facts["receiptToExitNs"]
    need(isinstance(elapsed, str) and re.fullmatch(r"0|[1-9][0-9]{0,9}", elapsed) is not None
         and int(elapsed) <= COOPERATIVE_STOP_NS, "Cooperative stop exceeded one second or is malformed")
    return facts


def render_template(template: bytes, values: dict[str, str]) -> bytes:
    """Substitute exactly the declared tokens with grammar-checked values."""
    text = template.decode("ascii")
    found = set(re.findall(r"%%([A-Z_]+)%%", text))
    need(found == set(values), f"Template tokens {sorted(found)} differ from {sorted(values)}")
    for name, value in values.items():
        if name.endswith(("_PATH", "_DIRECTORY")):
            # Private staging paths: absolute, ASCII alphanumeric/_/-/./ only.
            valid = (PORTABLE_TOKEN.fullmatch(value) is not None and value.startswith("/")
                     and not {"", ".", ".."} & set(value[1:].split("/")))
        else:
            # Typed identifiers and digests generated by the trusted harness.
            valid = re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value) is not None
        need(valid, f"Value for {name} is incompatible with the fixed script grammar")
        text = text.replace(f"%%{name}%%", value)
    return text.encode("ascii")


def generated_script_digest(capture_bytes: bytes, run_bytes: bytes) -> str:
    return object_digest({"schemaVersion": "xverse.rtl-generated-scripts/1.0", "files": [
        {"path": "capture.py", "sizeBytes": len(capture_bytes), "sha256": bytes_digest(capture_bytes)},
        {"path": "run.resc", "sizeBytes": len(run_bytes), "sha256": bytes_digest(run_bytes)}]})


# -- direct no-listener Renode harness ----------------------------------------

class InspectionUnavailable(RunFailure):
    """A /proc fact needed for the direct-child/no-listener property is unreadable."""


def inspect_direct_process(pid: int) -> dict:
    """Report spawned children and listening/bound sockets of the direct child.

    Fails closed: an unreadable children list, descriptor table or socket
    table raises InspectionUnavailable rather than reporting an empty set.
    A process that has already exited raises ProcessLookupError.
    """
    if not os.path.exists(f"/proc/{pid}"):
        raise ProcessLookupError(pid)
    children = []
    try:
        for task in os.listdir(f"/proc/{pid}/task"):
            try:
                children.extend(int(item) for item in Path(f"/proc/{pid}/task/{task}/children").read_text().split())
            except FileNotFoundError:
                if os.path.exists(f"/proc/{pid}/task/{task}"):
                    raise
                # That thread exited after the listing; it has no children list.
        descriptors = os.listdir(f"/proc/{pid}/fd")
    except FileNotFoundError:
        if not os.path.exists(f"/proc/{pid}"):
            raise ProcessLookupError(pid) from None
        raise InspectionUnavailable(f"Cannot read the task/descriptor tables of {pid}") from None
    except OSError as error:
        raise InspectionUnavailable(f"Cannot inspect {pid}: {error.strerror}") from error
    inodes = set()
    for fd in descriptors:
        try:
            target = os.readlink(f"/proc/{pid}/fd/{fd}")
        except FileNotFoundError:
            continue  # descriptor closed between listing and reading
        except OSError as error:
            raise InspectionUnavailable(f"Cannot read descriptor {fd} of {pid}: {error.strerror}") from error
        if target.startswith("socket:["):
            inodes.add(target[8:-1])
    listeners = []
    if inodes:
        for table in ("tcp", "tcp6", "udp", "udp6", "raw", "raw6", "unix"):
            try:
                lines = Path(f"/proc/{pid}/net/{table}").read_text().splitlines()[1:]
            except OSError as error:
                raise InspectionUnavailable(f"Cannot read /proc/{pid}/net/{table}: {error.strerror}") from error
            for line in lines:
                fields = line.split()
                if table == "unix":
                    if len(fields) >= 7 and fields[6] in inodes and int(fields[3], 16) & 0x10000:
                        listeners.append({"table": table, "inode": fields[6]})
                elif len(fields) >= 10 and fields[9] in inodes:
                    if table.startswith("tcp") and fields[3] != "0A":
                        continue
                    listeners.append({"table": table, "inode": fields[9], "local": fields[1]})
    return {"childPids": sorted(children), "socketCount": len(inodes), "listeners": listeners}


def own_children() -> list[int]:
    """Children of this harness process (all threads), after reaping."""
    result = []
    for task in os.listdir("/proc/self/task"):
        result.extend(int(item) for item in Path(f"/proc/self/task/{task}/children").read_text().split())
    return sorted(result)


def become_subreaper() -> bool:
    """Re-parent any orphaned descendant of the direct child to this harness.

    Returns the previous child-subreaper state so the caller can restore it.
    """
    libc = ctypes.CDLL(None, use_errno=True)
    previous = ctypes.c_int(0)
    need(libc.prctl(37, ctypes.byref(previous), 0, 0, 0) == 0, "PR_GET_CHILD_SUBREAPER failed")
    need(libc.prctl(36, 1, 0, 0, 0) == 0, "PR_SET_CHILD_SUBREAPER failed")  # PR_SET_CHILD_SUBREAPER
    return previous.value != 0


def restore_subreaper(previous: bool) -> None:
    """Restore the child-subreaper state saved by become_subreaper()."""
    if not previous:
        ctypes.CDLL(None, use_errno=True).prctl(36, 0, 0, 0, 0)


class DirectOwner:
    """First-wins terminal intent, selected under a short lock.

    This models the single owner boundary of the fixed protocol: whichever of
    normal completion, a user control or a harness timeout is selected first
    keeps its reason; later selections are refused and cannot replace it.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reason: str | None = None
        self.selected_ns: int | None = None
        self.refused: list[str] = []

    def select(self, reason: str) -> bool:
        with self._lock:
            if self.reason is not None:
                self.refused.append(reason)
                return False
            self.reason = reason
            self.selected_ns = time.monotonic_ns()
            return True


class DirectCaseResult:
    def __init__(self) -> None:
        self.failure: str | None = None
        self.ready_bytes: bytes | None = None
        self.capture_bytes: bytes | None = None
        self.capture: dict | None = None
        self.stop: dict | None = None
        self.stop_reason: str | None = None
        self.cleanup: str | None = None
        self.intent_to_release_ns: int | None = None
        self.inspections: list[dict] = []
        self.inspection_errors: list[str] = []
        self.orphans: list[int] = []
        self.ready_before_capture = False
        self.markers_fresh = False
        self.exit_code: int | None = None
        self.exited_without_stop = False
        self.launch_to_exit_ns: int | None = None
        self.generated_script_digest: str | None = None
        self.refused_intents: list[str] = []
        self.child_environment: dict | None = None
        self.trace: dict | None = None
        self.ready_to_capture_ns: int | None = None  # marker mtime interval (RunFor wall throughput)
        self.refusal_detail: str | None = None  # pre-launch refusal cause (not retained)

    def fail(self, code: str) -> None:
        if self.failure is None:
            self.failure = code

    @property
    def clean(self) -> bool:
        return (not self.inspection_errors and not self.orphans and all(
            not item["childPids"] and not item["listeners"] and item["socketCount"] == 0
            for item in self.inspections))

    def summary(self) -> dict:
        return {"failure": self.failure, "stopReason": self.stop_reason, "cleanup": self.cleanup,
                "refusedIntents": self.refused_intents,
                "intentToReleaseNs": None if self.intent_to_release_ns is None else str(self.intent_to_release_ns),
                "inspections": self.inspections, "inspectionErrors": self.inspection_errors, "orphans": self.orphans,
                "readyBeforeCapture": self.ready_before_capture, "markersFresh": self.markers_fresh,
                "exitCode": self.exit_code, "exitedWithoutStop": self.exited_without_stop,
                "launchToExitNs": None if self.launch_to_exit_ns is None else str(self.launch_to_exit_ns),
                "stop": self.stop, "generatedScriptDigest": self.generated_script_digest,
                "command": ["${RENODE_ROOT}/renode", *DIRECT_OPTIONS, "run.resc"],
                "childEnvironment": self.child_environment, "trace": self.trace,
                "readyToCaptureNs": None if self.ready_to_capture_ns is None else str(self.ready_to_capture_ns)}


def copy_verified(source_root: Path, relative: str, destination: Path, expected: str, limit: int) -> None:
    data = read_beneath(source_root, relative, limit)
    need(bytes_digest(data) == expected, f"{relative} differs from the measured digest")
    write_new_file(destination, data)


# -- closed child environment (runtime-and-evidence.md, amendment A-001) ---------

def _child_environment_table(child_env: Path, trace_mode: str, run_id: object, nonce: object) -> dict:
    """The A-001 table for these arguments, without any check (shared by builder and validator)."""
    environment = {"DOTNET_EnableDiagnostics": CHILD_ENVIRONMENT_CONSTANTS["DOTNET_EnableDiagnostics"],
                   "HOME": str(child_env / "home"), "TMPDIR": str(child_env / "tmp"),
                   "XVERSE_TRACE_MODE": trace_mode}
    if trace_mode == "vcd":
        environment["XVERSE_TRACE_NONCE"] = nonce
        environment["XVERSE_TRACE_RUN_ID"] = run_id
    return {name: environment[name] for name in sorted(environment)}


def _valid_trace_tokens(run_id: object, nonce: object) -> bool:
    return (isinstance(run_id, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", run_id) is not None
            and isinstance(nonce, str) and NONCE.fullmatch(nonce) is not None)


def closed_child_environment(child_env: Path, trace_mode: str, run_id: str | None,
                             nonce: str | None) -> dict[str, str]:
    """The complete replacement environment of the direct apphost child, in name order."""
    need(trace_mode in CHILD_ENVIRONMENT_NAMES, f"RTL_INSTALLATION_CHANGED: unsupported trace mode {trace_mode!r}")
    if trace_mode == "vcd":
        need(_valid_trace_tokens(run_id, nonce), "RTL_INSTALLATION_CHANGED: invalid trace run ID or nonce")
    need(child_env.is_absolute(), "RTL_ARTIFACT_UNAVAILABLE: child environment directory must be absolute")
    return _child_environment_table(child_env, trace_mode, run_id, nonce)


def _private_directory_ok(path: Path, *, empty: bool) -> bool:
    try:
        info = os.lstat(path)
    except OSError:
        return False
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        return False
    return not empty or not os.listdir(path)


def verify_closed_child_environment(environment: dict[str, str], child_env: Path, trace_mode: str,
                                    run_id: str | None, nonce: str | None) -> None:
    """Refuse anything but the exact table, then check the private directory rules.

    Order (A-001): run ID/nonce grammar in vcd, then exact dict equality with
    the table built from the validator's own arguments (no check of that
    build can raise first), and only then the directory rules, including
    that <child-env> is absolute.
    """
    need(trace_mode in CHILD_ENVIRONMENT_NAMES, f"RTL_INSTALLATION_CHANGED: unsupported trace mode {trace_mode!r}")
    if trace_mode == "vcd":
        need(_valid_trace_tokens(run_id, nonce), "RTL_INSTALLATION_CHANGED: invalid trace run ID or nonce")
    expected = _child_environment_table(child_env, trace_mode, run_id, nonce)
    need(dict(environment) == expected, "RTL_INSTALLATION_CHANGED: child environment differs from the A-001 table")
    need(child_env.is_absolute(), "RTL_ARTIFACT_UNAVAILABLE: child environment directory must be absolute")
    entries = sorted(os.listdir(child_env)) if _private_directory_ok(child_env, empty=False) else None
    need(entries == ["home", "tmp"] and _private_directory_ok(Path(environment["HOME"]), empty=True)
         and _private_directory_ok(Path(environment["TMPDIR"]), empty=True),
         "RTL_ARTIFACT_UNAVAILABLE: child environment directories violate the private directory rules")


def _create_private_directory(path: Path) -> None:
    os.mkdir(path, 0o700)  # fails if the path exists


def _secure_private_directory(path: Path) -> None:
    os.chmod(path, 0o700)
    need(_private_directory_ok(path, empty=True), f"RTL_ARTIFACT_UNAVAILABLE: {path.name} is not a private directory")


def _make_private_directory(path: Path) -> None:
    _create_private_directory(path)
    _secure_private_directory(path)


def ensure_child_env_parent(build_dir: Path) -> Path:
    """<build-dir>/child-env: created by the directory rule if absent, else checked."""
    parent = build_dir.resolve() / "child-env"
    if not os.path.lexists(parent):
        _make_private_directory(parent)
    need(_private_directory_ok(parent, empty=False),
         "RTL_ARTIFACT_UNAVAILABLE: <build-dir>/child-env must be a mode-0700 directory owned by the current user")
    return parent


def observe_child_tmp(tmp: Path) -> dict:
    """Bounded, name-free record of the regular files left under the private TMPDIR.

    At most TMP_WALK_ENTRY_LIMIT entries are visited and at most
    TMP_WALK_BYTE_LIMIT file bytes hashed; meeting one more entry, or a file
    that would exceed the byte limit, or any read error sets tmpTruncated.
    Directory listings are consumed lazily, so no listing is read beyond the
    entry limit plus one; the output is sorted afterwards, so no listing order
    is needed.
    """
    files: list[dict] = []
    other = 0
    visited = 0
    total = 0
    truncated = False
    stack = [tmp]
    try:
        while stack and not truncated:
            directory = stack.pop()
            with os.scandir(directory) as entries:
                for entry in entries:
                    if visited >= TMP_WALK_ENTRY_LIMIT:
                        truncated = True
                        break
                    visited += 1
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        stack.append(Path(entry.path))
                    elif stat.S_ISREG(info.st_mode):
                        if total + info.st_size > TMP_WALK_BYTE_LIMIT:
                            truncated = True
                            break
                        size, value = hash_regular(Path(entry.path), TMP_WALK_BYTE_LIMIT, info)
                        total += size
                        files.append({"sizeBytes": size, "sha256": value.split(":", 1)[1]})
                    else:
                        other += 1
    except (OSError, RunFailure):
        truncated = True
    files.sort(key=lambda item: (item["sha256"], item["sizeBytes"]))
    matches = None if truncated else sum(item["sha256"] == EXTRACTED_LIBRARY_SHA256 for item in files) == 1
    return {"tmpFiles": files, "tmpOther": other, "tmpTruncated": truncated, "extractedLibraryMatchesMeasured": matches}


def child_environment_record(trace_mode: str, witness: str) -> dict:
    return {"mode": trace_mode, "names": list(CHILD_ENVIRONMENT_NAMES[trace_mode]),
            "constants": dict(CHILD_ENVIRONMENT_CONSTANTS), "perRun": list(CHILD_ENVIRONMENT_PER_RUN[trace_mode]),
            "witness": witness, "tmpFiles": [], "tmpOther": 0, "tmpTruncated": False,
            "extractedLibraryMatchesMeasured": None, "sharedTmpEscape": None}


def wait_for_exec_environment(pid: int, process: subprocess.Popen, timeout_seconds: float = 1.0,
                              owner: "DirectOwner | None" = None) -> None:
    """Wait (bounded) until the kernel has published the new image's environment area.

    Popen returns when the close-on-exec error pipe closes, which happens inside
    execve before env_start/env_end (fields 50/51 of /proc/<pid>/stat) are set;
    a read in that window returns zero bytes for a live child (measured: 341 of
    400 immediate reads for /bin/sleep). This wait precedes the single witness
    read; it never reads the environment itself and never decides the witness.
    It also ends as soon as an owner terminal intent has been selected, so a
    user stop in this window is not delayed by it.
    """
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline and process.poll() is None:
        if owner is not None and owner.reason is not None:
            return
        try:
            fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            env_start, env_end = int(fields[47]), int(fields[48])
        except (OSError, IndexError, ValueError):
            return
        if env_start and env_end > env_start:
            return
        time.sleep(0.0005)


def shared_tmp_escape(pid: int, launch_coarse_ns: int, lstat: Callable[[str], os.stat_result] = os.lstat
                      ) -> bool | None:
    """Did the child write /tmp/renode-<pid> after launch? None when that cannot be observed.

    An entry whose change time is not earlier than the coarse-clock launch
    sample is attributed to this child; an older entry (for example a stale
    directory of the standalone Robot recipe with a reused pid) is not.
    """
    try:
        return lstat(f"/tmp/renode-{pid}").st_ctime_ns >= launch_coarse_ns
    except FileNotFoundError:
        return False
    except OSError:
        return None


def environ_error_message(error: OSError) -> str:
    """Fixed, pid- and path-free inspection error for an unreadable child environment."""
    name = errno.errorcode.get(error.errno, type(error).__name__) if error.errno is not None else type(error).__name__
    return f"child environment unreadable: {name}"


def read_proc_environ(pid: int) -> bytes:
    with open(f"/proc/{pid}/environ", "rb") as stream:
        return stream.read()


def parse_environ(data: bytes) -> dict[str, str] | None:
    """NUL-separated entries split at the first '='; None for a malformed or duplicate entry."""
    entries = data.split(b"\0")
    if entries and entries[-1] == b"":
        entries.pop()
    result: dict[str, str] = {}
    for entry in entries:
        if b"=" not in entry:
            return None
        name, value = entry.split(b"=", 1)
        key = name.decode("utf-8", "surrogateescape")
        if key in result:
            return None
        result[key] = value.decode("utf-8", "surrogateescape")
    return result


# -- M2 bounded VCD trace: harness re-check of native outputs ----------------

_DECIMAL = re.compile(r"0|[1-9][0-9]{0,19}")


def validate_trace_status(data: bytes, identity: dict) -> dict:
    """Closed native trace-status.json, bound to this run's runId and captureNonce."""
    value = closed(strict_loads(data, TRACE_STATUS_LIMIT, "trace-status.json"), TRACE_STATUS_KEYS,
                   "trace-status.json")
    need(value["schemaVersion"] == "xverse.hardware-trace/1.0" and value["signalSet"] == "reference-public-v1",
         "trace status version or signal set differs")
    need(value["runId"] == identity["runId"] and value["captureNonce"] == identity["captureNonce"],
         "trace status identity differs from this run")
    need(value["clockDomain"] == "rtl-reference-rising-edges" and value["origin"] == "before-first-reset-tick"
         and value["includesReset"] is True and value["tickMeaning"] == "completed-rising-edge",
         "trace status clock constants differ")
    need(value["status"] in ("complete", "partial", "unavailable"), "trace status value unknown")
    need(value["reason"] is None or value["reason"] in ("byte-cap", "cycle-cap", "io-error", "missing-signals",
                                                        "close-incomplete"), "trace status reason unknown")
    need(is_int(value["sizeBytes"], 0, TRACE_MAX_BYTES), "trace status sizeBytes out of bounds")
    for key in ("lastCycle", "lastObservedCycle"):
        need(value[key] is None or (isinstance(value[key], str) and _DECIMAL.fullmatch(value[key]) is not None),
             f"trace status {key} is not a decimal string or null")
    need(value["vcdTimescale"] in (None, "1ns"), "trace status timescale differs")
    need((value["status"] == "complete") == (value["reason"] is None), "trace status reason/status disagree")
    if value["status"] == "partial":
        need(value["reason"] in ("byte-cap", "cycle-cap", "io-error"), "partial trace has an invalid reason")
    if value["status"] != "unavailable":
        need(value["lastCycle"] is not None and value["lastObservedCycle"] is not None
             and int(value["lastCycle"]) <= int(value["lastObservedCycle"]), "trace status cycles inconsistent")
    if value["status"] == "complete":
        need(value["lastCycle"] == value["lastObservedCycle"], "a complete trace must cover every observed cycle")
    return value


def analyze_vcd(data: bytes) -> dict:
    """Signals, timescale and sample timestamps of a native VCD, with no sample inferred."""
    text = data.decode("ascii")
    marker = "$enddefinitions $end\n"
    if marker not in text:
        return {"header": False, "leaves": [], "missing": list(TRACE_SIGNALS), "unexpected": [], "timescale": None,
                "samples": 0, "lastTimestamp": None, "contiguous": True, "complete": data == b""}
    head, body = text.split(marker, 1)
    scopes: list[str] = []
    leaves: set[str] = set()
    unexpected: set[str] = set()
    timescale = None
    for line in head.splitlines():
        fields = line.split()
        if fields[:1] == ["$timescale"] and len(fields) == 3 and fields[2] == "$end":
            timescale = fields[1]
        elif fields[:2] == ["$scope", "module"] and len(fields) == 4:
            scopes.append(fields[2])
        elif fields[:2] == ["$upscope", "$end"]:
            scopes.pop()
        elif fields[:1] == ["$var"]:
            name = fields[4] if len(fields) >= 6 else ""
            scope = ".".join(scopes)
            if scope in TRACE_SCOPES and name in TRACE_SIGNALS:
                leaves.add(name)
            else:
                unexpected.add(f"{scope}.{name}")
    stamps = [int(line[1:]) for line in body.splitlines() if line.startswith("#")]
    contiguous = stamps == [index * TRACE_HALF_PERIOD_NS for index in range(len(stamps))]
    return {"header": True, "leaves": sorted(leaves), "missing": [name for name in TRACE_SIGNALS if name not in leaves],
            "unexpected": sorted(unexpected), "timescale": timescale, "samples": len(stamps),
            "lastTimestamp": stamps[-1] if stamps else None, "contiguous": contiguous,
            "complete": text.endswith("\n")}


def observe_trace_outputs(work_dir: Path, identity: dict, trace_mode: str, *,
                          max_cycles: int = TRACE_MAX_CYCLES) -> dict:
    """Backend-style classification of a run's trace outputs after release.

    Mode none must leave no trace file. In vcd only the final published
    status and waveform are read; a missing status (for example a stop before
    the sideband close) or any integrity failure is unavailable, and
    unfinalized temporary bytes are never trusted.
    """
    present = [name for name in TRACE_FILES if os.path.lexists(work_dir / name)]
    record = {"mode": trace_mode, "status": "disabled" if trace_mode == "none" else "unavailable", "reason": None,
              "filesPresent": present, "statusFile": None, "native": None, "waveform": None, "vcd": None,
              "detail": None}
    if trace_mode == "none":
        return record
    if "trace-status.json" not in present:
        record["reason"] = "missing-status"
        return record
    try:
        status_bytes = read_beneath(work_dir, "trace-status.json", TRACE_STATUS_LIMIT)
        record["statusFile"] = {"sizeBytes": len(status_bytes), "sha256": bytes_digest(status_bytes)}
        native = validate_trace_status(status_bytes, identity)
        record["native"] = native
        data = b""
        if "trace.vcd" in present:
            data = read_beneath(work_dir, "trace.vcd", TRACE_MAX_BYTES)
            record["waveform"] = {"sizeBytes": len(data), "sha256": bytes_digest(data)}
        need(len(data) == native["sizeBytes"], "trace.vcd size differs from its status")
        need("trace.vcd" in present or native["status"] == "unavailable", "published trace.vcd is missing")
        analysis = analyze_vcd(data)
        record["vcd"] = analysis
        need(analysis["complete"], "trace.vcd ends inside a sample")
        need(not analysis["unexpected"], f"unexpected trace signals {analysis['unexpected'][:4]}")
        need((analysis["timescale"] if analysis["header"] else None) == native["vcdTimescale"],
             "trace timescale differs from its status")
        need(analysis["contiguous"], "trace samples are not one per 500 ns clock transition from 0")
        if native["status"] != "unavailable":
            need(analysis["header"] and not analysis["missing"] and analysis["samples"] >= 1,
                 "an admissible trace lacks its header, a requested signal or a sample")
            cycles = (analysis["lastTimestamp"] // TRACE_HALF_PERIOD_NS + 1) // 2
            need(str(cycles) == native["lastCycle"], "trace lastCycle differs from its last sample")
            need(native["reason"] != "cycle-cap" or cycles == max_cycles, "cycle-cap trace ends at another cycle")
            need(analysis["lastTimestamp"] <= 2 * max_cycles * TRACE_HALF_PERIOD_NS, "trace exceeds the cycle cap")
        else:
            need(native["lastCycle"] is None and analysis["samples"] == 0, "unavailable trace carries samples")
    except (RunFailure, UnicodeDecodeError, ValueError, IndexError) as error:
        record.update(status="unavailable", reason="integrity-invalid", detail=str(error)[:256])
        return record
    record["status"] = native["status"]
    record["reason"] = native["reason"]
    return record


# Failure code recorded for each non-completion terminal reason.
INTENT_FAILURES = {"user-stop": "RTL_CANCELLED", "user-cancel": "RTL_CANCELLED",
                   "startup-timeout": "RTL_STARTUP_TIMEOUT", "wall-timeout": "RTL_WALL_TIMEOUT",
                   "result-invalid": "RTL_RESULT_INVALID", "ownership-unknown": "RTL_CLEANUP_UNKNOWN"}


def run_direct_case(**options) -> "DirectCaseResult":
    """Launch the fixed direct apphost once (see _run_direct_case).

    The harness is child subreaper only for the duration of one case; the
    previous state is restored afterwards, so orphans of unrelated later work
    in the same process are not re-parented to it.
    """
    previous = become_subreaper()
    try:
        return _run_direct_case(**options)
    finally:
        restore_subreaper(previous)


def _run_direct_case(*, renode_root: Path, build_dir: Path, case_id: str, identity: dict, work_dir: Path,
                    templates: dict[str, bytes], publish_stop: bool = True, after_capture=None,
                    owner: DirectOwner | None = None, preseed: dict[str, bytes] | None = None,
                    startup_seconds: float = STARTUP_SECONDS, wall_seconds: float = WALL_SECONDS,
                    watchdog_wait_seconds: float = 45.0, trace_mode: str = "none",
                    environment_override: Callable[[dict[str, str]], dict[str, str]] | None = None,
                    environ_reader: Callable[[int], bytes] | None = None) -> DirectCaseResult:
    """Launch the fixed direct apphost once and observe ready/capture/stop.

    The process is the only child: no Robot, shell, monitor port or helper.
    Observations come solely from the in-process script's original files.
    ``owner`` lets a caller select a user control concurrently; ``preseed``
    and the shortened deadlines exist only for the native regression
    exercises of stale markers, delayed readiness and timeouts.
    ``environment_override`` and ``environ_reader`` are test seams for the
    closed child environment refusal and witness exercises; qualify never
    passes them. ``trace_mode`` selects the A-001 table and the optional
    bounded VCD trace (vcd); the HAL capture path is identical in both modes.
    """
    need(trace_mode in TRACE_CAPABILITIES, f"Unsupported trace mode {trace_mode!r}")
    result = DirectCaseResult()
    owner = owner or DirectOwner()
    need(not own_children(), "The harness already has child processes; cannot attribute descendants")
    work_dir.mkdir()
    staging = work_dir / "staging"
    staging.mkdir()
    platform_name = CASES[case_id]["platformTemplate"]
    write_new_file(staging / platform_name, templates[platform_name])
    copy_verified(build_dir, "firmware.elf", staging / "firmware.elf", identity["firmwareDigest"], 1024 * 1024)
    copy_verified(build_dir, "libVtop.so", staging / "libVtop.so", identity["modelDigest"], 16 * 1024 * 1024)
    capture_script = render_template(templates["capture.py.in"], {
        "OUTPUT_DIRECTORY": str(work_dir), "CASE_ID": case_id, "RUN_ID": identity["runId"],
        "SNAPSHOT_ID": identity["snapshotId"], "CAPTURE_NONCE": identity["captureNonce"],
        "PLAN_DIGEST": identity["planDigest"], "INPUT_SEMANTIC_DIGEST": identity["inputSemanticDigest"],
        "INSTALLATION_DIGEST": identity["installationDigest"], "FIRMWARE_DIGEST": identity["firmwareDigest"],
        "MODEL_DIGEST": identity["modelDigest"]})
    run_script = render_template(templates["run.resc.in"], {
        "PLATFORM_PATH": str(staging / platform_name), "MODEL_PATH": str(staging / "libVtop.so"),
        "FIRMWARE_PATH": str(staging / "firmware.elf"), "CAPTURE_SCRIPT_PATH": str(work_dir / "capture.py")})
    write_new_file(work_dir / "capture.py", capture_script)
    write_new_file(work_dir / "run.resc", run_script)
    result.generated_script_digest = generated_script_digest(capture_script, run_script)
    for name, data in (preseed or {}).items():
        need(name in {"ready.json", "capture.json", "stop.json"}, f"Unsupported preseeded marker {name}")
        write_new_file(work_dir / name, data)
    argv = [str(renode_root / "renode"), *DIRECT_OPTIONS, str(work_dir / "run.resc")]
    trace_run_id, trace_nonce = ((identity["runId"], identity["captureNonce"]) if trace_mode == "vcd"
                                 else (None, None))
    result.child_environment = child_environment_record(trace_mode, "unread")
    child_env = build_dir.resolve() / "child-env" / identity["runId"]
    created_child_env = False
    try:
        ensure_child_env_parent(build_dir)
        _create_private_directory(child_env)
        created_child_env = True  # set before any later check can refuse
        _secure_private_directory(child_env)
        _make_private_directory(child_env / "home")
        _make_private_directory(child_env / "tmp")
        environment = closed_child_environment(child_env, trace_mode, trace_run_id, trace_nonce)
        if environment_override is not None:
            environment = environment_override(dict(environment))
        verify_closed_child_environment(environment, child_env, trace_mode, trace_run_id, trace_nonce)
        log = (work_dir / "renode-output.log").open("wb")
        launch_wall_ns = time.time_ns()
        launch_coarse_ns = time.clock_gettime_ns(CLOCK_REALTIME_COARSE)
        started = time.monotonic_ns()
        try:
            process = subprocess.Popen(argv, cwd=work_dir, stdin=subprocess.DEVNULL, stdout=log,
                                       stderr=subprocess.STDOUT, env=environment, start_new_session=True,
                                       close_fds=True)
        finally:
            log.close()
    except Exception as error:  # nothing is running: record, remove what this call created, return
        coded = re.match(r"(RTL_[A-Z_]+):", str(error)) if isinstance(error, RunFailure) else None
        result.fail(coded.group(1) if coded else "RTL_ARTIFACT_UNAVAILABLE")
        result.refusal_detail = f"{type(error).__name__}: {error}"
        if created_child_env:
            shutil.rmtree(child_env, ignore_errors=True)
        return result

    def sample() -> None:
        try:
            result.inspections.append(inspect_direct_process(process.pid))
        except ProcessLookupError:
            pass
        except InspectionUnavailable as error:
            if process.poll() is None:
                result.inspection_errors.append(str(error))
                result.fail("RTL_INSPECTION_UNAVAILABLE")

    def exited_at() -> int | None:
        return time.monotonic_ns() if process.poll() is not None else None

    def cleanup(origin_ns: int, *, marker: bool = True) -> None:
        """Owner cleanup: stop marker, <=1 s cooperative exit, then SIGTERM, 5 s total."""
        deadline_ns = origin_ns + CLEANUP_SECONDS * 10 ** 9
        published = None
        if marker and process.poll() is None:
            stop_path = work_dir / "stop.json"
            if os.path.lexists(stop_path):
                # Only this owner may write the marker; a pre-existing file is
                # stale foreign state and is replaced, never trusted.
                os.unlink(stop_path)
            publish_file(stop_path, stop_marker(identity))
            published = time.monotonic_ns()
        cooperative_end = min(deadline_ns, (published or time.monotonic_ns()) + COOPERATIVE_STOP_NS)
        exited = exited_at()
        while exited is None and time.monotonic_ns() < cooperative_end:
            time.sleep(POLL_SECONDS)
            exited = exited_at()
        escalated = False
        if exited is None:
            escalated = True
            process.terminate()  # the original direct handle only; no group or name signal
            remaining = max(0.0, (deadline_ns - time.monotonic_ns()) / 1e9)
            try:
                process.wait(timeout=remaining)
                exited = time.monotonic_ns()
            except subprocess.TimeoutExpired:
                pass
        result.exit_code = process.returncode
        result.cleanup = "released" if exited is not None else "unknown"
        result.intent_to_release_ns = None if exited is None else exited - origin_ns
        result.launch_to_exit_ns = None if exited is None else exited - started
        result.stop = {"aliveAfterCapture": result.stop.get("aliveAfterCapture", False) if result.stop else False,
                       "stopMarkerPublished": published is not None, "released": exited is not None,
                       "exitCode": process.returncode, "escalated": escalated,
                       "receiptToExitNs": (str(exited - published) if exited is not None and published is not None
                                           else None)}
        if exited is None:
            result.fail("RTL_CLEANUP_UNKNOWN")

    def terminate_for(reason: str) -> DirectCaseResult:
        if owner.reason is None:
            owner.select(reason)  # a concurrently selected earlier intent keeps its reason
        result.stop_reason = owner.reason
        result.fail(INTENT_FAILURES.get(owner.reason, "RTL_CLEANUP_UNKNOWN"))
        cleanup(owner.selected_ns)
        return result

    def wait_for(name: str, deadline: float) -> str:
        """Return 'present', 'exited', 'intent' or 'deadline'; sample every poll."""
        while True:
            if owner.reason is not None:
                return "intent"
            if (work_dir / name).exists():
                return "present"
            if process.poll() is not None:
                return "present" if (work_dir / name).exists() else "exited"
            if time.monotonic() >= deadline:
                return "deadline"
            sample()
            time.sleep(POLL_SECONDS)

    try:
        # The startup budget runs from the successful Popen, so the bounded
        # witness wait below is inside it (A1I-03).
        launch = started / 1e9
        # Witness: one read of the launched environment, then a liveness poll.
        read_error = None
        wait_for_exec_environment(process.pid, process, owner=owner)
        try:
            observed = (environ_reader or read_proc_environ)(process.pid)
        except OSError as error:
            observed, read_error = None, error
        if process.poll() is None and (read_error is not None or observed):
            if read_error is not None:
                result.inspection_errors.append(environ_error_message(read_error))
                result.fail("RTL_INSPECTION_UNAVAILABLE")
                return terminate_for("result-invalid")
            if parse_environ(observed) == environment:
                result.child_environment["witness"] = "matched"
            else:
                result.child_environment["witness"] = "mismatched"
                result.fail("RTL_INSTALLATION_CHANGED")
                return terminate_for("result-invalid")
        state = wait_for("ready.json", launch + startup_seconds)
        if state == "intent":
            return terminate_for(owner.reason)
        if state == "deadline":
            return terminate_for("startup-timeout")
        if state == "exited":
            result.stop_reason = "unexpected-exit"
            result.fail("RTL_READY_MISSING")
            return result
        result.ready_bytes = read_beneath(work_dir, "ready.json", READY_LIMIT)
        try:
            validate_ready(result.ready_bytes, identity)
        except RunFailure as error:
            result.fail(str(error).split(":", 1)[0])
            return terminate_for("result-invalid")
        sample()
        if process.poll() is not None:
            result.stop_reason = "unexpected-exit"
            result.fail("RTL_PROCESS_EXITED_UNEXPECTEDLY")
            return result
        state = wait_for("capture.json", min(launch + wall_seconds, time.monotonic() + wall_seconds))
        if state == "intent":
            return terminate_for(owner.reason)
        if state == "deadline":
            return terminate_for("wall-timeout")
        if state == "exited":
            result.stop_reason = "unexpected-exit"
            result.fail("RTL_RESULT_MISSING")
            return result
        result.capture_bytes = read_beneath(work_dir, "capture.json", CAPTURE_LIMIT)
        ready_time = os.stat(work_dir / "ready.json").st_mtime_ns
        capture_time = os.stat(work_dir / "capture.json").st_mtime_ns
        # Both markers may already exist at first look; ordering and
        # freshness come from their original timestamps.
        result.ready_before_capture = ready_time < capture_time
        result.ready_to_capture_ns = capture_time - ready_time
        result.markers_fresh = ready_time >= launch_wall_ns and capture_time >= launch_wall_ns
        if not result.ready_before_capture or not result.markers_fresh:
            result.fail("RTL_READY_INVALID")
        try:
            result.capture = validate_capture(result.capture_bytes, identity, case_id)
        except RunFailure as error:
            result.fail(str(error).split(":", 1)[0])
        if after_capture is not None:
            after_capture(process)
        sample()
        alive = process.poll() is None
        if not alive:
            if owner.reason is None:
                result.stop_reason = "unexpected-exit"
                result.fail("RTL_PROCESS_EXITED_UNEXPECTEDLY")
            return result
        if not result.clean:
            result.fail("RTL_DIRECT_CHILD_OR_LISTENER")
        if not publish_stop:
            deadline = time.monotonic() + watchdog_wait_seconds
            while process.poll() is None and time.monotonic() < deadline:
                time.sleep(POLL_SECONDS)
            if process.poll() is not None:
                result.exit_code = process.returncode
                result.exited_without_stop = True
                result.launch_to_exit_ns = time.monotonic_ns() - started
            result.stop_reason = "unexpected-exit" if result.exited_without_stop else None
            result.fail("RTL_PROCESS_EXITED_UNEXPECTEDLY" if result.exited_without_stop else "RTL_WALL_TIMEOUT")
            return result
        result.stop = {"aliveAfterCapture": True}
        if owner.select("completed"):
            result.stop_reason = "completed"
            if result.failure is not None:
                # A complete but invalid observation still releases normally.
                pass
        else:
            result.stop_reason = owner.reason
            result.fail(INTENT_FAILURES.get(owner.reason, "RTL_CLEANUP_UNKNOWN"))
        cleanup(owner.selected_ns)
        if result.stop_reason == "completed" and (result.stop["escalated"] or result.cleanup != "released"
                                                  or result.exit_code != 0):
            result.fail("RTL_CLEANUP_FAILED" if result.cleanup == "released" else "RTL_CLEANUP_UNKNOWN")
        return result
    finally:
        result.refused_intents = list(owner.refused)
        if process.poll() is None:
            # Harness-only safety net after a recorded failure; never part of
            # a qualifying normal stop.
            result.fail("RTL_CLEANUP_UNKNOWN")
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=3)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=3)
        process.wait()
        if result.exit_code is None and result.exited_without_stop:
            result.exit_code = process.returncode
        # With the harness as subreaper, any descendant that outlived the
        # direct child is now our child and is reported here.
        result.orphans = own_children()
        if result.orphans:
            result.fail("RTL_DIRECT_CHILD_OR_LISTENER")
            for pid in result.orphans:
                try:
                    os.kill(pid, signal.SIGKILL)
                    os.waitpid(pid, 0)
                except (ProcessLookupError, ChildProcessError):
                    pass
        # Closed child environment: TMPDIR record, shared-/tmp escape check,
        # then removal of <child-env> (never following symlinks).
        result.child_environment.update(observe_child_tmp(child_env / "tmp"))
        escaped = shared_tmp_escape(process.pid, launch_coarse_ns)
        result.child_environment["sharedTmpEscape"] = escaped
        if escaped is None:
            # Unobservable after reaping (A1I-05): recorded, never assumed absent.
            result.inspection_errors.append("shared temporary escape check unavailable")
            result.fail("RTL_INSPECTION_UNAVAILABLE")
        elif escaped:
            result.fail("RTL_INSTALLATION_CHANGED")
        try:
            shutil.rmtree(child_env)
        except OSError:
            result.fail("RTL_CLEANUP_FAILED")
        # Optional trace outputs are classified only after the child is
        # released; they never change the HAL capture or its failure code.
        result.trace = observe_trace_outputs(work_dir, identity, trace_mode)
        (work_dir / "harness-observations.json").write_bytes(canonical(result.summary()) + b"\n")


# -- structured unittest results ----------------------------------------------

def unittest_main(module: object, argv: list[str] | None = None) -> int:
    """Run a fixture test module; optionally write exact per-test outcomes."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--result-json", type=Path)
    parser.add_argument("--test-class", help="run only this TestCase class of the module")
    parser.add_argument("--qualification-context", type=Path)
    options = parser.parse_args(argv)
    if options.qualification_context is not None:
        os.environ[CONTEXT_ENV] = str(options.qualification_context)
    outcomes: dict[str, str] = {}
    order: list[str] = []

    class Recording(unittest.TextTestResult):
        def _set(self, test: unittest.TestCase, outcome: str) -> None:
            # A recorded non-pass outcome (for example a failed subtest) is
            # never upgraded by a later success callback of the same test.
            name = test.id().rsplit(".", 1)[-1]
            if name not in outcomes:
                order.append(name)
                outcomes[name] = outcome
            elif outcomes[name] == "pass":
                outcomes[name] = outcome

        def addSuccess(self, test):
            super().addSuccess(test)
            self._set(test, "pass")

        def addFailure(self, test, err):
            super().addFailure(test, err)
            self._set(test, "fail")

        def addError(self, test, err):
            super().addError(test, err)
            self._set(test, "error")

        def addSkip(self, test, reason):
            super().addSkip(test, reason)
            self._set(test, "skip")

        def addExpectedFailure(self, test, err):
            super().addExpectedFailure(test, err)
            self._set(test, "fail")

        def addUnexpectedSuccess(self, test):
            super().addUnexpectedSuccess(test)
            self._set(test, "fail")

        def addSubTest(self, test, subtest, err):
            super().addSubTest(test, subtest, err)
            if err is not None:
                self._set(test, "fail")

    if options.test_class is not None:
        selected = getattr(module, options.test_class, None)
        need(isinstance(selected, type) and issubclass(selected, unittest.TestCase),
             f"Unknown test class {options.test_class}")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(selected)
    else:
        suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=Recording).run(suite)
    if options.result_json is not None:
        report = {"schemaVersion": UNITTEST_RESULT_SCHEMA,
                  "tests": [{"name": name, "outcome": outcomes[name]} for name in order]}
        write_new_file(options.result_json, canonical(report))
    return 0 if result.wasSuccessful() and not result.skipped else 1


def check_unittest_result(path: Path, roster: list[str]) -> None:
    value = closed(strict_loads(path.read_bytes(), 1024 * 1024, path.name), ("schemaVersion", "tests"), path.name)
    need(value["schemaVersion"] == UNITTEST_RESULT_SCHEMA, f"{path.name}: unsupported result version")
    tests = value["tests"]
    need(isinstance(tests, list), f"{path.name}: tests must be a list")
    names = []
    for item in tests:
        closed(item, ("name", "outcome"), "unittest outcome")
        need(item["outcome"] == "pass", f"{path.name}: {item['name']} is {item['outcome']}")
        names.append(item["name"])
    need(len(names) == len(set(names)) and sorted(names) == sorted(roster),
         f"{path.name}: executed tests {names} differ from the fixed roster")


def check_ctest_junit(path: Path, executable_source: bytes) -> None:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise RunFailure(f"Invalid CTest JUnit XML: {error}") from error
    cases = root.findall(".//testcase")
    need(root.tag == "testsuite" and root.attrib.get("tests") == "1" and root.attrib.get("failures") == "0"
         and root.attrib.get("skipped", "0") == "0" and root.attrib.get("disabled", "0") == "0",
         f"CTest summary is not exactly one passing test: {root.attrib}")
    need(len(cases) == 1 and cases[0].attrib.get("name") == "rtl_contract" and cases[0].attrib.get("status") == "run"
         and cases[0].find("failure") is None and cases[0].find("skipped") is None, "rtl_contract did not pass")
    output = "".join(cases[0].itertext())
    need("PASS: six RTL contract scenarios" in output, "rtl_test did not report its six-scenario PASS line")
    text = executable_source.decode("utf-8")
    body = re.search(r"int main\(\)\s*\{\s*try\s*\{(.*?)std::cout", text, re.S)
    need(body is not None, "Cannot locate the fixed rtl_test scenario list")
    calls = re.findall(r"^\s*([a-z_][a-z0-9_]*)\(\);\s*$", body.group(1), re.M)
    need(calls == REQUIRED_CASE_IDS["rtl"], f"rtl_test executes {calls}, not the fixed six scenarios")


# -- qualification commands with separate bounded logs -------------------------

class QualificationCommands:
    def __init__(self, qualification: Path, timeout: int, placeholders: list[tuple[str, str]],
                 directory: str = "commands"):
        self.qualification = qualification
        self.directory = directory
        self.timeout = timeout
        self.placeholders = sorted(placeholders, key=lambda item: len(item[0]), reverse=True)
        self.records: list[dict] = []
        self.failures: list[dict] = []
        (qualification / directory).mkdir()

    def portable(self, argument: str) -> str:
        for prefix, token in self.placeholders:
            argument = argument.replace(prefix, token)
        need(re.search(r"(?:^|[=:,\s])/", argument) is None and not os.path.isabs(argument),
             f"Command argument retains a host path after portable substitution: {argument[:80]!r}")
        return argument

    def run(self, command_id: str, argv: list[str], cwd: Path, role: str) -> None:
        need(COMMAND_ID.fullmatch(command_id) is not None, f"Unsafe command id {command_id}")
        portable = [self.portable(argument) for argument in argv]
        logs = {stream: self.qualification / self.directory / f"{command_id}.{stream}.log"
                for stream in ("stdout", "stderr")}
        started = utc_timestamp()
        kept = {"stdout": 0, "stderr": 0}
        dropped = {"stdout": 0, "stderr": 0}
        hashers = {"stdout": hashlib.sha256(), "stderr": hashlib.sha256()}
        timed_out = cancelled = False
        process = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)

        def drain(stream_name: str, pipe) -> None:
            with logs[stream_name].open("xb") as output:
                while block := pipe.read(65536):
                    room = max(0, COMMAND_LOG_LIMIT - kept[stream_name])
                    keep = block[:room]
                    output.write(keep)
                    hashers[stream_name].update(keep)
                    kept[stream_name] += len(keep)
                    dropped[stream_name] += len(block) - len(keep)

        readers = [threading.Thread(target=drain, args=(name, getattr(process, name)), daemon=True)
                   for name in ("stdout", "stderr")]
        for reader in readers:
            reader.start()

        def stop_group() -> int:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                return process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                return process.wait(timeout=3)

        try:
            code = process.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            code = stop_group()
        except KeyboardInterrupt:
            cancelled = True
            code = stop_group()
        for reader in readers:
            reader.join(timeout=10)
        need(not any(reader.is_alive() for reader in readers), f"Output of {command_id} did not close")
        record = {
            "commandId": command_id, "argv": portable, "workingDirectoryRole": role, "startedAt": started,
            "finishedAt": utc_timestamp(), "exitCode": code, "timedOut": timed_out, "cancelled": cancelled,
            **{name: {"sha256": "sha256:" + hashers[name].hexdigest(), "sizeBytes": kept[name],
                      "truncatedBytes": dropped[name]} for name in ("stdout", "stderr")},
        }
        if cancelled:
            self.failures.append(record)
            raise KeyboardInterrupt
        if code != 0 or timed_out or dropped["stdout"] or dropped["stderr"]:
            self.failures.append(record)
            tail = logs["stderr"].read_bytes()[-2000:].decode(errors="replace")
            raise RunFailure(f"{command_id} failed (exit {code}, timeout {timed_out}, truncated "
                             f"{dropped}); see {logs['stderr']}\n{tail}")
        self.records.append(record)


# -- verification receipt validation (package, enrollment-equivalent native) ---

def validate_receipt_structure(value: object) -> dict:
    """Closed verification-receipt.schema.json structure and fixed roster rules."""
    receipt = closed(value, ("schemaVersion", "qualificationId", "operation", "status", "startedAt", "finishedAt",
                             "inputs", "checks", "commands", "directCases"), "verification receipt")
    need(receipt["schemaVersion"] == "xverse.rtl-verification-receipt/1.0", "Unsupported verification receipt version")
    need(receipt["operation"] == "qualify" and receipt["status"] == "pass", "Receipt is not a successful qualify")
    need(valid_qualification_id(receipt["qualificationId"]), "Invalid qualificationId")
    need(valid_timestamp(receipt["startedAt"]) and valid_timestamp(receipt["finishedAt"]), "Invalid timestamps")
    inputs = closed(receipt["inputs"], INPUT_KEYS, "verification.inputs")
    need(isinstance(inputs["sourceRevision"], str) and REVISION.fullmatch(inputs["sourceRevision"]) is not None
         and inputs["dirtyDiffDigest"] is None, "Receipt source is not a clean full revision")
    need(inputs["helperRevision"] == HELPER_REVISION, "Receipt helper revision differs")
    need(all(is_digest(inputs[key]) for key in INPUT_KEYS if key.endswith("Digest") and key != "dirtyDiffDigest"),
         "Receipt input digest malformed")
    order = check_order(inputs["traceCapability"])
    commands = receipt["commands"]
    need(isinstance(commands, list) and 1 <= len(commands) <= 32, "Receipt commands out of bounds")
    command_ids = []
    for command in commands:
        closed(command, ("commandId", "argv", "workingDirectoryRole", "startedAt", "finishedAt", "exitCode",
                         "timedOut", "cancelled", "stdout", "stderr"), "command record")
        need(isinstance(command["commandId"], str) and COMMAND_ID.fullmatch(command["commandId"]) is not None,
             "Unsafe command id")
        need(isinstance(command["argv"], list) and 1 <= len(command["argv"]) <= 64 and all(
            isinstance(item, str) and 1 <= len(item) <= 1024 for item in command["argv"]), "Invalid argv")
        need(command["workingDirectoryRole"] in {"repo-root", "build-root", "qualification-root"}, "Invalid role")
        need(valid_timestamp(command["startedAt"]) and valid_timestamp(command["finishedAt"]), "Invalid command time")
        need(type(command["exitCode"]) is int and command["exitCode"] == 0 and command["timedOut"] is False
             and command["cancelled"] is False, f"Command {command['commandId']} did not succeed")
        for stream in ("stdout", "stderr"):
            log = closed(command[stream], ("sha256", "sizeBytes", "truncatedBytes"), "log record")
            need(is_digest(log["sha256"]) and is_int(log["sizeBytes"], 0, COMMAND_LOG_LIMIT)
                 and type(log["truncatedBytes"]) is int and log["truncatedBytes"] == 0, "Invalid or truncated log")
        command_ids.append(command["commandId"])
    need(len(command_ids) == len(set(command_ids)), "Duplicate command ids")
    checks = receipt["checks"]
    need(isinstance(checks, list) and [check.get("checkId") if isinstance(check, dict) else None
                                       for check in checks] == list(order),
         "Checks are missing, duplicated, reordered or include an unsupported group")
    for check in checks:
        closed(check, ("checkId", "caseIds", "expectedCount", "passedCount", "failedCount", "skippedCount",
                       "status", "commandIds"), "check record")
        roster = REQUIRED_CASE_IDS[check["checkId"]]
        need(check["caseIds"] == roster and type(check["expectedCount"]) is int
             and check["expectedCount"] == len(roster) and type(check["passedCount"]) is int
             and check["passedCount"] == len(roster) and type(check["failedCount"]) is int
             and check["failedCount"] == 0 and type(check["skippedCount"]) is int and check["skippedCount"] == 0
             and check["status"] == "pass", f"Check {check['checkId']} is incomplete or not a full pass")
        references = check["commandIds"]
        need(isinstance(references, list) and 1 <= len(references) <= 16 and len(set(references)) == len(references)
             and all(isinstance(item, str) and COMMAND_ID.fullmatch(item) and item in command_ids
                     for item in references), f"Check {check['checkId']} references unknown commands")
    cases = receipt["directCases"]
    need(isinstance(cases, list) and [case.get("caseId") if isinstance(case, dict) else None for case in cases]
         == list(CASE_IDS), "directCases must be poll-and-irq then irq-disconnected")
    for case in cases:
        closed(case, ("caseId", "ready", "capture", "stop"), "direct case")
        for name, limit in (("ready", READY_LIMIT), ("capture", CAPTURE_LIMIT)):
            closed(case[name], ("sha256", "sizeBytes", "contentBase64"), f"{name} witness")
            need(is_digest(case[name]["sha256"]) and is_int(case[name]["sizeBytes"], 1, limit)
                 and isinstance(case[name]["contentBase64"], str), f"Invalid {name} witness")
        validate_stop_facts(case["stop"])
    return receipt


def decode_witness(record: dict, limit: int, what: str) -> bytes:
    text = record["contentBase64"]
    need(re.fullmatch(r"(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?", text) is not None,
         f"{what} is not canonical padded Base64")
    data = base64.b64decode(text, validate=True)
    need(base64.b64encode(data).decode() == text, f"{what} Base64 is noncanonical")
    need(len(data) == record["sizeBytes"] <= limit and bytes_digest(data) == record["sha256"],
         f"{what} original bytes do not match their size/hash")
    return data


def validate_direct_witnesses(receipt: dict) -> None:
    inputs = receipt["inputs"]
    nonces = []
    for case in receipt["directCases"]:
        case_id = case["caseId"]
        ready_bytes = decode_witness(case["ready"], READY_LIMIT, f"{case_id} ready")
        capture_bytes = decode_witness(case["capture"], CAPTURE_LIMIT, f"{case_id} capture")
        ready = strict_loads(ready_bytes, READY_LIMIT, f"{case_id} ready")
        need(isinstance(ready, dict) and isinstance(ready.get("captureNonce"), str)
             and NONCE.fullmatch(ready["captureNonce"]) is not None, f"{case_id} ready nonce invalid")
        nonce = ready["captureNonce"]
        nonces.append(nonce)
        identity = derive_identities(inputs, receipt["qualificationId"], case_id, nonce)
        validate_ready(ready_bytes, identity)
        validate_capture(capture_bytes, identity, case_id)
    need(len(set(nonces)) == len(nonces), "Direct cases reuse a capture nonce")


def resolve_receipt_path(build_root: Path, selected: Path) -> tuple[str, Path]:
    path = Path(os.path.abspath(selected))
    need(path.name == "verification-receipt.json", "--verification-receipt must name verification-receipt.json")
    need(path.parent.parent == build_root / "evidence",
         "--verification-receipt must be inside the selected build root's evidence/<qualificationId>")
    need(valid_qualification_id(path.parent.name), "Receipt directory is not a qualificationId")
    return path.parent.name, path


def validate_verification_receipt(build_root: Path, selected: Path, current_inputs: dict) -> tuple[dict, bytes]:
    """Package-time validation of the explicitly selected original receipt."""
    qualification_id, _path = resolve_receipt_path(build_root, selected)
    relative = f"evidence/{qualification_id}/verification-receipt.json"
    data = read_beneath(build_root, relative, RECEIPT_LIMIT)
    return validate_receipt_bytes(build_root, qualification_id, data, current_inputs), data


def validate_receipt_bytes(build_root: Path, qualification_id: str, data: bytes, current_inputs: dict) -> dict:
    """Every receipt rule, including original command-log re-reads, for given bytes."""
    receipt = validate_receipt_structure(strict_loads(data, RECEIPT_LIMIT, "verification receipt"))
    need(canonical(receipt) == data, "Verification receipt bytes are not canonical")
    need(receipt["qualificationId"] == qualification_id, "Receipt qualificationId differs from its directory")
    for command in receipt["commands"]:
        for stream in ("stdout", "stderr"):
            log = read_beneath(build_root, f"evidence/{qualification_id}/commands/{command['commandId']}.{stream}.log",
                               COMMAND_LOG_LIMIT)
            need(len(log) == command[stream]["sizeBytes"] and bytes_digest(log) == command[stream]["sha256"],
                 f"Original {command['commandId']} {stream} log is missing or changed")
    for key in INPUT_KEYS:
        need(receipt["inputs"][key] == current_inputs[key],
             f"Receipt input {key} differs from the current selected build (stale or other-source receipt)")
    validate_direct_witnesses(receipt)
    return receipt


# -- outer build receipt, bundle and trust candidate --------------------------

# Limitation texts that differ for the trace-capable (vcd) recipe.
VCD_LIMITATIONS = {
    BUILD_LIMITATIONS[2]: "The direct Renode child ran with the closed child environment of runtime-and-evidence.md "
                          "amendment A-001 in trace mode vcd (DOTNET_EnableDiagnostics=0, private HOME and TMPDIR, "
                          "XVERSE_TRACE_MODE, XVERSE_TRACE_NONCE, XVERSE_TRACE_RUN_ID); no host environment was "
                          "inherited.",
    BUILD_LIMITATIONS[4]: "Trace capability is vcd: the opt-in bounded VCD trace (signal set reference-public-v1, "
                          "8 MiB, 110000 rising edges, local 500 ns half-cycle timestamps with no mapping to Renode or "
                          "CPU time) was qualified natively; Studio trace display and download are not claimed. A "
                          "normal reference run observes about 110060 rising edges, so its trace stops at the cycle "
                          "cap during the second RunFor and is reported partial with reason cycle-cap (amendment "
                          "A-004); the second snapshot's IP reads lie beyond the cap and the HAL capture is "
                          "unaffected.",
    "Robot XML was validated locally by qualify; this format carries no independent Robot XML digest.":
        "Robot XML was validated locally by qualify; this format carries no independent Robot XML digest. The "
        "trace-capable model also exports the test-only xverse_trace_probe entry (amendment A-004), which refuses "
        "unless XVERSE_TRACE_PROBE=1, a name the closed child environment never contains; the trace group's "
        "byte-cap and write-failure cases are proven through it with test caps.",
}


def measured_limitations(tools: list[dict], trace_capability: str = "none") -> list[str]:
    """Recipe limitations plus host-compiler facts taken from the measured tools."""
    versions = {item["name"]: item["version"] for item in tools}
    compiler = (f"Host C/C++ compilers are the measured executables recorded in tools (gcc: {versions['gcc'][:200]}; "
                f"g++: {versions['g++'][:200]}). The earlier standalone reference proof used host GCC/G++ 14.2.0; no "
                "compatibility claim beyond this measured build is made.")
    recipe = BUILD_LIMITATIONS if trace_capability == "none" else [VCD_LIMITATIONS.get(item, item)
                                                                    for item in BUILD_LIMITATIONS]
    return recipe[:2] + [compiler] + recipe[2:]


def build_outer_receipt(measurement: Measurement, verification: dict) -> dict:
    receipt = {
        "schemaVersion": "xverse.rtl-build/1.0",
        "sourceRevision": measurement.source_revision,
        "dirtyDiffDigest": None,
        "sourceFiles": measurement.source_files,
        "tools": measurement.tools,
        "helperRevision": measurement.helper_revision,
        "integrationSourceManifest": measurement.integration,
        "integrationSourceDigest": object_digest(measurement.integration),
        "compatibilityPatch": {**COMPAT_PATCH_CONSTANTS,
                               "generatedSha256": measurement.artifacts["compatibilitySource"]["sha256"]},
        "artifacts": measurement.artifacts,
        "templates": measurement.templates,
        "commands": verification["commands"],
        "verification": verification,
        "limitations": measured_limitations(measurement.tools, verification["inputs"]["traceCapability"]),
    }
    check_outer_receipt(receipt)
    return receipt


def check_outer_receipt(receipt: dict) -> None:
    """Mandatory cross-field equalities of build-receipt.md section 6."""
    closed(receipt, ("schemaVersion", "sourceRevision", "dirtyDiffDigest", "sourceFiles", "tools", "helperRevision",
                     "integrationSourceManifest", "integrationSourceDigest", "compatibilityPatch", "artifacts",
                     "templates", "commands", "verification", "limitations"), "build receipt")
    verification = validate_receipt_structure(receipt["verification"])
    inputs = verification["inputs"]
    need(receipt["schemaVersion"] == "xverse.rtl-build/1.0" and receipt["dirtyDiffDigest"] is None,
         "Unsupported or dirty build receipt")
    need(inputs["sourceRevision"] == receipt["sourceRevision"], "SOURCE_REVISION binding differs")
    check_pins(receipt["sourceFiles"], "sourceFiles", maximum_entries=128, file_limit=16 * 1024 * 1024,
               total_limit=64 * 1024 * 1024)
    need(inputs["sourceFilesDigest"] == object_digest(receipt["sourceFiles"]), "SOURCE_DIGEST binding differs")
    need(isinstance(receipt["tools"], list) and 1 <= len(receipt["tools"]) <= 16, "tools count out of bounds")
    for item in receipt["tools"]:
        closed(item, ("name", "version", "executableSha256"), "tool entry")
        need(isinstance(item["name"], str) and re.fullmatch(r"[a-z][a-z0-9.+_-]{0,63}", item["name"])
             and isinstance(item["version"], str) and 1 <= len(item["version"]) <= 512
             and is_digest(item["executableSha256"]), f"Tool entry {item.get('name')!r} is malformed")
    names = [item["name"] for item in receipt["tools"]]
    need(names == sorted(set(names)), "tools not sorted/unique")
    need(inputs["toolIdentityDigest"] == object_digest(receipt["tools"]), "TOOL_DIGEST binding differs")
    need(inputs["helperRevision"] == receipt["helperRevision"] == HELPER_REVISION, "Helper binding differs")
    manifest = closed(receipt["integrationSourceManifest"], ("schemaVersion", "root", "files"), "integration manifest")
    need(manifest["schemaVersion"] == "xverse.integration-library-source/1.0"
         and manifest["root"] == "plugins/IntegrationLibrary", "Integration manifest constants differ")
    check_integration_bounds(manifest["files"])
    need(inputs["integrationSourceDigest"] == receipt["integrationSourceDigest"] == object_digest(manifest),
         "INTEGRATION_DIGEST binding differs")
    original = [item for item in manifest["files"] if item["path"] == "src/renode_bus.cpp"]
    patch = closed(receipt["compatibilityPatch"], ("sourcePath", "originalSha256", "generatedPath",
                                                   "generatedSha256", "reason"), "compatibility patch")
    need({key: patch[key] for key in COMPAT_PATCH_CONSTANTS} == COMPAT_PATCH_CONSTANTS
         and len(original) == 1 and original[0]["sha256"] == COMPAT_ORIGINAL_SHA256, "Compatibility patch differs")
    artifacts = closed(receipt["artifacts"], tuple(ARTIFACTS), "artifacts")
    for key, (relative, limit) in ARTIFACTS.items():
        item = closed(artifacts[key], ("path", "sizeBytes", "sha256"), f"artifact {key}")
        need(item["path"] == relative and is_int(item["sizeBytes"], 1, limit) and is_digest(item["sha256"]),
             f"Artifact {key} malformed")
    # The exact one-substring transformation fixes the generated size.
    need(artifacts["compatibilitySource"]["sizeBytes"] == original[0]["sizeBytes"] + len(COMPAT_NEW) - len(COMPAT_OLD),
         "COMPATIBILITY_TRANSFORM size differs from the exact transformation")
    need(inputs["compatibilitySourceDigest"] == patch["generatedSha256"] == artifacts["compatibilitySource"]["sha256"]
         and patch["generatedPath"] == artifacts["compatibilitySource"]["path"], "COMPATIBILITY_BINDING differs")
    need(inputs["firmwareDigest"] == artifacts["firmware"]["sha256"], "Firmware binding differs")
    need(inputs["modelDigest"] == artifacts["model"]["sha256"], "Model binding differs")
    need(inputs["rtlTestDigest"] == artifacts["rtlTest"]["sha256"], "RTL_TEST_BINDING differs")
    templates = closed(receipt["templates"], tuple(TEMPLATE_SOURCES), "templates")
    by_path = {item["path"]: item for item in receipt["sourceFiles"]}
    for name, relative in TEMPLATE_SOURCES.items():
        source = by_path.get(f"{FIXTURE_REL}/{relative}")
        need(source is not None and templates[name] == {"sizeBytes": source["sizeBytes"], "sha256": source["sha256"]},
             f"TEMPLATE_SOURCE_BINDING differs for {name}")
    need(inputs["templateDigest"] == object_digest(templates), "Template digest binding differs")
    need(canonical(receipt["commands"]) == canonical(verification["commands"]), "COMMAND_BINDING differs")
    need(PROVENANCE_REL in by_path, "Build receipt lacks the source-provenance entry")
    rtl_source_digest(receipt["sourceFiles"])
    limitations = receipt["limitations"]
    need(isinstance(limitations, list) and 1 <= len(limitations) <= 16 and all(
        isinstance(item, str) and 0 < len(item) <= 1024 for item in limitations), "Invalid limitations")
    need(len(canonical(verification)) <= RECEIPT_LIMIT and len(canonical(receipt)) <= BUILD_RECEIPT_LIMIT,
         "Receipt exceeds its byte bound")


def check_embedded_original(receipt: dict, original: bytes) -> None:
    """build-receipt.json.verification must re-serialize to the selected original receipt bytes."""
    need(canonical(receipt["verification"]) == original,
         "Embedded verification differs from the explicitly selected original receipt bytes")


def bundle_manifest(source_revision: str, build_receipt_digest: str, members: dict[str, bytes]) -> dict:
    return {
        "schemaVersion": "xverse.rtl-reference-bundle/1.0", "contractRef": CONTRACT_REF,
        "sourceRevision": source_revision, "buildReceiptDigest": build_receipt_digest,
        "files": [{"path": name, "sizeBytes": len(members[name]), "sha256": bytes_digest(members[name]),
                   "role": BUNDLE_ROLES[name]} for name in sorted(members)],
    }


def verify_bundle(directory: Path) -> dict:
    """Re-read a published bundle exactly as an inert reader would."""
    names = sorted(os.listdir(directory))
    need(names == sorted([*BUNDLE_ROLES, "bundle-manifest.json"]),
         f"Bundle members {names} differ from the eight fixed members plus manifest")
    members = {}
    total = 0
    for name in names:
        info = os.lstat(directory / name)
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"Bundle member {name} is not a lone regular file")
        need(not (info.st_size > 4096 and info.st_blocks * 512 < info.st_size), f"Bundle member {name} is sparse")
        members[name] = read_beneath(directory, name, BUNDLE_MEMBER_LIMITS.get(name, TEXT_MEMBER_LIMIT))
        total += len(members[name])
    need(total <= BUNDLE_TOTAL_LIMIT, "Bundle exceeds 32 MiB")
    manifest = closed(strict_loads(members.pop("bundle-manifest.json"), TEXT_MEMBER_LIMIT, "bundle manifest"),
                      ("schemaVersion", "contractRef", "sourceRevision", "buildReceiptDigest", "files"),
                      "bundle manifest")
    receipt_bytes = members["build-receipt.json"]
    receipt = strict_loads(receipt_bytes, BUILD_RECEIPT_LIMIT, "build-receipt.json")
    need(canonical(receipt) == receipt_bytes, "NONCANONICAL_OUTER_BYTES")
    check_outer_receipt(receipt)
    validate_direct_witnesses(receipt["verification"])
    need(manifest == bundle_manifest(receipt["sourceRevision"], bytes_digest(receipt_bytes), members),
         "Bundle manifest does not match the actual members")
    by_path = {item["path"]: item for item in receipt["sourceFiles"]}
    for name, relative in TEMPLATE_SOURCES.items():
        need(receipt["templates"][name] == {"sizeBytes": len(members[name]), "sha256": bytes_digest(members[name])},
             f"Bundle template {name} differs from the receipt")
    provenance = by_path[PROVENANCE_REL]
    need({"sizeBytes": len(members["reference-provenance.json"]),
          "sha256": bytes_digest(members["reference-provenance.json"])}
         == {"sizeBytes": provenance["sizeBytes"], "sha256": provenance["sha256"]}, "Bundle provenance differs")
    validate_provenance(members["reference-provenance.json"], receipt["sourceFiles"], receipt["sourceRevision"], None)
    for name, key in (("firmware.elf", "firmware"), ("libVtop.so", "model")):
        need({"sizeBytes": len(members[name]), "sha256": bytes_digest(members[name])}
             == {k: receipt["artifacts"][key][k] for k in ("sizeBytes", "sha256")}, f"Bundle {name} differs")
    return manifest


def trust_candidate(measurement: Measurement, verification: dict, build_receipt_digest: str,
                    manifest_digest: str) -> dict:
    return {
        "schemaVersion": "xverse.rtl-host-trust/1.0", "contractRef": CONTRACT_REF,
        "builds": [{
            "sourceRevision": measurement.source_revision, "dirtyDiffDigest": None,
            "bundleManifestDigest": manifest_digest, "buildReceiptDigest": build_receipt_digest,
            "referenceProvenanceDigest": bytes_digest(measurement.provenance_bytes),
            "firmwareDigest": measurement.artifacts["firmware"]["sha256"],
            "modelDigest": measurement.artifacts["model"]["sha256"],
            "rtlSourceDigest": measurement.rtl_source_digest,
            "traceCapability": verification["inputs"]["traceCapability"],
            "verificationReceiptDigest": object_digest(verification),
            "approvedToolIdentityDigest": object_digest(measurement.tools),
        }],
        "renode": {"version": RENODE_VERSION, "archiveSha256": RENODE_ARCHIVE_SHA256,
                   "closureDigest": object_digest(measurement.closure), "files": measurement.closure["files"],
                   "links": measurement.closure["links"]},
    }


def publish_bundle(output: Path, members: dict[str, bytes], fail_after: int | None = None) -> None:
    """Stage every member, verify, then publish the directory without replacement."""
    need(not os.path.lexists(output), f"Output {output} already exists; package never overwrites")
    need(set(members) == set(BUNDLE_ROLES) | {"bundle-manifest.json"}, "Package must have exactly eight members")
    staging = output.with_name(f".{output.name}.staging-{secrets.token_hex(4)}")
    staging.mkdir()
    try:
        for index, name in enumerate(sorted(members)):
            if fail_after is not None and index == fail_after:
                raise RunFailure("Injected publication failure")
            write_new_file(staging / name, members[name])
        fsync_directory(staging)
        verify_bundle(staging)
        rename_noreplace(staging, output)
        fsync_directory(output.parent)
    except BaseException:
        if staging.exists():
            shutil.rmtree(staging)
        raise


# -- operations -----------------------------------------------------------------

def host_check() -> None:
    need(platform.system() == "Linux" and platform.machine() in {"x86_64", "AMD64"},
         "The validated reference host is Linux x86-64")


def qualify(args: argparse.Namespace, evidence: Path, report: dict) -> None:
    """Fixed native qualification (verification-receipt.md section 2).

    --trace-mode none selects the trace-disabled recipe (M0); vcd selects the
    trace-capable recipe (M2, RV-T005) and adds the trace check group.
    """
    need(args.trace_mode in TRACE_CAPABILITIES, "--trace-mode must be none or vcd")
    host_check()
    qualification_id = evidence.name
    started = utc_timestamp()
    tools = ToolSelection(args.renode_root)
    report["tools"] = tools.versions
    before = Measurement(repo=REPO, build_dir=args.build_dir, renode_root=args.renode_root, rvi_root=args.rvi_root,
                         tools=tools, artifacts=False)
    (args.build_dir / "build-identity.json").unlink(missing_ok=True)
    placeholders = [(str(evidence), "${QUALIFICATION}"), (str(args.build_dir), "${BUILD}"), (str(REPO), "${REPO}"),
                    (str(args.renode_root), "${RENODE_ROOT}"), (str(args.rvi_root), "${RVI_ROOT}"),
                    (sys.executable, "${PYTHON}")]
    placeholders += [(tools.invoke[name], "${TOOL:" + name + "}") for name in TOOL_NAMES
                     if name not in {"python", "robot", "renode", "renode-test"}]
    commands = QualificationCommands(evidence, args.timeout_seconds, placeholders)
    report["qualificationCommands"] = commands.records
    report["failedCommands"] = commands.failures
    invoke = tools.invoke
    commands.run("configure", [
        invoke["cmake"], "--fresh", "-G", "Unix Makefiles", "-S", str(FIXTURE), "-B", str(args.build_dir),
        "-DCMAKE_BUILD_TYPE=Release", f"-DRENODE_ROOT={args.renode_root}", f"-DRVI_ROOT={args.rvi_root}",
        f"-DCMAKE_C_COMPILER={invoke['gcc']}", f"-DCMAKE_CXX_COMPILER={invoke['g++']}",
        f"-DCMAKE_MAKE_PROGRAM={invoke['make']}", f"-DGIT_EXECUTABLE={invoke['git']}",
        f"-DARM_GCC={invoke['arm-none-eabi-gcc']}", f"-DVERILATOR_BIN={invoke['verilator']}",
        f"-DXVERSE_TRACE_MODE={args.trace_mode}"], REPO, "repo-root")
    commands.run("compile", [invoke["cmake"], "--build", str(args.build_dir), "--clean-first", "--parallel", "2"],
                 REPO, "repo-root")
    measured = Measurement(repo=REPO, build_dir=args.build_dir, renode_root=args.renode_root,
                           rvi_root=args.rvi_root, tools=tools)
    need(measured.source_files == before.source_files and measured.closure == before.closure
         and measured.tools == before.tools, "Inputs changed during the build")
    need(measured.trace_capability == args.trace_mode,
         f"The built model's trace capability is {measured.trace_capability}, not the selected {args.trace_mode}")
    inputs = measured.inputs
    report["inputs"] = inputs
    (evidence / "rtl").mkdir()
    commands.run("rtl", [invoke["ctest"], "--test-dir", str(args.build_dir), "-R", "^rtl_contract$",
                         "--output-on-failure", "--no-tests=error", "--output-junit",
                         str(evidence / "rtl" / "ctest-junit.xml")], REPO, "repo-root")
    check_ctest_junit(evidence / "rtl" / "ctest-junit.xml",
                      read_beneath(REPO, f"{FIXTURE_REL}/sim/rtl_test.cpp", 1024 * 1024))
    results = evidence / "results"
    results.mkdir()
    tests = FIXTURE / "tests"
    commands.run("runner", [sys.executable, str(tests / "test_runner.py"), "--result-json",
                            str(results / "runner.json")], REPO, "repo-root")
    check_unittest_result(results / "runner.json", REQUIRED_CASE_IDS["runner"])
    robot = evidence / "robot"
    robot.mkdir()
    commands.run("robot", [
        invoke["renode-test"], str(tests / "firmware.robot"), "--save-logs", "always", "--test-timeout", "60",
        "--variable", f"PLATFORM:{FIXTURE / 'platform.repl'}",
        "--variable", f"NO_IRQ_PLATFORM:{FIXTURE / 'capture' / 'platform-no-irq.repl'}",
        "--variable", f"FIRMWARE:{args.build_dir / 'firmware.elf'}",
        "--variable", f"LIBRARY:{args.build_dir / 'libVtop.so'}"], robot, "qualification-root")
    robot_outcomes = check_robot_result(robot / "robot_output.xml")
    need(sorted(robot_outcomes) == sorted(REQUIRED_CASE_IDS["robot"]), "Robot roster differs")
    direct = evidence / "direct"
    direct.mkdir()
    nonces: dict[str, str] = {}
    for case_id in CASE_IDS:
        nonce = secrets.token_hex(16)
        while nonce in nonces.values():
            nonce = secrets.token_hex(16)
        nonces[case_id] = nonce
    expectations = {case_id: derive_identities(inputs, qualification_id, case_id, nonces[case_id])
                    for case_id in CASE_IDS}
    write_new_file(direct / "context.json", canonical({
        "schemaVersion": "xverse.rtl-direct-qualification-context/1.0", "qualificationId": qualification_id,
        "inputs": inputs, "nonces": nonces, "buildDir": str(args.build_dir), "renodeRoot": str(args.renode_root),
        "outputDir": str(direct)}))
    commands.run("direct-capture", [sys.executable, str(tests / "test_direct_capture.py"), "--test-class",
                                    "DirectCaptureTests", "--result-json", str(results / "direct-capture.json"),
                                    "--qualification-context", str(direct / "context.json")], REPO, "repo-root")
    check_unittest_result(results / "direct-capture.json", REQUIRED_CASE_IDS["direct-capture"])
    direct_cases = []
    for case_id in CASE_IDS:
        ready = read_beneath(direct, f"{case_id}/ready.json", READY_LIMIT)
        capture = read_beneath(direct, f"{case_id}/capture.json", CAPTURE_LIMIT)
        validate_ready(ready, expectations[case_id])
        validate_capture(capture, expectations[case_id], case_id)
        stop_facts = validate_stop_facts(strict_loads(read_beneath(direct, f"{case_id}/stop-facts.json", STOP_LIMIT),
                                                      STOP_LIMIT, "stop facts"))
        direct_cases.append({"caseId": case_id, **{
            name: {"sha256": bytes_digest(data), "sizeBytes": len(data),
                   "contentBase64": base64.b64encode(data).decode("ascii")}
            for name, data in (("ready", ready), ("capture", capture))}, "stop": stop_facts})
    commands.run("package-validator", [sys.executable, str(tests / "test_package.py"), "--result-json",
                                       str(results / "package-validator.json")], REPO, "repo-root")
    check_unittest_result(results / "package-validator.json", REQUIRED_CASE_IDS["package-validator"])
    if args.trace_mode == "vcd":
        commands.run("trace", [sys.executable, str(tests / "test_trace_bounds.py"), "--result-json",
                               str(results / "trace.json"), "--qualification-context",
                               str(direct / "context.json")], REPO, "repo-root")
        check_unittest_result(results / "trace.json", REQUIRED_CASE_IDS["trace"])
    # Additional native recipe exercises (runtime-and-evidence.md, M0 recipe
    # verification). The receipt roster is closed, so these run as a separate
    # retained supplementary command that the receipt does not reference.
    supplementary = QualificationCommands(evidence, args.timeout_seconds, placeholders, directory="supplementary")
    report["supplementaryCommands"] = supplementary.records
    report["failedSupplementaryCommands"] = supplementary.failures
    supplementary.run("direct-regression", [sys.executable, str(tests / "test_direct_capture.py"), "--test-class",
                                            "DirectRecipeRegressionTests", "--result-json",
                                            str(results / "direct-regression.json"), "--qualification-context",
                                            str(direct / "context.json")], REPO, "repo-root")
    check_unittest_result(results / "direct-regression.json", DIRECT_REGRESSION_CASES)
    final = Measurement(repo=REPO, build_dir=args.build_dir, renode_root=args.renode_root, rvi_root=args.rvi_root,
                        tools=tools)
    final.tools = tools.records(reobserve=True)
    need(final.inputs == inputs, "Qualification inputs changed during the checks; no receipt is published")
    receipt = {
        "schemaVersion": "xverse.rtl-verification-receipt/1.0", "qualificationId": qualification_id,
        "operation": "qualify", "status": "pass", "startedAt": started, "finishedAt": utc_timestamp(),
        "inputs": inputs,
        "checks": [{"checkId": check_id, "caseIds": REQUIRED_CASE_IDS[check_id],
                    "expectedCount": len(REQUIRED_CASE_IDS[check_id]),
                    "passedCount": len(REQUIRED_CASE_IDS[check_id]), "failedCount": 0, "skippedCount": 0,
                    "status": "pass", "commandIds": CHECK_COMMANDS[check_id]}
                   for check_id in check_order(inputs["traceCapability"])],
        "commands": commands.records,
        "directCases": direct_cases,
    }
    data = canonical(receipt)
    need(len(data) <= RECEIPT_LIMIT, "Verification receipt exceeds 256 KiB")
    receipt_path = evidence / "verification-receipt.json"
    # Apply every package-time rule (including command-log re-reads) before
    # the atomic publication, so a failing check never leaves a success file.
    validate_receipt_bytes(args.build_dir, qualification_id, data, inputs)
    publish_file(receipt_path, data)
    try:
        validate_verification_receipt(args.build_dir, receipt_path, inputs)
    except BaseException:
        os.rename(receipt_path, receipt_path.with_name("verification-receipt.json.rejected"))
        raise
    report["verificationReceipt"] = {"path": receipt_path.name, "sha256": bytes_digest(data),
                                     "verificationReceiptDigest": object_digest(receipt), "sizeBytes": len(data)}
    report["claims"].append("native-qualification")
    print(f"Verification receipt: {receipt_path}")
    print(f"verificationReceiptDigest: {object_digest(receipt)}")


def package(args: argparse.Namespace, report: dict) -> None:
    """Build the eight-member bundle from an explicitly selected receipt."""
    host_check()
    need(args.verification_receipt is not None and args.output is not None,
         "package requires --verification-receipt and --output")
    output = Path(os.path.abspath(args.output))
    candidate_path = output.with_name(output.name + ".trust-candidate.json")
    need(re.fullmatch(r"[A-Za-z0-9_./+-]+", str(output)) is not None, "--output must be a plain ASCII path")
    need(output.parent.is_dir(), f"Output parent {output.parent} does not exist")
    for path in (output, candidate_path):
        need(not os.path.lexists(path), f"{path} already exists; package never overwrites")
    for forbidden in (FIXTURE, args.renode_root):
        need(output != forbidden and forbidden not in output.parents, f"--output must be outside {forbidden}")
    tools = ToolSelection(args.renode_root)
    measured = Measurement(repo=REPO, build_dir=args.build_dir, renode_root=args.renode_root,
                           rvi_root=args.rvi_root, tools=tools)
    verification, original = validate_verification_receipt(args.build_dir, args.verification_receipt,
                                                            measured.inputs)
    receipt = build_outer_receipt(measured, verification)
    check_embedded_original(receipt, original)
    receipt_bytes = canonical(receipt)
    need(len(receipt_bytes) <= BUILD_RECEIPT_LIMIT, "build-receipt.json exceeds 1 MiB")
    members = {
        "firmware.elf": read_beneath(args.build_dir, "firmware.elf", BUNDLE_MEMBER_LIMITS["firmware.elf"]),
        "libVtop.so": read_beneath(args.build_dir, "libVtop.so", BUNDLE_MEMBER_LIMITS["libVtop.so"]),
        "build-receipt.json": receipt_bytes,
        "reference-provenance.json": measured.provenance_bytes,
        **{name: measured.template_bytes[name] for name in TEMPLATE_SOURCES},
    }
    need(bytes_digest(members["firmware.elf"]) == measured.inputs["firmwareDigest"]
         and bytes_digest(members["libVtop.so"]) == measured.inputs["modelDigest"], "Artifact changed while packaging")
    manifest = bundle_manifest(measured.source_revision, bytes_digest(receipt_bytes),
                               {name: data for name, data in members.items()})
    manifest_bytes = canonical(manifest)
    members["bundle-manifest.json"] = manifest_bytes
    trust = trust_candidate(measured, verification, bytes_digest(receipt_bytes), bytes_digest(manifest_bytes))
    trust_bytes = canonical(trust)
    need(len(trust_bytes) <= 1024 * 1024, "Trust candidate exceeds 1 MiB")
    publish_bundle(output, members)
    try:
        publish_file(candidate_path, trust_bytes)
    except BaseException:
        shutil.rmtree(output)
        raise
    verify_bundle(output)
    summary = {"output": str(output), "trustCandidate": str(candidate_path),
               "buildReceiptDigest": bytes_digest(receipt_bytes), "bundleManifestDigest": bytes_digest(manifest_bytes),
               "verificationReceiptDigest": object_digest(verification),
               "trustCandidateFileDigest": bytes_digest(trust_bytes), "rtlSourceDigest": measured.rtl_source_digest}
    report["package"] = summary
    report["claims"].append("package")
    for key, value in summary.items():
        print(f"{key}: {value}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("check", "build", "test-rtl", "test-cosim", "all", "qualify", "package"))
    parser.add_argument("--renode-root", type=Path, required=True)
    parser.add_argument("--rvi-root", type=Path, required=True)
    parser.add_argument("--build-dir", type=Path, default=REPO / "build" / "m55-apb3")
    parser.add_argument("--timeout-seconds", type=int, default=120)
    parser.add_argument("--trace-mode", choices=("none", "vcd"), default=None,
                        help="qualify only: fixed trace capability recipe (none: M0 trace-off; vcd: M2 bounded VCD)")
    parser.add_argument("--verification-receipt", type=Path,
                        help="package only: build-root evidence/<qualificationId>/verification-receipt.json")
    parser.add_argument("--output", type=Path, help="package only: new bundle directory (never overwritten)")
    args = parser.parse_args(argv)
    if args.operation == "qualify" and args.trace_mode is None:
        parser.error("qualify requires --trace-mode none|vcd")
    if args.operation != "qualify" and args.trace_mode is not None:
        parser.error("--trace-mode applies only to qualify")
    if args.operation == "package" and (args.verification_receipt is None or args.output is None):
        parser.error("package requires --verification-receipt and --output")
    if args.operation != "package" and (args.verification_receipt is not None or args.output is not None):
        parser.error("--verification-receipt/--output apply only to package")
    if not 1 <= args.timeout_seconds <= 900:
        parser.error("--timeout-seconds must be between 1 and 900")
    for name in ("renode_root", "rvi_root", "build_dir"):
        path = getattr(args, name).expanduser().resolve()
        # These values also enter CMake/Robot/Renode's path syntaxes.
        if not re.fullmatch(r"[A-Za-z0-9_./+-]+", str(path)):
            parser.error(f"--{name.replace('_', '-')} requires a plain ASCII path without whitespace or shell/monitor punctuation")
        setattr(args, name, path)
    if not re.fullmatch(r"[A-Za-z0-9_./+-]+", str(FIXTURE)):
        parser.error("This reference requires a checkout path without whitespace or special punctuation")
    if args.build_dir == FIXTURE or FIXTURE in args.build_dir.parents:
        parser.error("Build output must be outside the reference source directory")
    if args.operation in {"qualify", "package"} and args.build_dir != (REPO / "build" / "rtl-verification").resolve():
        parser.error("qualify/package require --build-dir build/rtl-verification (the generated-output allowlist)")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    # No runner child may write interpreter caches into source or runtime roots.
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.dont_write_bytecode = True
    if args.operation == "qualify":
        run_id = new_qualification_id()
    else:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    evidence = args.build_dir / "evidence" / run_id
    # Children never read cached bytecode: the prefix names a directory that
    # is created by nobody, so every module is compiled from its source bytes.
    os.environ["PYTHONPYCACHEPREFIX"] = str(evidence / "no-bytecode-cache")
    args.build_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": 1, "operation": args.operation, "run_id": run_id,
        "status": "running", "claims": [], "commands": [], "limitations": LIMITATIONS,
        "host": {"system": platform.system(), "machine": platform.machine(), "release": platform.release()},
        "source_sha256": source_identity(FIXTURE),
    }
    lock_path = args.build_dir / ".runner.lock"
    owns_lock = False

    def interrupted(_signal: int, _frame: object) -> None:
        raise KeyboardInterrupt

    previous_sigterm = signal.signal(signal.SIGTERM, interrupted)
    try:
        try:
            with lock_path.open("x") as stream:
                stream.write(f"{os.getpid()}\n")
            owns_lock = True
        except FileExistsError as error:
            raise RunFailure(f"Build directory is in use ({lock_path}); use another --build-dir") from error
        # The evidence directory (for qualify, the qualificationId) is created
        # exclusively only under the locked build root.
        evidence.mkdir(parents=True)
        commands = Commands(evidence, args.timeout_seconds, report)
        if args.operation in {"qualify", "package"}:
            if args.operation == "qualify":
                qualify(args, evidence, report)
            else:
                package(args, report)
            if source_identity(FIXTURE) != report["source_sha256"]:
                raise RunFailure("Reference inputs changed during the run; results cannot identify one candidate")
            report["status"] = "pass"
            print(f"{args.operation}: PASS ({', '.join(report['claims'])})")
            return 0
        dependencies = preflight(args, commands, json.loads((FIXTURE / "dependencies.json").read_text()))
        report["dependencies"] = {key: value for key, value in dependencies.items() if key != "tools"}
        report["git_revision"] = commands.run("source-revision", ["git", "rev-parse", "HEAD"], REPO)
        report["git_status"] = commands.run("source-status", ["git", "status", "--porcelain"], REPO)
        report["claims"].append("preflight")
        identity = {
            "source_sha256": report["source_sha256"],
            "integration_sha256": dependencies["integration_sha256"],
            "helper_commit": dependencies["helper_commit"], "versions": dependencies["versions"],
            "renode_root": str(args.renode_root), "rvi_root": str(args.rvi_root),
            "tool_paths": dependencies["tools"],
            "tool_executables_sha256": dependencies["tool_executables_sha256"],
            "renode_launcher_sha256": dependencies["renode_launcher_sha256"],
        }
        identity_path = args.build_dir / "build-identity.json"
        tools = dependencies["tools"]
        if args.operation in {"build", "all"}:
            # Invalidate the previous build before starting any new build attempt.
            identity_path.unlink(missing_ok=True)
            commands.run("configure", [tools["cmake"], "--fresh", "-S", str(FIXTURE), "-B", str(args.build_dir),
                         "-DCMAKE_BUILD_TYPE=Release", f"-DRENODE_ROOT={args.renode_root}",
                         f"-DRVI_ROOT={args.rvi_root}",
                         f"-DCMAKE_C_COMPILER={tools['gcc']}", f"-DCMAKE_CXX_COMPILER={tools['g++']}",
                         f"-DARM_GCC={tools['arm-none-eabi-gcc']}", f"-DVERILATOR_BIN={tools['verilator']}"], REPO)
            commands.run("build", [tools["cmake"], "--build", str(args.build_dir), "--parallel", "2"], REPO)
            identity["artifacts"] = {
                name: digest(args.build_dir / name)
                for name in ("firmware.elf", "libVtop.so", "rtl_test", "compat/renode_bus.cpp")
            }
            identity_path.write_text(json.dumps(identity, indent=2) + "\n")
            report["claims"].append("build")
        if args.operation in {"test-rtl", "test-cosim", "all"}:
            if not identity_path.is_file():
                raise RunFailure("No successful recorded build; run 'build' or 'all' first")
            built = json.loads(identity_path.read_text())
            for key, value in identity.items():
                if built.get(key) != value:
                    raise RunFailure(f"Build is stale ({key}); rebuild before testing")
            for name in ("firmware.elf", "libVtop.so", "rtl_test", "compat/renode_bus.cpp"):
                artifact = args.build_dir / name
                if not artifact.is_file() or built.get("artifacts", {}).get(name) != digest(artifact):
                    raise RunFailure(f"Build artifact changed or is missing: {name}")
            report["artifacts"] = built["artifacts"]
        if args.operation in {"test-rtl", "all"}:
            commands.run("rtl-test", [tools["ctest"], "--test-dir", str(args.build_dir),
                         "--output-on-failure", "--no-tests=error"], REPO)
            report["claims"].append("standalone-rtl")
        if args.operation in {"test-cosim", "all"}:
            negative = evidence / "platform-no-irq.repl"
            negative.write_text(disconnect_irq((FIXTURE / "platform.repl").read_text()))
            command = [dependencies["renode_test"], str(FIXTURE / "tests" / "firmware.robot"),
                       "--save-logs", "always", "--test-timeout", "60"]
            for key, path in {
                "PLATFORM": FIXTURE / "platform.repl", "NO_IRQ_PLATFORM": negative,
                "FIRMWARE": args.build_dir / "firmware.elf", "LIBRARY": args.build_dir / "libVtop.so",
            }.items():
                command.extend(["--variable", f"{key}:{path}"])
            commands.run("cosim-test", command, evidence)
            xml = evidence / "robot_output.xml"
            report["tests"] = check_robot_result(xml)
            report["robot_output_sha256"] = digest(xml)
            report["negative_platform_sha256"] = digest(negative)
            report["claims"].append("firmware-rtl-mmio-and-irq")
        if source_identity(FIXTURE) != report["source_sha256"]:
            raise RunFailure("Reference inputs changed during the run; results cannot identify one candidate")
        report["status"] = "pass"
        print(f"{args.operation}: PASS ({', '.join(report['claims'])})")
        return 0
    except KeyboardInterrupt:
        report["status"] = "cancelled"
        report["error"] = "Interrupted; the owned command process group was stopped"
        print(f"{args.operation}: CANCELLED", file=sys.stderr)
        return 130
    except (RunFailure, OSError, ValueError) as error:
        report["status"] = "fail"
        report["error"] = str(error)
        print(f"{args.operation}: FAIL: {error}", file=sys.stderr)
        return 1
    finally:
        signal.signal(signal.SIGTERM, previous_sigterm)
        if owns_lock:
            lock_path.unlink(missing_ok=True)
        if evidence.is_dir() and not (evidence / "result.json").exists():
            (evidence / "result.json").write_text(json.dumps(report, indent=2) + "\n")
            print(f"Evidence: {evidence / 'result.json'}")


if __name__ == "__main__":
    raise SystemExit(main())
