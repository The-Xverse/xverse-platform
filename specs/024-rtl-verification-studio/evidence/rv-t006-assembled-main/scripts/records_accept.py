#!/usr/bin/env python3
"""RV-T006 acceptance records (2026-11-30). Usage: records_accept.py platform|studio <spec dir>

Writes the user's acceptance decision and status-line updates. Records only; no product, test or evidence change
beyond the Studio review copy (handled by the caller).
"""
import json
import sys
from pathlib import Path

SIDE, SPEC = sys.argv[1], Path(sys.argv[2])
DATE = "2026-11-30"
STUDIO_HEAD = "43a69008b8378f24c94c59c456a28b9af4da1f81"
STUDIO_CODE = "18e26bcb8b67c4ed910be87074672d2ce8d3864f"
PLATFORM_HEAD = "1eff30a173b26b69beb3fa3c06abcbc006bf8281"
F = "6b8c536715af8a978615fcfba9638855fc137e21"
REQ_SHA = "sha256:00e30859dd65e5aafaa785381a9fab1b9c834174b7c890eee4aec1fc61d452f1"
R5_SHA = "sha256:a44085cac0f4dce83d870953702bc8090b26e82bf0f5221935588e772dad4b0e"
BRANCH = "accepted/002-hardware-verification-workbench"


def rep(path, old, new):
    text = path.read_text()
    assert text.count(old) == 1, (path, old[:80])
    path.write_text(text.replace(old, new))


def append(path, text):
    path.write_text(path.read_text().rstrip("\n") + "\n\n" + text.rstrip("\n") + "\n")


ITEMS = [
    ("§1", "Exact pair: Studio presented head `43a69008` (verified code tree `18e26bcb`); platform presented head "
           "`1eff30a17` (verified F `6b8c5367`)", "accepted"),
    ("§2", "A-001 errata E-1 and E-2", "ratified"),
    ("§2", "A-002, with erratum E1, erratum E2 and erratum note E2a (with its isolation correction and its "
           "clarification, platform `dd19a6202`)", "accepted"),
    ("§2", "A-003 (trace output directory)", "accepted"),
    ("§2", "A-004 (accepted partial reference traces, 110000-cycle cap; gated trace probe)", "accepted"),
    ("§2", "A-005 (`RTL_FRESH_RUN_REQUIRED` refusal code)", "accepted"),
    ("§2", "A-006 (M2 Studio allowlist deviations, incl. `request_digest`)", "accepted"),
    ("§2", "A-007 (robust timing in the existing Autoverse cancellation test)", "accepted"),
    ("§2", "A-008 with its errata (test edit preceded its allowlist row by 19 s; wording \"low load\"); it bounds "
           "the flake only at low load", "accepted"),
    ("§3.1", "Known Python failures K1–K9, including A2-K5", "accepted as residuals"),
    ("§3.2", "The 10 browser failures in the six-file Linux browser selection on the exact pair "
             "(6 `frozen-input-inspection.spec.ts`, 4 `recorded-comparison.spec.ts`)", "accepted as residuals"),
    ("§3.2 decision item", "The post-run re-evaluation of fresh base set 2 (attempt 2), stored by the wrapper as "
                           "`e1Invalid: true` on its own worktree's key only", "accepted"),
    ("§3.3", "Substitution of the 81-selector Studio Linux selection by the passing A-002 §9 full suite",
     "accepted"),
    ("§3.4", "Isolation audit, including the sub-second reservation-poll limitation", "accepted as disclosed"),
    ("§3.5", "Load qualification under E2 (results qualified for load1 ≤ 8)", "accepted as disclosed"),
    ("§3.6", "Other recorded limitations (staging-path window, whole-source download refusal, run record as trust "
             "root, quarantined handles, `RunDriver` third read, M1-04/05/09/11/12, nits T8R2-01..04)",
     "accepted as disclosed"),
    ("§3.7", "Retained PIDs in the hash-locked `stv-t010/` and `stv-t010-r1/` reports", "accepted as disclosed"),
    ("§4", "NOT_RUN items: live Autoverse; Windows (ADR-0069); fresh HTTPS-only SDK installation; real Palladium "
           "(M3b); live resync during an active hardware run, native cancel before trace close, natively complete "
           "trace coverage (A-004)", "acknowledged; they remain NOT_RUN"),
]


