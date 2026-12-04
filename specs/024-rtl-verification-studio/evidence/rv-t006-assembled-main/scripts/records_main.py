#!/usr/bin/env python3
"""Assembled-main verification records for RV-T006 (platform main). Usage: records_main.py SPEC_DIR"""
import hashlib
import json
import sys
from pathlib import Path

SPEC = Path(sys.argv[1])
EV = SPEC / "evidence" / "rv-t006-assembled-main"
REL = "specs/024-rtl-verification-studio/evidence/rv-t006-assembled-main"
MERGE = "a0a14557f183cdc411909577e9e86503509feca1"
PREV_MAIN = "5c9523ca3f060598d776725612b934b65dbdbd88"
ACCEPTED = "2b229f9f5957fff5c339f0685e2b8648aca63bf3"
PRESENTED = "1eff30a173b26b69beb3fa3c06abcbc006bf8281"
F = "6b8c536715af8a978615fcfba9638855fc137e21"
STUDIO_BRANCH_SHA = "2ff1bbaab28df523eb2ef686c3ec1318f0fe23a6"
BRANCH = "accepted/002-hardware-verification-workbench"
MAINT = "7e6f91e385f836f0f0e944b8c830aee930f5c771"


def h(p):
    return "sha256:" + hashlib.sha256(p.read_bytes()).hexdigest()


def rep(path, old, new):
    t = path.read_text()
    assert t.count(old) == 1, (path, old[:60])
    path.write_text(t.replace(old, new))


def append(path, text):
    path.write_text(path.read_text().rstrip("\n") + "\n\n" + text.rstrip("\n") + "\n")


