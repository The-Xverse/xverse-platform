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

_DIRECTORY = "${QUALIFICATION}/direct/env-witness-unreadable/"
_CASE_ID = "poll-and-irq"
_RUN_ID = "nq-run-5011580b3ddeed7a57e1cfc4c940d410b508029e36e2684f8c6e41db30a16662"
_SNAPSHOT_ID = "nq-snapshot-f2937c4a3519ce0fcb1fdefcd62bf5d7f1ab4e505080506a6338501a4f258381"
_CAPTURE_NONCE = "e6604f92b0ba1ef1f22d7f9fc96ac6ab"
_PLAN_DIGEST = "sha256:ddfe667e13f388445ffabe3c26ab83ede70fbbfcd65c99964b15cdd1bc1893c1"
_INPUT_SEMANTIC_DIGEST = "sha256:03a7e1378b707b63831f8d2db0d1cc590142d7d99916f563c91a3094c67e803c"
_INSTALLATION_DIGEST = "sha256:82ba1db79fb45e0cbedd6955790e86f9100642d7720bcd88dc1246f3ad28961a"
_FIRMWARE_DIGEST = "sha256:0945be9ea768b0b12e466097697bea590062af332de65270e45b0758a72f43ef"
_MODEL_DIGEST = "sha256:dd0a22d99ee7217c6b6eff9159a4b195e5cf70cd7fb8a1ef3a95bf3f2503e0c4"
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
