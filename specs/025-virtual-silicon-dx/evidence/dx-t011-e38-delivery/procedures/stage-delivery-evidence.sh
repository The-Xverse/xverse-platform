#!/usr/bin/env bash
# Seal the accepted E-38 integration verification after the owned run succeeds.
set -euo pipefail
export VSDX_ROOT
VSDX_ROOT="$(realpath "$1")"
scratch="$VSDX_ROOT/scratch/dx-t011-paired-e38/delivery-20261204"
run="$scratch/run"
kit="$VSDX_ROOT/scratch/dx-t011-paired-e38/kit"
platform="$VSDX_ROOT/worktrees/platform-dx-main-verify"
studio="$VSDX_ROOT/worktrees/studio-main-dx"
sealed="$scratch/sealed"
prior_hdk="$platform/build/paired-dx-hdk/m55-apb3-reference-hdk-1.1.0"
mkdir "$sealed" "$sealed/run" "$sealed/procedures"
python3 -I "$scratch/check-assembled-pair.py" "$run" "$prior_hdk" "$platform" > "$sealed/assembled-main.json"
cp "$scratch/acceptance-decision.json" "$sealed/"
cp "$scratch/run-assembled-pair.sh" "$scratch/check-assembled-pair.py" "$scratch/stage-delivery-evidence.sh" "$sealed/procedures/"
cp "$run"/*.txt "$run"/*.log "$run"/*.exit "$run"/*.json "$run"/*.xml "$run"/*.sha256 "$sealed/run/"
python3 -I "$kit/sanitize.py" "$sealed"/run/*
cp "$run/m55-apb3-reference-hdk-1.1.0/hdk-manifest.json" \
   "$run/m55-apb3-reference-hdk-1.1.0.trust-candidate.json" "$sealed/run/"
python3 -I - "$sealed" "$studio" <<'PY'
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

stage, studio = map(Path, sys.argv[1:])
accepted = studio / "evidence/studio/003-virtual-silicon-dx/dx-t011-paired-e38"
verification = accepted / "provenance/pair-comparison.json"
assert verification.is_file()
outcome_path = stage / "assembled-main.json"
outcome = json.loads(outcome_path.read_bytes())
for path in stage.rglob("*.json"):
    json.loads(path.read_bytes())
for path in stage.rglob("*.xml"):
    ET.parse(path)

for name, key in (
    ("hdk-manifest.json", "manifestDigest"),
    ("m55-apb3-reference-hdk-1.1.0.trust-candidate.json", "trustCandidateDigest"),
):
    digest = hashlib.sha256((stage / "run" / name).read_bytes()).hexdigest()
    assert "sha256:" + digest == outcome["hdk"][key], key


def identities(path):
    return Counter(
        (case.get("classname"), case.get("name"))
        for case in ET.parse(path).iter("testcase")
    )


prior_xml, = (accepted / "run" / "platform").glob("attempt-*/platform-junit.xml")
assert identities(prior_xml) == identities(stage / "run/platform-junit.xml")
assert subprocess.check_output(
    ["git", "-C", str(studio), "rev-parse", "HEAD^{tree}"], text=True
).strip() == outcome["studio"]["tree"]
outcome["platform"]["caseIdentitiesMatchQualification"] = True
outcome["qualificationEvidence"] = {
    "commit": "910f17061682d9c0e5350e079c4f324c22cfedaf",
    "path": accepted.relative_to(studio).as_posix(),
    "manifestSha256": hashlib.sha256((accepted / "SHA256SUMS").read_bytes()).hexdigest(),
}
assert outcome["qualificationEvidence"]["manifestSha256"] == "f3968e90dc0d8901f03c1369db25e6a20e826dec6bc38e58f6629b051b84ced8"
outcome_path.write_text(json.dumps(outcome, indent=2, sort_keys=True) + "\n")
PY
cp "$scratch/evidence-README.md" "$sealed/README.md"
python3 -IB "$kit/privacy-scan.py" "$sealed" "$sealed/privacy-scan.txt"
(
  cd "$sealed"
  find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
  sha256sum --quiet -c SHA256SUMS
)