run = EV / "run"
reports = {name: {"file": f"run/t-run1/{name}.xml", "sha256": h(run / "t-run1" / f"{name}.xml")} for name in ("t1", "t2", "t7")}
record = {
    "task": "RV-T006",
    "acceptedCandidate": ACCEPTED,
    "presentedHead": PRESENTED,
    "verifiedF": F,
    "previousMain": PREV_MAIN,
    "assembledMerge": MERGE,
    "mergeParents": [PREV_MAIN, ACCEPTED],
    "mergeConflicts": "none (main's only commit since the merge base, 5c9523ca3, touches docs/engineering/maestro-recovery and specs/023 only)",
    "mainAfterFastForward": MERGE,
    "sourceChecks": {
        "treeEqualsFForCandidateCodePaths": True,
        "specsRecordsEqualAcceptedHead": True,
        "mergedEqualsMainOutsideCandidatePaths": True,
        "unacceptedDxCommitsIncluded": 0,
        "allowlistConsistency": "idxcheck ERRORS 0; allowlist SHA-256 pointer EQUAL",
        "pathsOutsideAllowlist": {
            "paths": 5,
            "origin": f"baseline maintenance successor {MAINT} (docs/engineering/xcom/*, scripts/xcom_dependency_preflight.py): "
                      "the 024 selected platform candidate, an ancestor of F, previously not on main; part of the accepted F tree",
        },
        "report": "run/static-checks.json",
    },
    "gate": {
        "rules": "A-002 errata E1/E2/E2a (gate_v2 process check with own-worktree exclusion platform-main-integration); "
                 "start load1/load5 <= 6.0; void above load1 8.0; HOST-RESERVED marker held",
        "markerHeld": "2026-11-30T01:34:31Z..2026-11-30T01:43:20Z",
        "countedRun": 1, "void": False, "e1Invalid": False, "samples": 47, "maxLoad1": 7.75, "maxLoad5": 4.4,
        "loadLogSha256": "sha256:5fd169e1ec42ca8cf3633b3f6fed8092d8611d5244d3b0f19792aed2ec4200d0",
        "setupAttempt1": "failed before any test (offline install of an explicit requirements list could not resolve fqdn 1.5.1 from "
                         "the cache); retained in setup-attempt1-failed/; setup then used the repository uv.lock",
    },
    "results": {
        "sdkLinuxSelection78": {"exit": 0, "tests": 128, "failed": 0, "skipped": 0, "report": reports["t1"]},
        "rtlProfileTests": {"exit": 0, "tests": 72, "failed": 0, "skipped": 0, "report": reports["t2"]},
        "nativeQualifyNone": {"exit": 0, "checks": {"build": 2, "rtl": 6, "runner": 10, "robot": 2, "direct-capture": 7,
                                                    "package-validator": 8}, "failed": 0, "skipped": 0,
                              "verificationReceiptDigest": "sha256:9cb5f6648efc0ad20b1c6e94c77d77da452b01e409fa102b94720a07627b4db1"},
        "nativePackageNone": {"exit": 0, "buildReceiptDigest": "sha256:76d2a2ca0554153a4f0770616fc56d4a265b1545864f35d95b6c93ec75ea8b65",
                              "bundleManifestDigest": "sha256:405a067e6f7295eab6ab11278d8d2a7d339b64e978df7ab04eb4c40b4b9ef01c"},
        "nativeQualifyVcd": {"exit": 0, "checks": {"build": 2, "rtl": 6, "runner": 10, "robot": 2, "direct-capture": 7,
                                                   "package-validator": 8, "trace": 8}, "failed": 0, "skipped": 0,
                             "verificationReceiptDigest": "sha256:aaa3826707fd2296b652b514b446288ea9663ec67eca39d65f0956d479797916"},
        "nativePackageVcd": {"exit": 0, "buildReceiptDigest": "sha256:a2dcc74a13ccba4a6b341e9d51b0b13b8b4706a1a362c8f87e70a9df51ec6276",
                             "bundleManifestDigest": "sha256:28f62726e1d9a3c6f9b69bf8fe79b544d4041275115c7a1d3f6907332fb85620"},
        "m55Apb3Tests": {"exit": 0, "tests": 56, "failed": 0, "skipped": 0, "note": "vcd build present; native cases ran",
                         "report": reports["t7"]},
        "rtlSourceDigest": "sha256:caf0a80bb9980e7f3f6efe8b6bdab6764e33d2f43d8cb6f3e454fc9c43d329ec",
        "sdkNativeExchangeSha256": "sha256:a67cfe797bdd47d08e58480fc9b2546d1691d01fa6c5ee81bcb8ab04259f5b54",
        "sdkNativeExchangeNote": "byte-equal to the artifact used by the STV-T010 SDK selection (g1)",
    },
    "studio": {
        "acceptedBranch": BRANCH, "acceptedBranchCommit": STUDIO_BRANCH_SHA,
        "headRule": "differs from verified code 18e26bcb only under evidence/ and specs/",
        "sdkPin": {"PLATFORM_REVISION": F, "platformCompatibility": F, "uvLock": F, "installedSdkCommit": F,
                   "fAncestorOfMain": True},
        "a002Item2Checker": {"exit": 0, "valid": True},
        "mainMerge": "not performed: Studio main holds only its initial commit; merging the accepted head would integrate "
                     "359 earlier Studio development commits never accepted as a milestone (rationale in "
                     "xverse-studio:specs/002-hardware-verification-workbench/acceptance-decision.md)",
    },
    "notRunHere": ["Studio A-002 §9 items 1, 3 and 4 and the browser selections (Studio tree unchanged since the accepted "
                   "evidence; Studio is not merged)", "Windows (ADR-0069)", "live Autoverse", "fresh HTTPS-only SDK install",
                   "real Palladium (M3b)"],
    "environment": {"system": "Linux 6.8.0-149-generic x86_64", "python": "3.13.13", "pytest": "8.4.2", "uv": "0.12.17",
                    "cmake": "3.31.6", "ninja": "1.10.1", "git": "2.34.1", "verilator": "5.032",
                    "armGnu": "14.2.1 (14.2.Rel1)", "renode": "1.17.0",
                    "platformVenv": "uv sync --frozen --offline (repository uv.lock) + pytest 8.4.2; package set equal to the "
                                    "verified candidate venv (run/p4-freeze)"},
    "commands": "run/<id>/argv.json, cwd.txt, exit, times.json, console.log (sanitized), concurrency.txt; scripts/ holds the "
                "runner, static checks and the redaction script",
    "redaction": "host paths, account names, e-mail addresses, JUnit hostnames and PIDs replaced by placeholders after the verdicts "
                 "(scripts/assemble_evidence.py; run/INDEX.json lists original and retained hashes)",
    "publication": False, "push": False, "legacyChanges": False,
}
(EV / "assembled-main.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
(EV / "README.md").write_text(f"""# RV-T006 assembled main verification (2026-11-30)

The user-accepted platform head `{ACCEPTED[:9]}` (records-only successor of the presented head `{PRESENTED[:9]}`, a specs-only descendant of F `{F[:9]}`) was merged into `main` (`{PREV_MAIN[:9]}`) in an isolated detached worktree: merge `{MERGE[:9]}`, no conflicts. The merged tree equals F on every code path the candidate touched and equals the accepted head under `specs/024-rtl-verification-studio/`; no unaccepted DX commit is included. Five paths outside the 024 allowlist come from the baseline maintenance successor `{MAINT[:9]}` (ancestor of F, newly reaching `main` with it).

Verification ran in that worktree with its own `.venv` (repository `uv.lock`, offline, plus pytest 8.4.2), under the A-002 E1/E2/E2a gate with `HOST-RESERVED` held. Run 1 counts (load1 max 7.75, no other-worktree process).

| Check | Result |
| --- | --- |
| SDK Linux selection (78 node IDs, `linux-regression-selection.json`) | 128 passed |
| `tests/test_rtl_verification_profile.py` | 72 passed |
| Native `run.py qualify --trace-mode none` + `package` | PASS; checks 2/6/10/2/7/8 |
| Native `run.py qualify --trace-mode vcd` + `package` | PASS; checks 2/6/10/2/7/8 + trace 8 |
| `examples/rtl-cosim/m55-apb3/tests/` (vcd build) | 56 passed, 0 skipped |
| Allowlist consistency (`scripts/idxcheck.py`) | 0 errors; hash pointer equal |
| Studio accepted head `{STUDIO_BRANCH_SHA[:8]}` | head rule holds; SDK pin, compatibility config, lock and installed SDK all = F; F is an ancestor of `main`; checker `valid: true` |

Studio is not merged into its `main`; the accepted head is the local branch `{BRANCH}` (`{STUDIO_BRANCH_SHA[:8]}`). Structured record: `assembled-main.json`. Hashes: `SHA256SUMS`.
""")
files = sorted(p for p in EV.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
(EV / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(EV).as_posix()}\n" for p in files))

t = SPEC / "tasks.md"
rep(t, "- [ ] **RV-T006 — M2.**", "- [x] **RV-T006 — M2.**")
rep(t, "Isolated main integration and assembled verification are in progress.\n",
    f"Isolated main integration and assembled verification are in progress. **2026-11-30: done.** Merge `{MERGE[:9]}` "
    "(no conflicts) is on `main`; assembled verification passed (SDK selection 128, RV-T003 72, native qualify none/vcd and "
    f"package PASS, m55-apb3 56; allowlist consistent; Studio pin = F). Evidence: `{REL}/`.\n")
rep(t, "Isolated platform main integration and assembled verification are in progress. Where the 2026-11-29",
    f"Platform main integration and assembled verification are complete (merge `{MERGE[:9]}`, evidence "
    f"`{REL}/`); the Studio head is the local branch `{BRANCH}` (`{STUDIO_BRANCH_SHA[:8]}`), not merged into Studio "
    "`main`. Where the 2026-11-29")
append(SPEC / "validation.md", f"""## RV-T006 assembled main verification, 2026-11-30

- **Merge:** accepted head `{ACCEPTED[:9]}` merged into `main` `{PREV_MAIN[:9]}` in an isolated detached worktree, `--no-ff`, no conflicts: `{MERGE}`. `main` was fast-forwarded to it after verification. The merged tree equals F on every candidate code path and the accepted head under this directory; no unaccepted DX commit is included. Five paths outside the allowlist come from the baseline maintenance successor `{MAINT[:9]}`, an ancestor of F.
- **Gate:** A-002 E1/E2/E2a with `HOST-RESERVED`; run 1 counts (load1 max 7.75, 47 samples, no other-worktree process).
- **Results:** SDK Linux selection 128 passed; RV-T003 profile 72 passed; native qualify none and vcd PASS with package PASS; `examples/rtl-cosim/m55-apb3/tests/` 56 passed, 0 skipped; allowlist consistency 0 errors.
- **Studio:** accepted head `{STUDIO_BRANCH_SHA[:8]}` (local branch `{BRANCH}`): head rule holds; its SDK pin resolves to F, an ancestor of `main`; A-002 item-2 checker `valid: true`. Studio `main` is not merged (rationale in the Studio acceptance decision).
- **Not run here:** Studio §9 items 1/3/4 and the browser selections (Studio tree unchanged since the accepted evidence; not merged), Windows, live Autoverse, HTTPS-only install, Palladium.
- **Evidence:** `evidence/rv-t006-assembled-main/` (`assembled-main.json`, `SHA256SUMS`).""")
p = SPEC / "traceability.json"
d = json.loads(p.read_text())
for task in d["tasks"]:
    if task["id"] == "RV-T006":
        task["implementation_status"] = "IMPLEMENTED"
        task["verification_status"] = "USER_ACCEPTED_ASSEMBLED_MAIN_VERIFIED"
        task["status_note_20261130_main"] = (f"Merged into main as {MERGE} (no conflicts); assembled verification passed under "
                                             "E1/E2/E2a: SDK selection 128, RV-T003 72, native qualify none/vcd + package PASS, "
                                             "m55-apb3 56; Studio accepted branch pin = F. Evidence: " + REL + "/assembled-main.json.")
        task.setdefault("execution_evidence_ids", [])
        task["execution_evidence_ids"].append(REL + "/assembled-main.json")
d["acceptance_note_20261130_main"] = f"Platform main integration verified: merge {MERGE}; see {REL}/assembled-main.json."
p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