def decision_md(extra):
    rows = "\n".join(f"| {s} | {t} | {d} |" for s, t, d in ITEMS)
    return f"""# User acceptance — RV-T006 (platform 024 / Studio 002, M2 candidate)

**Decision:** accepted by the user on {DATE}.

**Source.** After being presented the RV-T006 acceptance request (`xverse-studio:specs/002-hardware-verification-workbench/acceptance-request.md` at Studio `{STUDIO_HEAD}`, SHA-256 `{REQ_SHA[7:]}`), the user wrote, verbatim:

> I accept

The orchestrator had offered "accept all of it, or decide item by item". The user gave no item-level exception. The decision is therefore recorded as acceptance of **all** items in that request:

| Request | Item | Decision |
| --- | --- | --- |
{rows}

**Accepted pair.**

| Side | Presented head | Verified code identity | Head rule (checked {DATE}) |
| --- | --- | --- | --- |
| Studio `feature/002-hardware-verification-workbench` | `{STUDIO_HEAD}` | `{STUDIO_CODE}` (A-002 S-R) | `git diff --name-only 18e26bcb 43a69008 -- . ':!evidence' ':!specs'` is empty |
| Platform `feature/024-rtl-verification-studio` | `{PLATFORM_HEAD}` | F = `{F}` | `git diff --name-only F 1eff30a17` lists only `specs/024-rtl-verification-studio/` |

**Carried review items.** The STV-T010 closure review round 5 (narrow records check of successor r6; 0/0/5; build-area report `evidence/reviews/stv-t010-review-round5.md`, SHA-256 `{R5_SHA[7:]}`; retained copy `xverse-studio:evidence/studio/002-hardware-verification/reviews/stv-t010-review-round5.md`) closed r6 with no Blocker or Major. Its records-only nits T10R5-01..05 were disclosed as carried items at presentation. They are not repaired by this record and remain open.

**What this decision does not do.** It does not claim assembled verification (recorded separately after main integration), publish or push anything, run or authorize Windows work, change legacy repositories, close RV-T007/M3 or any NOT_RUN item, or turn the residuals into passing results.
{extra}
See `acceptance-decision.json`.
"""


def decision_json(extra):
    return {
        "decision": "accepted",
        "task": "RV-T006",
        "date": DATE,
        "source": "User message after being presented the RV-T006 acceptance request",
        "userWordsVerbatim": "I accept",
        "scopeInterpretation": ("The orchestrator offered 'accept all of it, or decide item by item'; the user gave no "
                                "item-level exception; recorded as acceptance of all items in the request."),
        "acceptanceRequest": {"repository": "xverse-studio",
                              "path": "specs/002-hardware-verification-workbench/acceptance-request.md",
                              "commit": STUDIO_HEAD, "sha256": REQ_SHA},
        "acceptedPair": {
            "studio": {"branch": "feature/002-hardware-verification-workbench", "presentedHead": STUDIO_HEAD,
                       "verifiedCode": STUDIO_CODE, "headRule": "differs from verifiedCode only under evidence/ and specs/"},
            "platform": {"branch": "feature/024-rtl-verification-studio", "presentedHead": PLATFORM_HEAD,
                         "verifiedF": F, "headRule": "differs from F only under specs/024-rtl-verification-studio/"},
        },
        "items": [{"request": s, "item": t, "decision": d} for s, t, d in ITEMS],
        "carriedReviewItems": {"review": "STV-T010 closure review round 5 (records check of r6)", "counts": "0/0/5",
                               "reportSha256": R5_SHA, "carried": ["T10R5-01", "T10R5-02", "T10R5-03", "T10R5-04",
                                                                    "T10R5-05"],
                               "status": "disclosed at presentation; open, not repaired"},
        **extra,
        "assembledVerification": "pending (recorded separately after main integration)",
        "publication": False,
        "push": False,
        "windows": "NOT_RUN (ADR-0069)",
        "legacyChanges": False,
    }


