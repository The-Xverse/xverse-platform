"""Apply A-002 section 10 (stdlib only).

Usage: python3 index_updates.py <spec dir> [--noop]
Rewrites implementation-files.json, traceability.json, START_HERE.md and egm/review-status.json in place
(run on a scratch copy). --noop applies no A-002 change and must reproduce the two JSON indexes byte-identically.
"""
import hashlib
import json
import sys
from pathlib import Path

spec = Path(sys.argv[1])
NOOP = len(sys.argv) > 2 and sys.argv[2] == "--noop"
NEW = [
    ("tests/contract/test_profiles.py", ["STV-T001"], "test", ["RV-AC02"],
     "A-002 A2-E1 only: eighth profile count, RTL schema source, rtl-verification maturity."),
    ("tests/integration/test_model_roundtrip.py", ["STV-T001"], "test", ["RV-AC02"],
     "A-002 A2-E2 only: m55-rtl-reference branch selected by example ID asserting the measured invalid identities."),
    ("tests/integration/test_project_import.py", ["STV-T001"], "test", ["RV-AC02"],
     "A-002 A2-E3 only: renode.verilator declared scope/maturity and m55 validation sites."),
    ("tests/integration/test_project_inspection.py", ["STV-T001"], "test", ["RV-AC02"],
     "A-002 A2-E4 only: RTL lock in the lock map and in the ordered tamper statuses."),
    ("tests/integration/test_deployment_variants.py", ["STV-T001"], "test", ["RV-AC02"],
     "A-002 A2-E5 only: RTL namespace in the expected profile-ID set."),
    ("tests/platform/test_root_ownership.py", ["STV-T002"], "test", ["RV-AC04"],
     "A-002 A2-E6 only: launcher stub accepts and checks the owned anchor argument."),
    ("scripts/check_platform_compatibility.py", ["STV-T001"], "implementation_or_build_input", None,
     "A-002 A2-E7 only: seventh profile namespace and installed-distribution path classification."),
    ("docs/implementation/baseline.md", ["RV-T001", "STV-T001"], "implementation_or_build_input", None,
     "A-002 A2-E9 and S-R only: platform pin row and provenance paragraph; the pin moves with the other witnesses."),
    ("docs/user/autoverse-from-scratch.md", ["RV-T001"], "implementation_or_build_input", None,
     "A-002 S-R only: replace the five blocks G1-G5 (pin, SDK publication, bridge source, install, handoff) per A-002 section 7.2 row 6."),
]
EXTEND = {
    "config/platform-compatibility.json": (None,
        " A-002 A2-E8: seventh xdl.profiles record and the studio.reference implementationDigest, recomputed per A-002 section 7.2 row 5."),
    "services/studio-api/src/xverse_studio/xdl/__init__.py": (["RV-T001", "STV-T001"],
        " RV-T001 (A-002 S-R): the PLATFORM_REVISION literal only, moved with the other pin witnesses."),
}

if NOOP:
    NEW, EXTEND = [], {}

allow_path = spec / "implementation-files.json"
trace_path = spec / "traceability.json"
allow = json.loads(allow_path.read_text())
trace = json.loads(trace_path.read_text())
files = trace["planned_files"]
assert len(allow["files"]) == len(files) == 84
existing = {(f["repository"], f["path"]) for f in allow["files"]}
task_req = trace["reverse_maps"]["task_to_requirements"]
task_cases = {}
for case, tasks in trace["reverse_maps"]["case_to_tasks"].items():
    for task in tasks:
        task_cases.setdefault(task, set()).add(case)

for entry, planned in zip(allow["files"], files):
    if entry["repository"] == "xverse-studio" and entry["path"] in EXTEND:
        tasks, suffix = EXTEND[entry["path"]]
        entry["reason"] += suffix
        entry["amendment"] = "A-002"
        planned["allowlist_reason"] = entry["reason"]
        if tasks:
            entry["tasks"] = tasks
            planned["task_ids"] = tasks
            planned["requirement_ids"] = sorted({r for t in tasks for r in task_req[t]})
            planned["acceptance_case_ids"] = sorted({c for t in tasks for c in task_cases.get(t, ())})

number = len(files)
for path, tasks, kind, cases, reason in NEW:
    assert ("xverse-studio", path) not in existing, path
    number += 1
    file_id = f"FILE-{number:03d}"
    action = "modify"
    allow["files"].append({"repository": "xverse-studio", "path": path, "action": action, "tasks": tasks,
                           "reason": reason, "amendment": "A-002"})
    files.append({"id": file_id, "repository": "xverse-studio", "path": path, "action": action, "task_ids": tasks,
                  "kind": kind, "status": "PLANNED", "allowlist_ref": "implementation-files.json",
                  "allowlist_reason": reason,
                  "requirement_ids": sorted({r for t in tasks for r in task_req[t]}),
                  "acceptance_case_ids": cases if cases is not None else sorted({c for t in tasks for c in task_cases.get(t, ())}),
                  "verification_status": "NOT_RUN", "execution_evidence_ids": []})

# Rebuild every file-derived reverse map and per-task/per-case file lists from planned_files.
rm = trace["reverse_maps"]
rm["path_to_file"] = {f'{f["repository"]}:{f["path"]}': f["id"] for f in files}
rm["file_to_tasks"] = {f["id"]: f["task_ids"] for f in files}
rm["file_to_requirements"] = {f["id"]: f["requirement_ids"] for f in files}
rm["file_to_cases"] = {f["id"]: f["acceptance_case_ids"] for f in files}
task_files, req_files = {}, {}
for f in files:
    for t in f["task_ids"]:
        task_files.setdefault(t, []).append(f["id"])
    for r in f["requirement_ids"]:
        req_files.setdefault(r, []).append(f["id"])
rm["task_to_files"] = {t: task_files.get(t, []) for t in rm["task_to_files"]}
rm["requirement_to_files"] = {r: req_files.get(r, []) for r in rm["requirement_to_files"]}
for task in trace["tasks"]:
    task["planned_file_ids"] = task_files.get(task["id"], [])
for case in trace["acceptance_cases"]:
    case["planned_test_file_ids"] = [f["id"] for f in files if f["kind"] == "test" and case["id"] in f["acceptance_case_ids"]]
trace["counts"]["planned_files"] = len(files)
assert len(allow["files"]) == len(files) == (84 if NOOP else 93)

allow_bytes = (json.dumps(allow, indent=2, ensure_ascii=False) + "\n").encode()
if not NOOP:
    # The traceability index binds the allowlist by hash; it must name the allowlist it indexes.
    trace["canonical_authority"]["allowlist_sha256"] = hashlib.sha256(allow_bytes).hexdigest()
allow_path.write_bytes(allow_bytes)
trace_path.write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n")

if not NOOP:
    start = spec / "START_HERE.md"
    old = "**84 caminhos de produção permitidos e 24 casos NOT_RUN**"
    new = "**93 caminhos de produção permitidos (84 + 9 da emenda A-002) e 24 casos NOT_RUN**"
    text = start.read_text()
    assert text.count(old) == 1
    start.write_text(text.replace(old, new))
    # Current-state pointer only; the converged review record and its hashes stay historical.
    status = spec / "egm" / "review-status.json"
    old = '"currentContentMatchesReviewedSet": true,'
    text = status.read_text()
    assert text.count(old) == 1
    status.write_text(text.replace(old, '"currentContentMatchesReviewedSet": false,'))
