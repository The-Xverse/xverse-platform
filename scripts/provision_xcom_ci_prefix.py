#!/usr/bin/env python3
"""Reconstruct the reviewed Jammy prefix for the E-38 hosted verification."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from xcom_dependency_preflight import (
    LOCK_DOCUMENT_SECTIONS,
    PACKAGE_LOCK,
    _level_two_markdown_sections,
    _package_table_rows,
    validate_dependency_lock_document,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for archives and extracted prefix")
    options = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    lock = (root / "docs/engineering/xcom/dependency-lock.md").read_text(encoding="utf-8")
    findings = validate_dependency_lock_document(lock)
    if findings:
        raise SystemExit(f"The checked-in X-COM dependency lock is invalid: {findings}")
    sections = _level_two_markdown_sections(lock)
    rows, _ = _package_table_rows(sections[LOCK_DOCUMENT_SECTIONS[0]])

    output = options.output.resolve()
    output.mkdir(mode=0o700)
    packages = output / "packages"
    prefix = output / "prefix"
    packages.mkdir()
    prefix.mkdir()
    manifest = []
    for spec in sorted(PACKAGE_LOCK, key=lambda spec: spec.file):
        url = rows[spec.file][-1].strip("`")
        archive = packages / spec.file
        subprocess.run([
            "curl", "--fail", "--silent", "--show-error", "--location", "--retry", "3",
            "--connect-timeout", "20", "--max-time", "180", "--proto", "=https",
            "--proto-redir", "=https", "--output", str(archive), url,
        ], check=True)
        with archive.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if archive.stat().st_size != spec.size or digest != spec.sha256:
            raise SystemExit(f"Public archive does not match the admitted X-COM lock: {spec.file}")
        manifest.append({"file": spec.file, "sha256": digest, "size": spec.size})

    for record in manifest:
        subprocess.run(["dpkg-deb", "-x", str(packages / record["file"]), str(prefix)], check=True)
    (packages / "package-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Reconstructed the admitted X-COM prefix from {len(manifest)} verified archives.")


if __name__ == "__main__":
    main()