if SIDE == "platform":
    extra_md = f"""
**Integration.** Platform: merge of the exact accepted head into `xverse-platform/main` in an isolated worktree, followed by assembled verification, is authorized by this decision under `AGENTS.md`; it is pending. Studio: the accepted Studio head is **not** merged into Studio `main` (which holds only its initial commit; the accepted head sits on Studio development never accepted as a milestone). It is preserved as the local branch `{BRANCH}`; the decision and rationale are in `xverse-studio:specs/002-hardware-verification-workbench/acceptance-decision.md`.
"""
    extra_json = {"mainIntegration": {"platform": "authorized_pending_assembled_verification",
                                      "studio": f"not merged into Studio main; local branch {BRANCH}"}}
    (SPEC / "acceptance-decision.md").write_text(decision_md(extra_md))
    (SPEC / "acceptance-decision.json").write_text(json.dumps(decision_json(extra_json), indent=2, ensure_ascii=False) + "\n")

    # tasks.md
    t = SPEC / "tasks.md"
    rep(t, "# Implementation task adapter — platform024 / Studio002\n\n",
        "# Implementation task adapter — platform024 / Studio002\n\n"
        f"**Status {DATE}:** the user accepted the exact M2 candidate on {DATE} (RV-T006; Studio `43a69008` / code "
        "`18e26bcb`, platform `1eff30a17` / F `6b8c5367`; every item of the acceptance request, see "
        "`acceptance-decision.md`). STV-T010 review round 4 (0/1/5) was addressed records-only in r6, and closure "
        "review round 5 (0/0/5) closed r6; nits T10R5-01..05 are carried as disclosed items. Isolated platform main "
        "integration and assembled verification are in progress. Where the 2026-11-29 status below says that no user "
        "acceptance has occurred, it is superseded.\n\n")
    rep(t, "No Windows work.\n\n- [ ] **RV-T006",
        f"No Windows work. **{DATE}:** review round 4 (0/1/5) addressed records-only in successor r6; closure review "
        "round 5 (0/0/5) closed r6 (verification exit reached; nits T10R5-01..05 carried as disclosed items); the "
        "exact candidate, its residuals and amendments were accepted by the user (RV-T006).\n\n- [ ] **RV-T006")
    rep(t, "and explicit user acceptance of amendments A-002..A-007 and the exact candidate).",
        "and explicit user acceptance of amendments A-002..A-007 and the exact candidate). "
        f"**{DATE}: accepted by the user** (\"I accept\", recorded as acceptance of every item of the acceptance "
        "request; `acceptance-decision.md`). Isolated main integration and assembled verification are in progress.")
    t.write_text(t.read_text().replace("- [ ] **STV-T010 — M2.**", "- [x] **STV-T010 — M2.**", 1))

    # review.md
    r = SPEC / "review.md"
    rep(r, "| STV-T010, round 4 (re-check of r5) |",
        "| STV-T010, round 5 (records check of r6) | Studio `894911a5..43a69008`, platform `30e4a218f..1eff30a17` | "
        "0/0/5 | `xverse-studio:…/reviews/stv-t010-review-round5.md` |\n| STV-T010, round 4 (re-check of r5) |")
    append(r, f"STV-T010 round 5 (0/0/5): r6 closed with no Blocker or Major. The records-only nits T10R5-01..05 "
              f"were disclosed at presentation as carried items and remain open.\n\n**User acceptance ({DATE}).** "
              "The user accepted the exact M2 candidate and every item of the acceptance request (`acceptance-"
              "decision.md`). The earlier sentence \"No milestone or product acceptance by the user has occurred\" is "
              "superseded for this candidate.")

    # validation.md
    v = SPEC / "validation.md"
    rep(v, "Aggregate acceptance cases remain partial; no user acceptance or main integration.** Windows: NOT_RUN (ADR-0069 hold).",
        "Aggregate acceptance cases remain partial; no user acceptance or main integration.** Windows: NOT_RUN (ADR-0069 hold).\n\n"
        f"Status {DATE}: **the user accepted the exact M2 candidate (RV-T006)**; see the last section. Platform main "
        "integration and assembled verification are recorded separately.")
    append(v, f"""## RV-T006 user acceptance, {DATE}

- **Decision:** after being presented `xverse-studio:specs/002-hardware-verification-workbench/acceptance-request.md` (Studio `43a69008`), the user wrote verbatim "I accept". With no item-level exception, it is recorded as acceptance of every item: §1 exact pair (Studio `43a69008`, code `18e26bcb`; platform `1eff30a17`, F `6b8c5367`); §2 A-001 errata E-1/E-2 ratified, A-002 with E1, E2 and E2a, A-003..A-008 including the A-008 errata; §3 residuals including the post-run re-evaluation of base set 2 and the 10 browser failures; §4 NOT_RUN items acknowledged. Record: `acceptance-decision.md` / `.json`.
- **Review:** STV-T010 closure review round 5 (0/0/5) closed r6; nits T10R5-01..05 carried as disclosed items.
- **Status:** RV-AC22 and RV-AC23 keep their recorded partial states; the residuals are accepted as residuals, not as passes. NOT_RUN items stay NOT_RUN.
- **Next:** isolated platform main integration and assembled verification; the Studio head is preserved as the local branch `{BRANCH}` instead of a merge into Studio `main`.""")

    # traceability.json
    p = SPEC / "traceability.json"
    d = json.loads(p.read_text())
    d["acceptance"] = "M2_CANDIDATE_ACCEPTED_BY_USER_20261130"
    d["acceptance_note_20261130"] = ("User accepted the exact M2 candidate (RV-T006) on 2026-11-30: 'I accept', recorded "
                                      "as acceptance of every item of the acceptance request; see acceptance-decision.json. "
                                      "Aggregate case planning values are unchanged.")
    for task in d["tasks"]:
        if task["id"] == "RV-T006":
            task["verification_status"] = "USER_ACCEPTED_PENDING_ASSEMBLED_MAIN_VERIFICATION"
            task["gate_status"] = "USER_ACCEPTED_20261130"
            task["status_note_20261130"] = ("Accepted by the user on 2026-11-30 ('I accept'; all items of the acceptance "
                                            "request: exact pair Studio 43a69008/18e26bcb + platform 1eff30a17/F 6b8c5367, "
                                            "A-001 E-1/E-2, A-002 with E1/E2/E2a, A-003..A-008, residuals incl. the base "
                                            "set 2 re-evaluation and the 10 browser failures, NOT_RUN items acknowledged). "
                                            "Isolated main integration and assembled verification in progress.")
        if task["id"] == "STV-T010":
            task["verification_status"] = "PASS_TASK_LOCAL_REVIEW_CLOSED"
            task["status_note_20261130"] = ("Review round 4 (0/1/5) addressed records-only in r6; closure review round 5 "
                                            "(0/0/5) closed r6; nits T10R5-01..05 carried as disclosed items. Exact "
                                            "candidate accepted by the user on 2026-11-30 (RV-T006).")
    for case in d["acceptance_cases"]:
        if case["id"] == "RV-AC23":
            case["status_note_20261130"] = ("User-acceptance clause: the user accepted the exact candidate on 2026-11-30 "
                                            "before main integration (acceptance-decision.json).")
        if case["id"] == "RV-AC22":
            case["status_note_20261130"] = ("PARTIAL unchanged; the user accepted the residuals (10 browser failures, "
                                            "K1-K9 incl. A2-K5) and the base set 2 re-evaluation on 2026-11-30. Live "
                                            "Autoverse and Windows remain NOT_RUN.")
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")

