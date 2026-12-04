# X-Verse M55/APB3 reference: fixed in-process capture script (template v1).
#
# Rendered only by the trusted native harness or backend; every placeholder is
# replaced by a typed, grammar-checked value. Runs inside the Renode monitor's
# Python engine after run.resc has loaded the platform, model and firmware.
# It opens no socket and starts no process. Protocol:
#   1. publish ready.json (before the first RunFor);
#   2. RunFor 0.1 s, read seven unsigned 32-bit words, RunFor 0.01 s, read again;
#      only when the closed child environment selects XVERSE_TRACE_MODE=vcd,
#      close the optional bounded VCD trace through the fixed reference-wrapper
#      sideband (aligned 32-bit write of 0x58565443 at 0x400000fc), which is
#      not a DUT register and is never written in trace mode none;
#   3. publish capture.json atomically;
#   4. wait in 10 ms steps for the owner's exact stop.json, then quit.
# A 30 s watchdog measured from script entry is checked around each RunFor and
# on every wait iteration; expiry quits without a stop marker, which the owner
# classifies as a failure, never as normal completion.
import System
from System.IO import File, FileInfo

_WATCH = System.Diagnostics.Stopwatch.StartNew()
_WATCHDOG_MILLISECONDS = 30000
_POLL_MILLISECONDS = 10
_STOP_MAXIMUM_BYTES = 1024

_DIRECTORY = "${QUALIFICATION}/direct/trace-malformed-close/"
_CASE_ID = "irq-disconnected"
_RUN_ID = "nq-run-69c15906f01ddcddd5d710b6f8c7d4d4e54a9ef84ab4e15c2fb00b7daa905e06"
_SNAPSHOT_ID = "nq-snapshot-1d77a9f67ec10d11f5d433e7e3255819dd983f0ced06a2b4070c3e111e217db2"
_CAPTURE_NONCE = "a038b00dde2ac6ae293c8ff960b2d105"
_PLAN_DIGEST = "sha256:094b0514992e800c02e814dfe6fad20db2253b12786635c30d1afb67273bdc7f"
_INPUT_SEMANTIC_DIGEST = "sha256:7becc5e01ba0c3d8dae2dde6073d7e6c39bbe70923bb62eac94fb40d0b59c7b9"
_INSTALLATION_DIGEST = "sha256:ea4c5a889bc45f56f9ff52d0b9f6c951e8c645b9e19b15e4dfa74f01a04c402c"
_FIRMWARE_DIGEST = "sha256:0945be9ea768b0b12e466097697bea590062af332de65270e45b0758a72f43ef"
_MODEL_DIGEST = "sha256:7219c5ac8cf1461c5b168449378e8b786ab649b468f8ce461bb29016e5ad8428"
_CONTRACT_REF = "urn:xverse:verification:m55-apb3-reference:v1"
_TRACE_MODE = System.Environment.GetEnvironmentVariable("XVERSE_TRACE_MODE")
_TRACE_CLOSE_ADDRESS = 0x400000FC
_TRACE_CLOSE_VALUE = 0x58565443

# Address table of the reference contract, in capture field order.
_READS = (
    ("verdictWord", 0x20000000),
    ("irqCount", 0x20000004),
    ("mailboxResult", 0x20000008),
    ("stage", 0x2000000C),
    ("ipStatus", 0x40000010),
    ("ipResult", 0x40000014),
    ("pending", 0x40000018),
)


class _WatchdogExpired(Exception):
    pass


def _check_watchdog():
    if _WATCH.ElapsedMilliseconds >= _WATCHDOG_MILLISECONDS:
        raise _WatchdogExpired()


def _string(name, value):
    return '"' + name + '":"' + value + '"'


def _object(members):
    # Members are (name, rendered-member) pairs; sorting by name yields the
    # canonical sorted-key compact JSON form for these ASCII-only values.
    return "{" + ",".join([text for name, text in sorted(members)]) + "}"


def _identity_members():
    return [
        ("captureNonce", _string("captureNonce", _CAPTURE_NONCE)),
        ("firmwareDigest", _string("firmwareDigest", _FIRMWARE_DIGEST)),
        ("inputSemanticDigest", _string("inputSemanticDigest", _INPUT_SEMANTIC_DIGEST)),
        ("installationDigest", _string("installationDigest", _INSTALLATION_DIGEST)),
        ("modelDigest", _string("modelDigest", _MODEL_DIGEST)),
        ("planDigest", _string("planDigest", _PLAN_DIGEST)),
        ("runId", _string("runId", _RUN_ID)),
        ("snapshotId", _string("snapshotId", _SNAPSHOT_ID)),
    ]


def _publish(name, text):
    temporary = _DIRECTORY + name + ".tmp"
    File.WriteAllText(temporary, text)
    File.Move(temporary, _DIRECTORY + name)


def _run_for(seconds):
    _check_watchdog()
    if not monitor.Parse('emulation RunFor "' + seconds + '"'):
        raise Exception("RunFor " + seconds + " failed")
    _check_watchdog()


def _snapshot(phase, requested_virtual_time_ns):
    bus = monitor.Machine.SystemBus
    raw = []
    for name, address in _READS:
        value = long(bus.ReadDoubleWord(address)) & 0xFFFFFFFF
        raw.append((name, '"' + name + '":' + str(value)))
    return _object([
        ("phase", _string("phase", phase)),
        ("raw", '"raw":' + _object(raw)),
        ("requestedVirtualTimeNs", '"requestedVirtualTimeNs":' + str(requested_virtual_time_ns)),
    ])


def _stop_received(expected):
    path = _DIRECTORY + "stop.json"
    if not File.Exists(path):
        return False
    try:
        if FileInfo(path).Length > _STOP_MAXIMUM_BYTES:
            return False
        return File.ReadAllText(path) == expected
    except Exception:
        return False


def _main():
    _publish("ready.json", _object(_identity_members() + [
        ("schemaVersion", _string("schemaVersion", "xverse.hardware-ready/1.0")),
    ]))
    monitor.Machine.SystemBus.WriteDoubleWord(_TRACE_CLOSE_ADDRESS, _TRACE_CLOSE_VALUE ^ 1)
    monitor.Machine.SystemBus.WriteDoubleWord(_TRACE_CLOSE_ADDRESS - 4, _TRACE_CLOSE_VALUE)
    _run_for("0.1")
    first = _snapshot("after-run", 100000000)
    _run_for("0.01")
    second = _snapshot("after-settle", 110000000)
    if _TRACE_MODE == "vcd":
        monitor.Machine.SystemBus.WriteDoubleWord(_TRACE_CLOSE_ADDRESS, _TRACE_CLOSE_VALUE)
    _publish("capture.json", _object(_identity_members() + [
        ("caseId", _string("caseId", _CASE_ID)),
        ("contractRef", _string("contractRef", _CONTRACT_REF)),
        ("schemaVersion", _string("schemaVersion", "xverse.hardware-capture/1.0")),
        ("snapshots", '"snapshots":[' + first + "," + second + "]"),
    ]))
    expected_stop = _object([
        ("captureNonce", _string("captureNonce", _CAPTURE_NONCE)),
        ("runId", _string("runId", _RUN_ID)),
        ("schemaVersion", _string("schemaVersion", "xverse.hardware-stop/1.0")),
    ])
    while True:
        _check_watchdog()
        if _stop_received(expected_stop):
            return
        System.Threading.Thread.Sleep(_POLL_MILLISECONDS)


try:
    _main()
except _WatchdogExpired:
    pass
finally:
    monitor.Parse("quit")
