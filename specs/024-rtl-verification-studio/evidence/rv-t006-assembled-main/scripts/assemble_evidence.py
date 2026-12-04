#!/usr/bin/env python3
"""Copy the RV-T006 assembled-main run into a sanitized, hashed evidence bundle.

Usage: assemble_evidence.py RUN DEST

Redaction (A-002 §9 rule, applied after every verdict was computed): host paths become <platform>, <studio>,
<out>, <scratch>, <toolchains>, <build-root>, <pyenv>, <cache>, <home>; account names <user>; e-mail addresses
<email>; JUnit hostname attributes host-redacted; process IDs <pid>. Console logs above 256 KiB keep their first and
last 96 KiB (bounded); the original SHA-256 and size are recorded in INDEX.json.
"""
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = os.environ["VSDX_ROOT"]
RUN, DEST = Path(sys.argv[1]), Path(sys.argv[2])
I = f"{ROOT}/worktrees/platform-main-integration"
S = f"{ROOT}/worktrees/studio-002"
HOME = os.path.expanduser("~")
USER = os.path.basename(HOME)
SUBS = [(str(RUN), "<out>"), (I, "<platform>"), (S, "<studio>"), (f"{ROOT}/scratch", "<scratch>"),
        (f"{ROOT}/toolchains", "<toolchains>"), (f"{ROOT}/cache", "<cache>"), (ROOT, "<build-root>"),
        (f"{HOME}/.pyenv", "<pyenv>"), (f"{HOME}/.cache", "<cache>"), (f"{HOME}/.local", "<home>/.local"),
        (HOME, "<home>")]
LIMIT, KEEP = 256 * 1024, 96 * 1024
TEXT = {".txt", ".log", ".json", ".jsonl", ".xml", ".md", ""}
index = []


def scrub(text, xml=False):
    for old, new in SUBS:
        text = text.replace(old, new.replace("<", "&lt;").replace(">", "&gt;") if xml else new)
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "<email>", text)
    text = re.sub(rf"\b{re.escape(USER)}\b", "<user>", text)
    for name in filter(None, os.environ.get("REDACT_NAMES", "").split(",")):  # further account names
        text = re.sub(rf"\b{re.escape(name)}\b", "<user>", text)
    text = re.sub(r'(?i)(\bpids?\b["\']?\s*[:=]\s*\[?\s*)\d+', r"\g<1><pid>", text)
    text = re.sub(r"(?i)(\bpid\s+)\d+", r"\g<1><pid>", text)
    if xml:
        text = re.sub(r'hostname="[^"]*"', 'hostname="host-redacted"', text)
    return text


def copy(src, rel):
    dst = DEST / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    raw = src.read_bytes()
    entry = {"path": rel, "originalSha256": "sha256:" + hashlib.sha256(raw).hexdigest(), "originalSize": len(raw)}
    if src.suffix in TEXT:
        text = scrub(raw.decode(errors="replace"), xml=src.suffix == ".xml")
        data = text.encode()
        if src.name == "console.log" and len(data) > LIMIT:
            data = data[:KEEP] + b"\n[... bounded: middle omitted, see originalSha256/originalSize ...]\n" + data[-KEEP:]
            entry["bounded"] = True
    else:
        data = raw
    dst.write_bytes(data)
    entry["retainedSha256"] = "sha256:" + hashlib.sha256(data).hexdigest()
    index.append(entry)


DEST.mkdir(parents=True, exist_ok=True)
for path in sorted(RUN.rglob("*")):
    rel = path.relative_to(RUN).as_posix()
    if not path.is_file() or rel.startswith(("tmp-", "sdk-native-build/")) or "/tmp/" in f"/{rel}":
        continue
    copy(path, rel)
(DEST / "INDEX.json").write_text(json.dumps(index, indent=1) + "\n")