else:
    PLATFORM_ACCEPT = sys.argv[3]
    extra_md = f"""
**Platform acceptance record.** `xverse-platform:specs/024-rtl-verification-studio/acceptance-decision.md` (platform feature-branch commit `{PLATFORM_ACCEPT}`, a specs-only descendant of F).

## Studio integration decision: no merge into Studio `main`

**Decision.** The accepted Studio head is **not** merged into the Studio `main` branch. It is preserved as the local branch `{BRANCH}`, created at the commit that adds this record. Nothing is pushed or published.

**Rationale (measured {DATE}).**
- Studio `main` holds only its initial commit (`9b1d5fe0`, 1 commit).
- The accepted head `43a69008` is 431 commits ahead of `main`. Only 72 of them are this feature (`d1bfbe04..43a69008`, base `d1bfbe04`, browser-classification base `00569aa`).
- The other 359 commits (`main..d1bfbe04`) are earlier Studio development (the `implement/studio-m0-m4` / `feat/autoverse-reproduction-guide` line) that was never presented or accepted as a milestone.
- A merge of the accepted head into Studio `main` would therefore integrate unaccepted work, which the repository rules forbid ("exclude unaccepted candidate tasks"). Re-basing the 72 feature commits onto `main` would create a different, unverified tree; it is not done.
- The platform side, whose accepted head is a specs-only descendant of F, is integrated into `xverse-platform/main` with assembled verification (recorded on platform `main`).

**Consequence.** Integration of the Studio M2 work into a Studio `main` needs a separate decision on the earlier Studio development (its own acceptance or an explicitly scoped integration branch). Until then `{BRANCH}` is the accepted Studio delivery reference. Its SDK pin is F, which is an ancestor of the verified platform `main`.
"""
    extra_json = {"platformAcceptanceRecord": {"repository": "xverse-platform",
                                               "path": "specs/024-rtl-verification-studio/acceptance-decision.json",
                                               "commit": PLATFORM_ACCEPT},
                  "mainIntegration": {
                      "platform": "authorized_pending_assembled_verification",
                      "studio": {"decision": "not merged into Studio main",
                                 "acceptedBranch": BRANCH,
                                 "acceptedBranchAt": "the commit that adds this record",
                                 "rationale": ("Studio main holds only its initial commit 9b1d5fe0; the accepted head "
                                               "43a69008 is 431 commits ahead of main, of which 72 are this feature "
                                               "(d1bfbe04..43a69008) and 359 (main..d1bfbe04) are earlier Studio "
                                               "development never accepted as a milestone; merging would integrate "
                                               "unaccepted work, which the rules forbid. Rebasing would create an "
                                               "unverified tree and is not done."),
                                 "measuredOn": DATE}}}
    (SPEC / "acceptance-decision.md").write_text(decision_md(extra_md))
    (SPEC / "acceptance-decision.json").write_text(json.dumps(decision_json(extra_json), indent=2, ensure_ascii=False) + "\n")

    t = SPEC / "tasks.md"
    rep(t, "# Studio002 tasks\n\n",
        "# Studio002 tasks\n\n"
        f"Status {DATE}: the user accepted the exact M2 candidate on {DATE} (RV-T006; Studio `43a69008` / code "
        "`18e26bcb`, platform `1eff30a17` / F `6b8c5367`; every item of the acceptance request, see "
        "`acceptance-decision.md`). STV-T010 review round 4 (0/1/5) was addressed records-only in r6; closure review "
        "round 5 (0/0/5) closed r6; nits T10R5-01..05 are carried as disclosed items. The accepted head is not merged "
        f"into Studio `main`; it is preserved as the local branch `{BRANCH}` (rationale in `acceptance-decision.md`). "
        "Where the 2026-11-29 status below says that no user acceptance has occurred, it is superseded.\n\n")
    rep(t, "- [ ] STV-T010 — implemented; verification task-local PASS pending closure of its review",
        "- [x] STV-T010 — implemented; verification task-local PASS pending closure of its review")
    rep(t, "`acceptance-request.md` draft); formerly planned; owner: Review/QA owner; milestone: M2.",
        "`acceptance-request.md` draft); formerly planned; owner: Review/QA owner; milestone: M2. "
        f"{DATE}: review round 4 (0/1/5) addressed records-only in r6; closure review round 5 (0/0/5) closed r6 "
        "(nits T10R5-01..05 carried); the exact candidate was accepted by the user (RV-T006, `acceptance-decision.md`).")

    r = SPEC / "review.md"
    rep(r, "| STV-T010, round 4 (re-check of r5) |",
        "| STV-T010, round 5 (records check of r6) | Studio `894911a5..43a69008`, platform `30e4a218f..1eff30a17` | "
        "0/0/5 | `…/reviews/stv-t010-review-round5.md` |\n| STV-T010, round 4 (re-check of r5) |")
    append(r, f"STV-T010 round 5 (0/0/5): r6 closed with no Blocker or Major; the review copy is "
              "`evidence/studio/002-hardware-verification/reviews/stv-t010-review-round5.md` (byte-equal to the "
              "build-area report). The records-only nits T10R5-01..05 were disclosed at presentation as carried items "
              f"and remain open.\n\n**User acceptance ({DATE}).** The user accepted the exact M2 candidate and every item "
              "of the acceptance request (`acceptance-decision.md`). The statements above that no user acceptance has "
              "occurred and that review obligations are pending are superseded for this candidate.")

    v = SPEC / "validation.md"
    rep(v, "this record covers the Studio allocation. Windows: NOT_RUN (ADR-0069).",
        "this record covers the Studio allocation. Windows: NOT_RUN (ADR-0069).\n\n"
        f"Status {DATE}: **the user accepted the exact M2 candidate (RV-T006)**; see the last section.")
    append(v, f"""## RV-T006 user acceptance, {DATE}

- **Decision:** after being presented `acceptance-request.md` (this branch, `43a69008`), the user wrote verbatim "I accept". With no item-level exception, it is recorded as acceptance of every item (§1 exact pair; §2 A-001 errata E-1/E-2 ratified, A-002 with E1, E2 and E2a, A-003..A-008 including the A-008 errata; §3 residuals including the post-run re-evaluation of base set 2 and the 10 browser failures; §4 NOT_RUN items acknowledged). Record: `acceptance-decision.md` / `.json`.
- **Review:** STV-T010 closure review round 5 (0/0/5) closed r6; nits T10R5-01..05 carried as disclosed items.
- **Status:** RV-AC22 and RV-AC23 keep their recorded partial states; the residuals are accepted as residuals, not as passes. NOT_RUN items stay NOT_RUN.
- **Integration:** not merged into Studio `main`; local branch `{BRANCH}` at the commit that adds this section (rationale in `acceptance-decision.md`). The platform side is integrated into `xverse-platform/main` with assembled verification recorded there.""")

    p = SPEC / "traceability.json"
    d = json.loads(p.read_text())
    d["publication_and_integration"] = {
        "current_authorization": "M2 candidate accepted by the user on 2026-11-30 (RV-T006)",
        "main_acceptance": "granted_by_user_2026-11-30",
        "merge": f"not_performed_into_studio_main; accepted local branch {BRANCH} (see acceptance-decision.json)",
        "publication": "not_performed",
    }
    for task in d["tasks"]:
        if task["id"] == "STV-T010":
            task["status_20261130"] = ("review round 4 (0/1/5) addressed records-only in r6; closure review round 5 "
                                       "(0/0/5) closed r6, nits T10R5-01..05 carried; exact candidate accepted by the "
                                       "user on 2026-11-30 (RV-T006).")
    for case in d["acceptance_cases"]:
        if case.get("id") == "RV-AC23":
            case["status_20261130"] = "user-acceptance clause: exact candidate accepted by the user on 2026-11-30."
        if case.get("id") == "RV-AC22":
            case["status_20261130"] = ("partial unchanged; residuals (10 browser failures, K1-K9 incl. A2-K5) and the "
                                       "base set 2 re-evaluation accepted by the user on 2026-11-30; live Autoverse and "
                                       "Windows NOT_RUN.")
    p.write_text(json.dumps(d, indent=2, ensure_ascii=True) + "\n")
