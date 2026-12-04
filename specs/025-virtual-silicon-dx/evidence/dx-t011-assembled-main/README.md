# DX-T011 assembled platform main verification

This bundle records the exact accepted platform merge `3d16e4e61299ab43c6b855af9cfe0b3cbc1cea97` and the user acceptance of platform `49f946904041075025a83aa6bf2370173ba5eb0a` with Studio `26e7b033a6daea98fdf62f3ea5fb478c2cff548e`. See [the decision](acceptance-decision.json) and [the verification result](assembled-main.json).

| Check | Result |
| --- | --- |
| Merge | First parent is prior platform main `f6313b42639766540e73a7ed113c77ed52203ec1`. Second parent is the exact accepted feature head. The merge tree equals the accepted tree. `accepted-paths.tsv` enumerates 167 added paths in feature 025 and its Virtual HDK. |
| Platform | The DX-T011 r2 platform selection passed all 207 cases, with zero failures, errors or skips. Native configure and build passed. |
| HDK | The 1.1.0 rebuild used the admitted 024 M2 bundle and recorded the merge as its source revision. Every other manifest field matches the DX qualification HDK. The generated roster members match their recorded sizes and digests, and the trust candidate names the rebuilt manifest and model. |
| Host | The E-30/E-32 gate and E-34 window returned a valid verdict. The exact sample range and loads are in `run/verdict.json` and the raw sample record. The run released its reservation and reported zero temporary survivors. |
| Studio | Exact accepted Studio 003 head retained on its feature branch. Paired assembled-main verification awaits the separate Studio lineage decision and the Studio main assembly. |

The test ran offline in a detached worktree from a frozen platform lock with Python 3.13.13 and pytest 9.0.2. The exact run script, selectors, tool versions, resolved environment, selected input hashes, command exits and bounded logs are retained here. The script sources the local DX environment and reuses the E-30/E-32/E-34 gate and reservation procedures from the hash-locked Studio DX-T011 r2 evidence under `evidence/studio/003-virtual-silicon-dx/dx-t011-r2/procedures/`. Setup used `uv sync --frozen --offline --python 3.13.13` followed by `uv pip install --offline --python .venv/bin/python 'pytest==9.0.2'`. The run invocation was `setsid --wait bash run-platform.sh <build-root> <isolated-platform-worktree> <new-output-directory> <merge-sha>`. Verification of the run and HDK used `python3 -I check-run.py <output-directory> <prior-DX-HDK> <isolated-platform-worktree>`.

The model recommendations for integration were Sol at high effort for the merge and Sol at medium effort for platform verification. The evidence records the run and leaves the original counted-pair results under their own identity. `SHA256SUMS` covers the retained files. The privacy scan accompanies the sanitized logs.
