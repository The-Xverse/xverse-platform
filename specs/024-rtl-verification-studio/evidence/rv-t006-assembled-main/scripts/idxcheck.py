import json, sys
SP = sys.argv[1]
t = json.load(open(SP + "/traceability.json")); a = json.load(open(SP + "/implementation-files.json"))
F = t["planned_files"]; A = a["files"]; rm = t["reverse_maps"]
errs = []
if not (len(F) == len(A) == t["counts"]["planned_files"]): errs.append(("count", len(F), len(A), t["counts"]["planned_files"]))
for i, (f, e) in enumerate(zip(F, A)):
    if f["id"] != f"FILE-{i+1:03d}": errs.append(("id", i, f["id"]))
    for k1, k2 in [("repository","repository"),("path","path"),("action","action"),("task_ids","tasks"),("allowlist_reason","reason")]:
        if f[k1] != e[k2]: errs.append(("mismatch", f["id"], k1))
    req = sorted({r for tk in f["task_ids"] for r in rm["task_to_requirements"][tk]})
    if f["requirement_ids"] != req: errs.append(("req-rule", f["id"], f["path"], f["requirement_ids"], req))
    cases = sorted({c for c, ts in rm["case_to_tasks"].items() if set(ts) & set(f["task_ids"])})
    if f["kind"] != "test" and f["acceptance_case_ids"] != cases: errs.append(("case-rule-nontest", f["id"], f["path"], f["acceptance_case_ids"], cases))
    if f["kind"] == "test" and not set(f["acceptance_case_ids"]) <= set(cases): errs.append(("test-case-not-in-task-cases", f["id"], f["path"], f["acceptance_case_ids"], cases))
taskids = {x["id"] for x in t["tasks"]}; reqids = {x["id"] for x in t["requirements"]}; caseids = {x["id"] for x in t["acceptance_cases"]}
for f in F:
    if not set(f["task_ids"]) <= taskids: errs.append(("unknown-task", f["id"]))
    if not set(f["requirement_ids"]) <= reqids: errs.append(("unknown-req", f["id"]))
    if not set(f["acceptance_case_ids"]) <= caseids: errs.append(("unknown-case", f["id"]))
# reverse maps
if rm["path_to_file"] != {f'{f["repository"]}:{f["path"]}': f["id"] for f in F}: errs.append("path_to_file")
if rm["file_to_tasks"] != {f["id"]: f["task_ids"] for f in F}: errs.append("file_to_tasks")
if rm["file_to_requirements"] != {f["id"]: f["requirement_ids"] for f in F}: errs.append("file_to_requirements")
if rm["file_to_cases"] != {f["id"]: f["acceptance_case_ids"] for f in F}: errs.append("file_to_cases")
for tk in taskids:
    exp = [f["id"] for f in F if tk in f["task_ids"]]
    if rm["task_to_files"].get(tk, []) != exp: errs.append(("task_to_files", tk))
    tt = [x for x in t["tasks"] if x["id"] == tk][0]
    if tt.get("planned_file_ids") != exp: errs.append(("task.planned_file_ids", tk))
for r in reqids:
    exp = [f["id"] for f in F if r in f["requirement_ids"]]
    if rm["requirement_to_files"].get(r, []) != exp: errs.append(("requirement_to_files", r))
for c in t["acceptance_cases"]:
    exp = [f["id"] for f in F if f["kind"] == "test" and c["id"] in f["acceptance_case_ids"]]
    if c.get("planned_test_file_ids") != exp: errs.append(("case.planned_test_file_ids", c["id"], c.get("planned_test_file_ids"), exp))
paths = [(e["repository"], e["path"]) for e in A]
if len(paths) != len(set(paths)): errs.append("dup paths")
print("ERRORS", len(errs))
for e in errs: print(e)
for f in F[84:] + [F[30]]:
    print(f["id"], f["path"], f["task_ids"], f["kind"], f["requirement_ids"], f["acceptance_case_ids"], f.get("status"), f.get("verification_status"))
print([ (e["path"], e.get("amendment")) for e in A if e.get("amendment")])
import hashlib
h = hashlib.sha256(open(SP + "/implementation-files.json","rb").read()).hexdigest()
print("allowlist hash", h, "pointer", t["canonical_authority"]["allowlist_sha256"], "EQUAL" if h == t["canonical_authority"]["allowlist_sha256"] else "MISMATCH")
