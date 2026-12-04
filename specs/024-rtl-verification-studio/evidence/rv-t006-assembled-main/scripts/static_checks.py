#!/usr/bin/env python3
"""RV-T006 assembled-main static checks (no test execution). Usage: static_checks.py OUT

Platform (merged tree, integration worktree I): merge identity, tree equality with F/accepted head, exclusion of
unaccepted DX work, allowlist consistency (idxcheck) and path coverage.
Studio (accepted head, read-only): head rule, SDK pin = F in source/config/lock, installed SDK commit = F,
F ancestor of the merged platform commit.
Writes OUT/static-checks.json; exit 0 only when every check passes.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ["VSDX_ROOT"])
I = ROOT / "worktrees" / "platform-main-integration"
S = ROOT / "worktrees" / "studio-002"
F = "6b8c536715af8a978615fcfba9638855fc137e21"
ACCEPTED_PLATFORM = "2b229f9f5957fff5c339f0685e2b8648aca63bf3"
PRESENTED_PLATFORM = "1eff30a173b26b69beb3fa3c06abcbc006bf8281"
STUDIO_ACCEPTED = "2ff1bbaab28df523eb2ef686c3ec1318f0fe23a6"
STUDIO_CODE = "18e26bcb8b67c4ed910be87074672d2ce8d3864f"
MAINT = "7e6f91e385f836f0f0e944b8c830aee930f5c771"
SPECS = "specs/024-rtl-verification-studio/"


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.returncode, r.stdout


def lines(repo, *args):
    return [x for x in git(repo, *args)[1].splitlines() if x]


def anc(repo, a, b):
    return git(repo, "merge-base", "--is-ancestor", a, b)[0] == 0


out = Path(sys.argv[1])
res, ok = {}, True


def check(name, passed, **facts):
    global ok
    res[name] = {"pass": bool(passed), **facts}
    ok = ok and bool(passed)


merged = git(I, "rev-parse", "HEAD")[1].strip()
parents = git(I, "rev-list", "--parents", "-n1", "HEAD")[1].split()[1:]
main = git(I, "rev-parse", "main")[1].strip()
base = git(I, "merge-base", main, ACCEPTED_PLATFORM)[1].strip()
check("merge-identity", parents == [main, ACCEPTED_PLATFORM] and git(I, "status", "--porcelain")[1] == "",
      merged=merged, parents=parents, mergeBase=base, worktreeClean=git(I, "status", "--porcelain")[1] == "")
touched = lines(I, "diff", "--name-only", base, ACCEPTED_PLATFORM)
code_paths = [p for p in touched if not p.startswith(SPECS)]
diff_f = lines(I, "diff", "--name-only", merged, F, "--", *code_paths) if code_paths else []
check("tree-equals-F-for-candidate-code-paths", not diff_f, candidatePaths=len(touched), codePaths=len(code_paths),
      differingFromF=diff_f)
check("specs-records-equal-accepted-head", not lines(I, "diff", "--name-only", merged, ACCEPTED_PLATFORM, "--", SPECS))
check("accepted-head-rule", not [p for p in lines(I, "diff", "--name-only", F, ACCEPTED_PLATFORM) if not p.startswith(SPECS)]
      and anc(I, F, PRESENTED_PLATFORM) and anc(I, PRESENTED_PLATFORM, ACCEPTED_PLATFORM),
      note="accepted head = presented head 1eff30a17 + records-only acceptance commit; both specs-only descendants of F")
main_side = set(lines(I, "diff", "--name-only", base, main))
check("merged-equals-main-outside-candidate-paths",
      not [p for p in lines(I, "diff", "--name-only", main, merged) if p not in set(touched)]
      and not (main_side & set(touched)), mainSidePaths=len(main_side), overlap=sorted(main_side & set(touched)))
dx_only = set(lines(I, "rev-list", "feature/virtual-silicon-dx", "^" + ACCEPTED_PLATFORM, "^" + main))
in_merge = set(lines(I, "rev-list", merged)) & dx_only
check("no-unaccepted-dx-work", not in_merge and not [p for p in lines(I, "ls-tree", "-r", "--name-only", merged, "specs/")
                                                       if p.startswith("specs/025-")],
      dxOnlyCommits=len(dx_only), dxOnlyInMerge=len(in_merge),
      newCommitsInMerge=len(lines(I, "rev-list", merged, "^" + main)) - 1)
# allowlist consistency (the STV-T010 idxcheck) and path coverage
idx = subprocess.run([sys.executable, "-I", str(ROOT / "scratch/a002-review-r3/tools/idxcheck.py"), str(I / SPECS.rstrip("/"))],
                     capture_output=True, text=True)
(out / "idxcheck.log").write_text(idx.stdout + idx.stderr)
errors = re.search(r"^ERRORS (\d+)$", idx.stdout, re.M)
check("allowlist-consistency", idx.returncode == 0 and errors and errors.group(1) == "0" and " EQUAL" in idx.stdout,
      exit=idx.returncode, errors=errors.group(1) if errors else None, hashPointer="EQUAL" if " EQUAL" in idx.stdout else "MISMATCH")
allow = json.loads((I / SPECS / "implementation-files.json").read_text())
platform_allow = {e["path"] for e in allow["files"] if e["repository"] == "xverse-platform"}
maint_paths = set(lines(I, "diff", "--name-only", MAINT + "^", MAINT))
outside = sorted(p for p in code_paths if p not in platform_allow)
check("allowlist-path-coverage", set(outside) <= maint_paths and anc(I, MAINT, F) and not anc(I, MAINT, main),
      codePaths=len(code_paths), allowlisted=len(code_paths) - len(outside), outsideAllowlist=outside,
      outsideAllowlistOrigin=f"baseline maintenance successor {MAINT} (024 selected platform candidate; ancestor of F; not on main)")
# Studio side
shead = git(S, "rev-parse", "HEAD")[1].strip()
branch = git(S, "rev-parse", "refs/heads/accepted/002-hardware-verification-workbench")[1].strip()
check("studio-accepted-head", shead == STUDIO_ACCEPTED == branch and git(S, "status", "--porcelain")[1] == ""
      and not lines(S, "diff", "--name-only", STUDIO_CODE, shead, "--", ".", ":!evidence", ":!specs"),
      head=shead, acceptedBranch=branch)
pin_src = re.search(r'^PLATFORM_REVISION = "([0-9a-f]{40})"', (S / "services/studio-api/src/xverse_studio/xdl/__init__.py").read_text(), re.M)
compat = json.loads((S / "config/platform-compatibility.json").read_text())
revs = sorted({compat["sourceRevisions"]["xverse-platform"]["revision"], compat["xdl"]["identity"]["revision"]})
lock_revs = sorted(set(re.findall(r"xverse-platform(?:\.git)?\?rev=([0-9a-f]{40})", (S / "uv.lock").read_text())
                   + re.findall(r"xverse-platform(?:\.git)?#([0-9a-f]{40})", (S / "uv.lock").read_text())))
du = list((S / ".venv/lib").glob("python3.*/site-packages/xverse_xdl-*.dist-info/direct_url.json"))
installed = json.loads(du[0].read_text())["vcs_info"]["commit_id"] if len(du) == 1 else None
check("studio-sdk-pin-resolves-to-F", pin_src and pin_src.group(1) == F and revs == [F] and lock_revs == [F]
      and installed == F and anc(I, F, merged),
      platformRevision=pin_src.group(1) if pin_src else None, compatibilityRevisions=revs, uvLockRevisions=lock_revs,
      installedSdkCommit=installed, fAncestorOfMergedMain=anc(I, F, merged))
(out / "static-checks.json").write_text(json.dumps({"pass": ok, "checks": res}, indent=1) + "\n")
print(json.dumps({"pass": ok, "failed": [k for k, v in res.items() if not v["pass"]]}))
sys.exit(0 if ok else 1)
