"""Validate the assembled-platform run before preparing its repository evidence."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


def digest(path):
    with path.open("rb") as stream:
        return "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text())


run, prior_hdk, worktree = map(Path, sys.argv[1:])
decision = read_json(run.parent / "acceptance-decision.json")
test_identity = decision["integration"]
candidate = (run / "candidate-before.txt").read_text().splitlines()
assert candidate == (run / "candidate-after.txt").read_text().splitlines()
assert candidate == [
    test_identity["platformAssembled"], test_identity["platformAssembledTree"],
    test_identity["platformMainBefore"], "",
]
for step in ("native-configure", "native-build", "platform-pytest", "hdk-rebuild", "studio-pytest", "combined"):
    assert (run / f"{step}.exit").read_text().strip() == "0", step
assert (run / "temporary-survivors.txt").read_text().strip() == "0"
verdict = read_json(run / "verdict.json")
assert verdict["verdict"] == "valid"
assert verdict["busySamples"] == verdict["samplesAbove8"] == 0
assert verdict["samples"] > 0

cases = list(ET.parse(run / "platform-junit.xml").iter("testcase"))
assert len(cases) == 207
assert all(not any(node.tag in {"failure", "error", "skipped"} for node in case) for case in cases)

studio = (run / "studio-candidate-before.txt").read_text().splitlines()
assert studio == (run / "studio-candidate-after.txt").read_text().splitlines()
assert studio == [
    test_identity["studioAssembled"], test_identity["studioAssembledTree"], test_identity["studioMainBefore"], "",
]
studio_cases = list(ET.parse(run / "studio-junit.xml").iter("testcase"))
assert len(studio_cases) == 6 and all(not len(case) for case in studio_cases)
selected = (run / "studio-selection.txt").read_text().splitlines()
assert {case.get("name") for case in studio_cases} == {item.split("::")[-1] for item in selected}
assert (run / "studio-temporary-survivors.txt").read_text().strip() == "0"

hdk = run / "m55-apb3-reference-hdk-1.1.0"
manifest_path = hdk / "hdk-manifest.json"
manifest = read_json(manifest_path)
prior_manifest = read_json(prior_hdk / "hdk-manifest.json")
assert manifest["platformRevision"] == candidate[0]
assert manifest["version"] == "1.1.0"
unchanged_fields = set(manifest) - {"platformRevision"}
assert set(manifest) == set(prior_manifest)
assert all(manifest[key] == prior_manifest[key] for key in unchanged_fields)
members = {}
for entry in manifest["files"]:
    path = hdk / entry["path"]
    assert path.stat().st_size == entry["sizeBytes"]
    assert digest(path) == entry["sha256"]
    members[entry["path"]] = {"sizeBytes": entry["sizeBytes"], "sha256": entry["sha256"]}
assert len(members) == len(manifest["files"])
assert {path.relative_to(hdk).as_posix() for path in hdk.rglob("*") if path.is_file()} == {
    "hdk-manifest.json", *members,
}
trust_path = hdk.with_name(hdk.name + ".trust-candidate.json")
trust = read_json(trust_path)
assert len(trust["hdks"]) == 1
assert trust["hdks"][0]["manifestDigest"] == digest(manifest_path)
assert trust["hdks"][0]["modelSha256"] in {member["sha256"] for member in members.values()}

tree = subprocess.check_output(
    ["git", "-C", str(worktree), "rev-parse", "HEAD^{tree}"], text=True
).strip()
assert tree == candidate[1]
result = {
    "revision": candidate[0],
    "tree": candidate[1],
    "mainRefBeforeActivation": candidate[2],
    "studio": {
        "revision": studio[0], "tree": studio[1], "mainRefBeforeActivation": studio[2],
        "passed": len(studio_cases), "failed": 0, "errors": 0, "skipped": 0, "temporarySurvivors": 0,
    },
    "platform": {"passed": len(cases), "failed": 0, "errors": 0, "skipped": 0},
    "cleanBeforeAndAfter": True,
    "hostVerdict": verdict,
    "temporarySurvivors": 0,
    "hdk": {
        "version": manifest["version"],
        "sourceRevision": manifest["platformRevision"],
        "admittedBundle": manifest["derivedFrom"],
        "manifestDigest": digest(manifest_path),
        "trustCandidateDigest": digest(trust_path),
        "members": members,
        "comparisonWithDxRunHdk": "Every manifest field except platformRevision matches.",
    },
}
print(json.dumps(result, indent=2, sort_keys=True))
