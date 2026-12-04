#!/usr/bin/env bash
set -euo pipefail
export VSDX_ROOT
VSDX_ROOT=$(realpath -- "$1")
scratch="$VSDX_ROOT/scratch/dx-t011-paired-e38"
studio="$VSDX_ROOT/worktrees/studio-main-dx"
baseline="$VSDX_ROOT/worktrees/studio-dx/evidence/studio/003-virtual-silicon-dx/dx-t011-r2"
rel="evidence/studio/003-virtual-silicon-dx/dx-t011-paired-e38"
bundle="$studio/$rel"
verification="$scratch/review-replay"
mkdir "$verification"
cd "$studio"
tested=a55f73fb0e1322e20213c4573b227aef0cdf5475
evidence=$(git rev-parse HEAD)
test "$(git rev-parse "$evidence^")" = "$tested"
git diff-tree --no-commit-id --name-only -r "$evidence" > "$verification/evidence-paths.txt"
python3 -I - "$bundle" "$verification/evidence-paths.txt" "$rel" <<'PY'
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
bundle, changed, rel = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
want = set((bundle / "SHA256SUMS").read_text().splitlines())
listed = {line.split(maxsplit=1)[1].removeprefix("./") for line in want}
files = {path.relative_to(bundle).as_posix() for path in bundle.rglob("*") if path.is_file()}
assert files == listed | {"SHA256SUMS"}
assert set(changed.read_text().splitlines()) == {f"{rel}/{file}" for file in files}
counts = {ext: 0 for ext in (".xml", ".json", ".jsonl")}
for relative in sorted(files):
    path = bundle / relative
    if path.suffix not in counts:
        continue
    counts[path.suffix] += 1
    if path.suffix == ".xml":
        ET.parse(path)
    elif path.suffix == ".json":
        json.loads(path.read_bytes())
    else:
        for line in path.read_bytes().splitlines():
            if line.strip():
                json.loads(line)
print("Manifest scope and structured files verified.", len(listed), counts)
PY
(cd "$bundle" && sha256sum --quiet -c SHA256SUMS)
python3 -I "$bundle/procedures/tracked-check.py" "$evidence" "$rel" "evidence/studio/003-virtual-silicon-dx/dx-t011-paired-e37b" > "$verification/tracked-replay.txt"
python3 -I "$bundle/procedures/audit-run.py" "$bundle/run" "$bundle/procedures" > "$verification/terminal-audit.json"
cmp "$verification/terminal-audit.json" "$bundle/provenance/terminal-audit.json"
python3 -I "$scratch/check-qualification.py" "$bundle/run" "$baseline" "$verification/terminal-audit.json" > "$verification/pair-comparison.json"
cmp "$verification/pair-comparison.json" "$bundle/provenance/pair-comparison.json"
python3 -IB "$bundle/procedures/privacy-scan.py" "$bundle" "$verification/privacy-scan.txt" > "$verification/privacy.stdout"
sha256sum "$bundle/SHA256SUMS" "$verification/terminal-audit.json" "$verification/pair-comparison.json"
git rev-parse "$tested^{tree}" "$evidence" "refs/heads/main"
git -C "$VSDX_ROOT/worktrees/platform-dx-main-verify" rev-parse HEAD 'HEAD^{tree}' refs/heads/main
cat "$verification/tracked-replay.txt" "$verification/privacy.stdout"
