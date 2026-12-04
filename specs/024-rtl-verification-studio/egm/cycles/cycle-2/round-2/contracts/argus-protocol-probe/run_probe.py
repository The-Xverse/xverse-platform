"""Retain bounded logs and exact invocation/source metadata for probe.py only."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import zipfile


SDK_REVISION = "7e6f91e385f836f0f0e944b8c830aee930f5c771"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk-root", type=Path, required=True)
    parser.add_argument("--baseline-repo", type=Path, required=True)
    parser.add_argument("--work-root", type=Path, required=True)
    args = parser.parse_args()
    sdk, repo, work = (p.resolve() for p in (args.sdk_root, args.baseline_repo, args.work_root))
    if work.exists():
        parser.error("work root must be fresh")
    target = Path(__file__).resolve().parent
    probe = target / "probe.py"
    interpreter = Path(sys.executable)
    git = shutil.which("git")
    if not git:
        parser.error("git is required to verify exported SDK sources against selected baseline objects")
    subprocess.run([git, "cat-file", "-e", SDK_REVISION + "^{commit}"],
                   cwd=repo, check=True, capture_output=True)
    work.mkdir(parents=True)
    run_root = work / "observed-protocol-fixtures"
    argv = [str(interpreter), str(probe), "--sdk-root", str(sdk), "--output-root", str(run_root)]
    environment = dict(os.environ)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    started = datetime.now(timezone.utc).isoformat()
    before = time.monotonic_ns()
    timed_out = False
    try:
        result = subprocess.run(argv, cwd=repo, env=environment, capture_output=True, timeout=30)
        code, stdout, stderr = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        timed_out = True
        code, stdout, stderr = None, error.stdout or b"", error.stderr or b""
    finished = datetime.now(timezone.utc).isoformat()
    duration = time.monotonic_ns() - before
    stdout_path, stderr_path = target / "stdout.json", target / "stderr.log"
    stdout_path.write_bytes(stdout)
    stderr_path.write_bytes(stderr)
    verification = []
    observed = json.loads(stdout) if code == 0 else None
    if observed:
        verification_paths = sorted({item["path"] for item in observed["loadedSdkSources"].values()}
                                    | {"xdl/profiles/experiment-lite-v0.1.schema.json"})
        for relative in verification_paths:
            reference = subprocess.run([git, "show", SDK_REVISION + ":" + relative],
                                       cwd=repo, check=True, capture_output=True).stdout
            actual = (sdk / relative).read_bytes()
            verification.append({"path": relative, "sha256": sha(actual),
                                 "baselineObjectSha256": sha(reference),
                                 "matchesSelectedBaseline": actual == reference})
    metadata = {}
    for package in ("jsonschema", "referencing", "ruamel.yaml", "rpds-py", "attrs"):
        distribution = importlib.metadata.distribution(package)
        raw_metadata = distribution.read_text("METADATA")
        metadata[package] = {"version": distribution.version,
                             "metadataUtf8Sha256": sha(raw_metadata.encode()) if raw_metadata else None}
    archive = target / "observed-protocol-fixtures.zip"
    if run_root.exists():
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as stream:
            for path in sorted(run_root.rglob("*")):
                if path.is_file():
                    info = zipfile.ZipInfo(path.relative_to(run_root).as_posix(), (1980, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = 0o100600 << 16
                    stream.writestr(info, path.read_bytes())
    bound_inputs = [target.parent / "runtime-and-evidence.md", target.parent / "rtl-profile.schema.json",
                    target.parent / "reference-xdl/static-probe.py",
                    target.parent / "reference-xdl/static-probe.stdout.json"]
    bound_inputs += sorted((target.parent / "reference-xdl").glob("*.template.json"))
    receipt = {
        "schemaVersion": "1.0", "scope": "AUTHOR_ARGUS_PROTOCOL_ONLY_SYNTHETIC_NONEXECUTION",
        "runnerArgv": [str(interpreter), str(Path(__file__).resolve()), *sys.argv[1:]],
        "argv": argv, "workingDirectory": str(repo),
        "environmentOverrides": {"PYTHONDONTWRITEBYTECODE": "1"},
        "startedAt": started, "finishedAt": finished, "durationNs": str(duration),
        "timeoutSeconds": 30, "exitCode": code, "timedOut": timed_out, "cancelled": False,
        "python": {"executable": str(interpreter), "resolvedExecutable": str(interpreter.resolve()),
                   "executableSha256": sha(interpreter.read_bytes()), "version": sys.version,
                   "implementation": platform.python_implementation()},
        "host": {"system": platform.system(), "release": platform.release(),
                 "machine": platform.machine(), "platform": platform.platform()},
        "git": {"executable": git, "executableSha256": sha(Path(git).read_bytes()),
                "version": subprocess.run([git, "--version"], check=True, capture_output=True,
                                          text=True).stdout.strip(),
                "sourceVerificationArgvTemplate": [git, "show", SDK_REVISION + ":<relative source path>"]},
        "sdk": {"revision": SDK_REVISION, "kind": "exported-source-tree",
                "baselineRepository": str(repo), "sourceRoot": str(sdk),
                "verifiedFiles": verification,
                "allImportedSdkSourcesMatch": bool(verification) and all(item["matchesSelectedBaseline"]
                                                                           for item in verification)},
        "dependencies": metadata,
        "runnerSha256": sha(Path(__file__).read_bytes()), "probeSha256": sha(probe.read_bytes()),
        "boundInputs": {str(path.relative_to(repo)): sha(path.read_bytes()) for path in bound_inputs},
        "outputs": {"stdout": {"path": str(stdout_path), "sizeBytes": len(stdout), "sha256": sha(stdout)},
                    "stderr": {"path": str(stderr_path), "sizeBytes": len(stderr), "sha256": sha(stderr)},
                    "rawPublicStoreArchive": {"path": str(archive), "sizeBytes": archive.stat().st_size,
                                              "sha256": sha(archive.read_bytes())} if archive.exists() else None},
        "results": [{key: item[key] for key in ("name", "protocolCheck", "eventCount", "writerState",
                     "recordedEvidenceStatus", "assessedEvidenceStatus", "assessedEvidenceReasons")}
                    for item in observed["checks"]] if observed else [],
        "limitsOfClaim": ["Author protocol check only; not independent review",
                          "Real compiler/inspection/Argus APIs, synthetic hardware identities and artifact contents",
                          "No hardware capture/provenance schema or HAL result validation",
                          "No provider admission, native process, runtime permit, Studio task, or Windows execution",
                          "Argus complete is storage/causal completeness with zero obligations, not firmware PASS",
                          "RV-AC12 remains open; no live integration proof"],
    }
    original = json_bytes(receipt)
    (work / "receipt.original.json").write_bytes(original)
    replacements = {str(repo): "${PLAN_REPO_ROOT}", str(sdk): "${SDK_ROOT}",
                    str(work): "${PROBE_WORK_ROOT}",
                    str(interpreter.parent.parent): "${PYTHON_ENV}"}
    def portable(value):
        if isinstance(value, str):
            for prefix, replacement in sorted(replacements.items(), key=lambda pair: -len(pair[0])):
                value = value.replace(prefix, replacement)
            return value
        if isinstance(value, list):
            return [portable(item) for item in value]
        if isinstance(value, dict):
            return {key: portable(item) for key, item in value.items()}
        return value
    public_receipt = portable(receipt)
    public_receipt["portability"] = {
        "originalRecordSha256": sha(original), "originalRecordSizeBytes": len(original),
        "originalRecordLocation": "${PROBE_WORK_ROOT}/receipt.original.json",
        "replacementLabels": sorted(replacements.values()),
        "rule": "Only local path prefixes replaced in receipt; stdout, stderr, source bytes and raw store archive unchanged",
    }
    (target / "receipt.json").write_bytes(json_bytes(public_receipt))
    success = code == 0 and receipt["sdk"]["allImportedSdkSourcesMatch"]
    print(json.dumps({"protocolCheck": "PASS" if success else "FAIL", "exitCode": code,
                      "timedOut": timed_out, "sourceFilesVerified": len(verification),
                      "allImportedSdkSourcesMatch": receipt["sdk"]["allImportedSdkSourcesMatch"],
                      "receiptSha256": sha((target / "receipt.json").read_bytes()),
                      "stdoutSha256": sha(stdout), "stderrSha256": sha(stderr),
                      "results": receipt["results"]}, indent=2))
    raise SystemExit(0 if success else 1)


if __name__ == "__main__":
    main()
