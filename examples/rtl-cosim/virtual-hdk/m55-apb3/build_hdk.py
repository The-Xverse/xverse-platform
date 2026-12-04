#!/usr/bin/env python3
"""Build the immutable virtual HDK data release ``xverse.virtual-hdk/1.0``.

Normative contract: specs/025-virtual-silicon-dx/contracts/hdk.md section 6.
Standard library only. The builder derives the release from the admitted M0
reference bundle, the formal host trust record that selects it, the pinned Renode
runtime and the committed HDK sources in this directory. It never builds, runs or
interprets bundle content and uses no network.

Step 6 is stricter than the porcelain check alone (025 DX-T003 successor r1, review X3-01): each
roster source is read once, its git blob id must equal the blob at platformRevision
(HDK_SOURCE_DIRTY otherwise), and exactly those bytes are parsed and copied; git runs without any
inherited GIT_* variable. Successor r2 (review X3-R2-01/02): git ignores replace refs, and no tracked
file of the directory may carry the skip-worktree or assume-unchanged index flag. Successor r3 (review
X3R3-01..03): git runs with an isolated configuration (empty HOME, no system/global config,
core.useReplaceRefs=false); the commit, every tree down to and below this directory and every blob are
read raw and re-hashed in Python; every tracked file of the directory (the builder included) must equal
its verified blob byte for byte, no untracked non-ignored file or link may exist, and the verified blob
bytes are published.

Success: exit 0 and exactly one stdout line
    {"hdkManifestDigest":"sha256:...","output":"<abs path>","trustCandidate":"<abs path>"}
Refusal: exit 3 (2 for HDK_USAGE), empty stdout, one stderr line "<CODE>: <reason>",
and nothing written.
"""

import argparse
import hashlib
import json
import os
import posixpath
import re
import secrets
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

MIB = 1024 * 1024
HERE = Path(__file__).resolve().parent
REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
SOURCE_DIRECTORY = "examples/rtl-cosim/virtual-hdk/m55-apb3"

SCHEMA_VERSION = "xverse.virtual-hdk/1.0"
TRUST_SCHEMA_VERSION = "xverse.virtual-hdk-trust/1.0"
TARGET_CONTRACT_ID = "urn:xverse:verification:m55-apb3-reference:v1"
FORMAL_TRUST_SCHEMA_VERSION = "xverse.rtl-host-trust/1.0"
DEFAULT_HDK_ID = "m55-apb3-reference-hdk"
OPERATOR_NOTE = "Candidate written by build_hdk.py; review before use."

RENODE_VERSION = "1.17.0"
# Equal to Studio installation.RENODE_ARCHIVE_SHA256; the archive itself is not measured.
RENODE_ARCHIVE_SHA256 = "sha256:4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f"
RENODE_LINKS = ({"path": "plugins/SystemCModule/lib/socket-cpp",
                 "target": "../../IntegrationLibrary/libs/socket-cpp"},)
RENODE_APPHOST = "renode"
INTEGRATION_PREFIX = "plugins/IntegrationLibrary/"

# Reviewed reference platform descriptions (024 build receipt templates).
PLATFORM_DIGESTS = {
    "platform.repl": "sha256:0b8057bddd1778191e0760dd9bce8eef2f6673f9a760ff4bcc2d60e3f0bfbd10",
    "platform-no-irq.repl": "sha256:cd07d01804212c6998a43751d9f6a0fa966198967da42e3968c67966ab73981e",
}

LIMITATIONS = [
    "Reference APB3 IP and memory map only; not a user SoC.",
    "Debug halt and MMIO semantics are qualified only by DX-AC09/DX-AC10 evidence.",
    "No SVD is shipped; peripheral views are intentionally unavailable.",
]

# (component, License: value) of LICENSE-NOTICES.md, in file order (hdk.md section 6.4).
NOTICE_SECTIONS = (
    ("Renode IntegrationLibrary", "MIT"),
    ("renode-verilator-integration", "MIT"),
    ("Verilator runtime", "LGPL-3.0-only OR Artistic-2.0"),
    ("X-Verse reference RTL and firmware", "Apache-2.0"),
)
NOTICE_PATH = "docs/LICENSE-NOTICES.md"

# Roster (hdk.md section 4): (role, release path, source kind, source name, cap bytes).
ROSTER = (
    ("license-notices", "docs/LICENSE-NOTICES.md", "source", "LICENSE-NOTICES.md", 64 * 1024),
    ("readme", "docs/README.md", "source", "README.md", 64 * 1024),
    ("c-header", "include/xverse_ref_ip.h", "source", "include/xverse_ref_ip.h", 64 * 1024),
    ("native-model", "model/libVtop.so", "bundle", "libVtop.so", 16 * MIB),
    ("platform-description-no-irq", "platform/platform-no-irq.repl", "bundle", "platform-no-irq.repl", 64 * 1024),
    ("platform-description", "platform/platform.repl", "bundle", "platform.repl", 64 * 1024),
    ("build-provenance", "provenance/build-receipt.json", "bundle", "build-receipt.json", MIB),
    ("source-provenance", "provenance/reference-provenance.json", "bundle", "reference-provenance.json", 64 * 1024),
)
ROSTER_TOTAL_LIMIT = 25165824
BUNDLE_TOTAL_LIMIT = 24 * MIB
BUNDLE_MANIFEST = "bundle-manifest.json"
BUNDLE_MANIFEST_LIMIT = MIB
FORMAL_TRUST_LIMIT = MIB
RELEASE_DIRECTORIES = ("docs", "include", "model", "platform", "provenance")

ALLOWED_NEEDED = frozenset({"libc.so.6", "libm.so.6", "libdl.so.2", "libpthread.so.0", "librt.so.1",
                            "libstdc++.so.6", "libgcc_s.so.1", "ld-linux-x86-64.so.2"})

DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
ZERO_DIGEST = "sha256:" + "0" * 64
REVISION = re.compile(r"[0-9a-f]{40}")
HDK_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
VERSION = re.compile(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})")
TRUST_ID = re.compile(r"[a-z0-9][a-z0-9.-]{0,63}")
FILE_PIN_PATH = re.compile(r"(?!/)(?!.*(?:^|/)\.\.?(?:/|$))[A-Za-z0-9_+.-]+(?:/[A-Za-z0-9_+.-]+)*")
MEMBER_NAME = re.compile(r"[A-Za-z0-9_+-][A-Za-z0-9_+.-]{0,127}")
LICENSE_EXPRESSION = re.compile(r"[A-Za-z0-9.+-]+( (AND|OR|WITH) [A-Za-z0-9.+-]+)*")

TRUST_BUILD_KEYS = ("sourceRevision", "dirtyDiffDigest", "bundleManifestDigest", "buildReceiptDigest",
                    "referenceProvenanceDigest", "firmwareDigest", "modelDigest", "rtlSourceDigest",
                    "traceCapability", "verificationReceiptDigest", "approvedToolIdentityDigest")


class Refusal(Exception):
    def __init__(self, code, reason):
        super().__init__(code, reason)
        self.code = code
        self.reason = reason


def refuse(code, reason):
    raise Refusal(code, reason)


def need(condition, code, reason):
    if not condition:
        refuse(code, reason)


# -- canonical identity (Studio storage.core.canonical) ---------------------------------

def canonical_bytes(value):
    """C(value): sorted keys, no whitespace, UTF-8, no trailing newline."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def bytes_digest(data):
    """H(bytes)."""
    return "sha256:" + hashlib.sha256(data).hexdigest()


def object_digest(value):
    """H(C(value))."""
    return bytes_digest(canonical_bytes(value))


def is_digest(value):
    return type(value) is str and DIGEST.fullmatch(value) is not None and value != ZERO_DIGEST


def is_revision(value):
    return type(value) is str and REVISION.fullmatch(value) is not None


def is_int(value, low, high):
    return type(value) is int and low <= value <= high


def is_pin_path(value):
    return (type(value) is str and FILE_PIN_PATH.fullmatch(value) is not None
            and len(value.encode("utf-8")) <= 240)


def closed(value, keys, code, reason):
    need(isinstance(value, dict) and set(value) == set(keys), code, reason)
    return value


class _Invalid(Exception):
    pass


def strict_json(data, code, reason):
    """Strict UTF-8 JSON: no BOM, duplicate keys, non-integer numbers, NaN/Infinity, lone surrogates."""
    need(not data.startswith(b"\xef\xbb\xbf"), code, reason + "-bom")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise _Invalid("duplicate-key")
            result[key] = value
        return result

    def reject(_text):
        raise _Invalid("number")

    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_float=reject,
                           parse_constant=reject)
    except _Invalid as error:
        refuse(code, reason + "-" + str(error))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        refuse(code, reason + "-syntax")
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            stack.extend(item.keys())
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
        elif isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeEncodeError:
                refuse(code, reason + "-unicode")
    return value


# -- descriptor-bound reads ---------------------------------------------------------------

def open_directory(path, code, reason):
    """Open a directory descriptor; the final component must not be a symbolic link."""
    try:
        return os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except FileNotFoundError:
        refuse(code, reason + "-missing")
    except NotADirectoryError:
        refuse(code, reason + "-not-directory")


def read_member(dir_fd, name, limit, code, reason, *, limit_code="HDK_LIMIT", lone=False, keep=True):
    """Read one regular file below `dir_fd` without following links.

    Returns (bytes-or-None, sizeBytes, sha256). Non-regular files and (with `lone`) hard-link
    aliases or world-writable files refuse with `code`; files above `limit` with `limit_code`.
    """
    try:
        info = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
    except FileNotFoundError:
        refuse(code, reason + "-missing")
    need(stat.S_ISREG(info.st_mode), code, reason + "-not-regular")
    if lone:
        need(info.st_nlink == 1, code, reason + "-hard-link")
        need(not info.st_mode & 0o002, code, reason + "-world-writable")
    need(info.st_size <= limit, limit_code, reason + "-limit")
    descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=dir_fd)
    try:
        opened = os.fstat(descriptor)
        need(stat.S_ISREG(opened.st_mode) and (opened.st_dev, opened.st_ino) == (info.st_dev, info.st_ino),
             code, reason + "-changed")
        hasher, chunks, size = hashlib.sha256(), [], 0
        while True:
            chunk = os.read(descriptor, min(MIB, limit + 1 - size))
            if not chunk:
                break
            size += len(chunk)
            need(size <= limit, limit_code, reason + "-limit")
            hasher.update(chunk)
            if keep:
                chunks.append(chunk)
        need(size == opened.st_size, code, reason + "-changed")
    finally:
        os.close(descriptor)
    return (b"".join(chunks) if keep else None), size, "sha256:" + hasher.hexdigest()


def read_path(path, limit, code, reason):
    path = Path(path)
    parent = open_directory(path.parent, code, reason + "-parent")
    try:
        return read_member(parent, path.name, limit, code, reason)
    finally:
        os.close(parent)


# -- step 2: bundle -----------------------------------------------------------------------

def read_bundle(bundle_root):
    code = "HDK_BUNDLE_MISMATCH"
    directory = open_directory(bundle_root, code, "bundle-root")
    try:
        manifest_bytes, _size, manifest_digest = read_member(directory, BUNDLE_MANIFEST, BUNDLE_MANIFEST_LIMIT,
                                                             code, "bundle-manifest")
        manifest = strict_json(manifest_bytes, code, "bundle-manifest")
        need(isinstance(manifest, dict) and isinstance(manifest.get("files"), list)
             and 1 <= len(manifest["files"]) <= 64, code, "bundle-manifest-files")
        caps = {source: cap for _role, _path, kind, source, cap in ROSTER if kind == "bundle"}
        members, total = {}, 0
        for item in manifest["files"]:
            need(isinstance(item, dict) and {"path", "sizeBytes", "sha256"} <= set(item), code,
                 "bundle-manifest-file")
            name = item["path"]
            need(type(name) is str and MEMBER_NAME.fullmatch(name) is not None and name != BUNDLE_MANIFEST
                 and name not in members, code, "bundle-manifest-path")
            need(is_int(item["sizeBytes"], 1, BUNDLE_TOTAL_LIMIT) and is_digest(item["sha256"]), code,
                 "bundle-manifest-pin")
            data, size, value = read_member(directory, name, caps.get(name, BUNDLE_TOTAL_LIMIT), code,
                                            "bundle-member")
            total += size
            need(total <= BUNDLE_TOTAL_LIMIT, "HDK_LIMIT", "bundle-total")
            need(size == item["sizeBytes"] and value == item["sha256"], code, "bundle-member-digest")
            members[name] = data
        need(all(source in members for source in caps), code, "bundle-roster-member-missing")
        need(is_digest(manifest.get("buildReceiptDigest"))
             and manifest["buildReceiptDigest"] == bytes_digest(members["build-receipt.json"]), code,
             "bundle-build-receipt-digest")
    finally:
        os.close(directory)
    return manifest_digest, members


# -- step 3: formal trust (024 xverse.rtl-host-trust/1.0, rules of Studio enrollment.parse_trust)

def parse_formal_trust(data):
    code = "HDK_TRUST_INVALID"
    document = closed(strict_json(data, code, "trust"), ("schemaVersion", "contractRef", "builds", "renode"),
                      code, "trust-fields")
    need(document["schemaVersion"] == FORMAL_TRUST_SCHEMA_VERSION, code, "trust-version")
    need(document["contractRef"] == TARGET_CONTRACT_ID, code, "trust-contract")
    builds = document["builds"]
    need(isinstance(builds, list) and 1 <= len(builds) <= 4, code, "trust-builds")
    for build in builds:
        closed(build, TRUST_BUILD_KEYS, code, "trust-build-fields")
        need(is_revision(build["sourceRevision"]) and build["dirtyDiffDigest"] is None, code, "trust-source")
        need(build["traceCapability"] in ("none", "vcd"), code, "trust-trace")
        need(all(is_digest(build[key]) for key in TRUST_BUILD_KEYS
                 if key not in ("sourceRevision", "dirtyDiffDigest", "traceCapability")), code, "trust-digest")
    manifests = [build["bundleManifestDigest"] for build in builds]
    need(manifests == sorted(set(manifests)), code, "trust-order")
    renode = closed(document["renode"], ("version", "archiveSha256", "closureDigest", "files", "links"),
                    code, "trust-runtime-fields")
    need(renode["version"] == RENODE_VERSION and renode["archiveSha256"] == RENODE_ARCHIVE_SHA256, code,
         "trust-runtime-version")
    files = renode["files"]
    need(isinstance(files, list) and 1 <= len(files) <= 4096, code, "trust-runtime-files")
    total = 0
    for item in files:
        closed(item, ("path", "sizeBytes", "sha256"), code, "trust-runtime-file")
        need(is_pin_path(item["path"]) and is_int(item["sizeBytes"], 0, 256 * MIB) and is_digest(item["sha256"]),
             code, "trust-runtime-file")
        total += item["sizeBytes"]
    paths = [item["path"] for item in files]
    need(paths == sorted(set(paths)) and total <= 1024 * MIB, code, "trust-runtime-order")
    need(renode["links"] == [dict(link) for link in RENODE_LINKS], code, "trust-runtime-links")
    need(is_digest(renode["closureDigest"])
         and renode["closureDigest"] == object_digest({"files": files, "links": renode["links"]}), code,
         "trust-closure-digest")
    return document


# -- step 5: runtime closure (rules of Studio installation.runtime_closure) --------------------

def runtime_closure(root):
    code = "HDK_RUNTIME_MISMATCH"
    files, links, directories = [], [], set()
    total = 0

    def walk(dir_fd, prefix, depth):
        nonlocal total
        need(depth <= 32, code, "runtime-tree-too-deep")
        for name in sorted(os.listdir(dir_fd)):
            relative = prefix + name
            info = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode):
                links.append({"path": relative, "target": os.readlink(name, dir_fd=dir_fd)})
                continue
            if stat.S_ISDIR(info.st_mode):
                need(name != "__pycache__", code, "runtime-mutable-cache")
                need(is_pin_path(relative), code, "runtime-path-unsupported")
                directories.add(relative)
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=dir_fd)
                try:
                    opened = os.fstat(child)
                    need((opened.st_dev, opened.st_ino) == (info.st_dev, info.st_ino), code,
                         "runtime-directory-changed")
                    walk(child, relative + "/", depth + 1)
                finally:
                    os.close(child)
                continue
            need(is_pin_path(relative), code, "runtime-path-unsupported")
            need(len(files) < 4096, code, "runtime-too-many-files")
            _data, size, value = read_member(dir_fd, name, 256 * MIB, code, "runtime-file", limit_code=code,
                                             lone=True, keep=False)
            total += size
            need(total <= 1024 * MIB, code, "runtime-too-large")
            files.append({"path": relative, "sizeBytes": size, "sha256": value})

    descriptor = open_directory(root, code, "runtime-root")
    try:
        walk(descriptor, "", 0)
    finally:
        os.close(descriptor)
    need(len(files) >= 1, code, "runtime-empty")
    need(links == [dict(link) for link in RENODE_LINKS], code, "runtime-links-differ")
    for link in links:
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(link["path"]), link["target"]))
        need(not resolved.startswith("../") and resolved != ".." and not resolved.startswith("/")
             and resolved in directories, code, "runtime-link-escapes")
        need(not link["path"].startswith(INTEGRATION_PREFIX), code, "runtime-link-in-integration")
    files.sort(key=lambda item: item["path"])
    return {"files": files, "links": links}


# -- step 6: source cleanliness -----------------------------------------------------------

GIT_HOME = None  # empty temporary HOME for git, created by main() for the duration of one build
SOURCE_FILE_LIMIT = MIB
SOURCE_TOTAL_LIMIT = 8 * MIB
SOURCE_FILE_COUNT_LIMIT = 256


def git(*arguments, stdin=b""):
    """Run git on this repository with an isolated configuration.

    Every inherited GIT_* variable and XDG_CONFIG_HOME are removed; HOME is an empty temporary
    directory, system and global config are disabled, and replace refs are ignored
    (--no-replace-objects, -c core.useReplaceRefs=false). Repository-level config cannot be
    excluded, so object content is never trusted from git: see `committed_source_files`.
    """
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("GIT_") and key != "XDG_CONFIG_HOME"}
    environment.update({"HOME": GIT_HOME or os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"})
    completed = subprocess.run(["git", "--no-replace-objects", "-c", "core.useReplaceRefs=false",
                                "-C", str(REPOSITORY_ROOT), *arguments], input=stdin, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, check=False, env=environment)
    return completed.returncode, completed.stdout


def object_id(kind, content):
    """Git object id (SHA-1 object format) of an object of this type and content."""
    return hashlib.sha1(kind + b" %d\0" % len(content) + content).hexdigest()


def git_blob_id(data):
    return object_id(b"blob", data)


def read_objects(ids, kind):
    """Read raw objects with `git cat-file --batch` and re-hash each one in Python."""
    code = "HDK_SOURCE_DIRTY"
    ids = list(dict.fromkeys(ids))
    status, output = git("cat-file", "--batch", stdin=b"".join(oid.encode("ascii") + b"\n" for oid in ids))
    need(status == 0, code, "hdk-source-object-read")
    objects, offset = {}, 0
    for oid in ids:
        end = output.find(b"\n", offset)
        need(end >= 0, code, "hdk-source-object-read")
        header = output[offset:end].split(b" ")
        need(len(header) == 3 and header[0] == oid.encode("ascii") and header[2].isdigit(), code,
             "hdk-source-object-missing")
        size = int(header[2])
        content = output[end + 1:end + 1 + size]
        need(len(content) == size and output[end + 1 + size:end + 2 + size] == b"\n", code, "hdk-source-object-read")
        need(header[1] == kind and object_id(kind, content) == oid, code, "hdk-source-object-hash")
        objects[oid] = content
        offset = end + 2 + size
    need(offset == len(output), code, "hdk-source-object-read")
    return objects


def parse_tree(content):
    code = "HDK_SOURCE_DIRTY"
    entries, offset = {}, 0
    while offset < len(content):
        space = content.find(b" ", offset)
        nul = content.find(b"\0", space + 1)
        need(space > offset and nul > space and nul + 21 <= len(content), code, "hdk-source-tree")
        try:
            name = content[space + 1:nul].decode("utf-8")
        except UnicodeDecodeError:
            refuse(code, "hdk-source-tree")
        need(name not in entries and name not in ("", ".", "..") and "/" not in name, code, "hdk-source-tree")
        entries[name] = (content[offset:space].decode("ascii", "replace"), content[nul + 1:nul + 21].hex())
        offset = nul + 21
    return entries


def committed_source_files(revision):
    """Every file of SOURCE_DIRECTORY at `revision`, from self-verified commit, tree and blob objects."""
    code = "HDK_SOURCE_DIRTY"
    commit = read_objects([revision], b"commit")[revision]
    first = commit.split(b"\n", 1)[0]
    need(first.startswith(b"tree ") and REVISION.fullmatch(first[5:].decode("ascii", "replace")), code,
         "hdk-source-commit")
    tree = first[5:].decode("ascii")
    for component in SOURCE_DIRECTORY.split("/"):
        entry = parse_tree(read_objects([tree], b"tree")[tree]).get(component)
        need(entry is not None and entry[0] == "40000", code, "hdk-source-tree")
        tree = entry[1]
    files, pending = {}, [("", tree)]
    while pending:
        trees = read_objects([oid for _prefix, oid in pending], b"tree")
        following = []
        for prefix, oid in pending:
            for name, (mode, child) in sorted(parse_tree(trees[oid]).items()):
                if mode == "40000":
                    following.append((prefix + name + "/", child))
                else:
                    need(mode in ("100644", "100755"), code, "hdk-source-unexpected-type")
                    files[prefix + name] = child
                    need(len(files) <= SOURCE_FILE_COUNT_LIMIT, "HDK_LIMIT", "hdk-source-count")
        pending = following
    blobs = read_objects(list(files.values()), b"blob")
    need(sum(len(blob) for blob in blobs.values()) <= SOURCE_TOTAL_LIMIT, "HDK_LIMIT", "hdk-source-total")
    return {path: blobs[oid] for path, oid in files.items()}


def ignored_paths():
    """Ignored files and directories below SOURCE_DIRECTORY, relative to it (directories end in '/')."""
    status, listing = git("ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory", "--",
                          SOURCE_DIRECTORY)
    need(status == 0, "HDK_SOURCE_DIRTY", "hdk-source-ignored")
    prefix = SOURCE_DIRECTORY + "/"
    paths = set()
    for entry in listing.split(b"\0"):
        if entry:
            path = entry.decode("utf-8", "surrogateescape")
            need(path.startswith(prefix), "HDK_SOURCE_DIRTY", "hdk-source-ignored")
            paths.add(path[len(prefix):])
    return paths


def working_tree_files(ignored):
    """Raw bytes of every non-ignored file below HERE; no links, no other file types, no git filters."""
    code = "HDK_SOURCE_DIRTY"
    files = {}

    def walk(dir_fd, prefix, depth):
        need(depth <= 16, code, "hdk-source-tree")
        for name in sorted(os.listdir(dir_fd)):
            relative = prefix + name
            info = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                if relative + "/" in ignored:
                    continue
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=dir_fd)
                try:
                    walk(child, relative + "/", depth + 1)
                finally:
                    os.close(child)
            elif relative in ignored:
                continue
            else:
                need(stat.S_ISREG(info.st_mode), code, "hdk-source-unexpected-type")
                need(len(files) < SOURCE_FILE_COUNT_LIMIT, "HDK_LIMIT", "hdk-source-count")
                files[relative] = read_member(dir_fd, name, SOURCE_FILE_LIMIT, code, "hdk-source")[0]

    descriptor = open_directory(HERE, code, "hdk-source-root")
    try:
        walk(descriptor, "", 0)
    finally:
        os.close(descriptor)
    return files


# -- step 8: license notices grammar (hdk.md section 6.4) ------------------------------------

def parse_notices(data):
    code = "HDK_NOTICES_INVALID"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        refuse(code, "notices-not-utf8")
    need(not text.startswith("\ufeff") and "\r" not in text, code, "notices-encoding")
    need(text.startswith("## ") and text.endswith("\n"), code, "notices-structure")
    lines = text.split("\n")[:-1]
    headers = [index for index, line in enumerate(lines) if line.startswith("## ")]
    need(len(headers) == len(NOTICE_SECTIONS) and headers[0] == 0, code, "notices-section-count")
    sections = []
    for number, (start, (component, expression)) in enumerate(zip(headers, NOTICE_SECTIONS)):
        end = headers[number + 1] if number + 1 < len(headers) else len(lines)
        need(lines[start] == "## " + component, code, "notices-component")
        need(start + 1 < end and lines[start + 1] == "License: " + expression
             and LICENSE_EXPRESSION.fullmatch(expression) is not None, code, "notices-license")
        need(end - (start + 2) >= 1 and any(line.strip() for line in lines[start + 2:end]), code,
             "notices-text-empty")
        sections.append({"component": component, "license": expression, "noticePath": NOTICE_PATH})
    return sections


# -- step 9: model ABI (hdk.md section 6.3) ----------------------------------------------------

PT_LOAD, PT_DYNAMIC, PT_INTERP = 1, 2, 3
DT_NULL, DT_NEEDED, DT_STRTAB, DT_RPATH, DT_RUNPATH = 0, 1, 5, 15, 29


def model_abi(data):
    code = "HDK_MODEL_ABI"

    def unpack(fmt, offset):
        size = struct.calcsize(fmt)
        need(0 <= offset and offset + size <= len(data), code, "model-truncated")
        return struct.unpack_from(fmt, data, offset)

    need(len(data) >= 64 and data[:4] == b"\x7fELF", code, "model-not-elf")
    need(data[4] == 2 and data[5] == 1, code, "model-not-elf64-little-endian")
    (e_type, e_machine, _version, _entry, phoff, _shoff, _flags, _ehsize, phentsize, phnum, _shentsize,
     _shnum, _shstrndx) = unpack("<HHIQQQIHHHHHH", 16)
    need(e_type == 3 and e_machine == 62, code, "model-identity")
    need(1 <= phnum <= 128 and phentsize == 56, code, "model-program-headers")
    segments = []
    for index in range(phnum):
        p_type, _p_flags, offset, vaddr, _paddr, filesz, memsz, _align = unpack("<IIQQQQQQ", phoff + index * 56)
        need(offset + filesz <= len(data) and filesz <= memsz, code, "model-program-header")
        segments.append((p_type, offset, vaddr, filesz))
    need(not any(segment[0] == PT_INTERP for segment in segments), code, "model-interpreter")
    dynamic = [segment for segment in segments if segment[0] == PT_DYNAMIC]
    need(len(dynamic) == 1, code, "model-dynamic")
    entries, offset = [], dynamic[0][1]
    end = offset + dynamic[0][3]
    while offset + 16 <= end:
        tag, value = struct.unpack_from("<qQ", data, offset)
        offset += 16
        if tag == DT_NULL:
            break
        entries.append((tag, value))
        need(len(entries) <= 4096, code, "model-dynamic-size")
    need(not any(tag in (DT_RPATH, DT_RUNPATH) for tag, _value in entries), code, "model-search-path")
    tables = [value for tag, value in entries if tag == DT_STRTAB]
    need(len(tables) == 1, code, "model-dynamic-strtab")
    base = None
    for p_type, p_offset, vaddr, filesz in segments:
        if p_type == PT_LOAD and vaddr <= tables[0] < vaddr + filesz:
            base = p_offset + tables[0] - vaddr
            break
    need(base is not None, code, "model-dynamic-address")
    names = []
    for tag, value in entries:
        if tag != DT_NEEDED:
            continue
        start = base + value
        stop = data.find(b"\x00", start)
        need(0 <= start < len(data) and stop >= 0 and stop - start <= 4096, code, "model-dynamic-string")
        try:
            names.append(data[start:stop].decode("ascii"))
        except UnicodeDecodeError:
            refuse(code, "model-dynamic-string")
    need(all(name in ALLOWED_NEEDED for name in names), code, "model-dependency-unadmitted")
    return {"os": "Linux", "architecture": "x86_64", "elfClass": 64, "elfMachine": 62, "elfType": 3,
            "interpreter": None, "needed": sorted(set(names)), "searchPaths": []}


# -- step 10: write --------------------------------------------------------------------------

def write_exclusive(dir_fd, name, data, mode):
    descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600,
                         dir_fd=dir_fd)
    try:
        view = memoryview(data)
        while view:
            written = os.write(descriptor, view)
            view = view[written:]
        os.fsync(descriptor)
        os.fchmod(descriptor, mode)
    finally:
        os.close(descriptor)


def fsync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def remove_tree(path):
    """Remove a directory this builder created, including its read-only modes."""
    if not os.path.lexists(path) or os.path.islink(path):
        return
    for directory, subdirectories, _files in os.walk(path):
        os.chmod(directory, 0o700)
        for name in subdirectories:
            os.chmod(os.path.join(directory, name), 0o700)
    shutil.rmtree(path)


def publish(output, roster_bytes, manifest_bytes, trust_bytes):
    trust_path = output + ".trust-candidate.json"
    temporary = output + ".tmp-" + secrets.token_hex(8)
    renamed = False
    try:
        os.mkdir(temporary, 0o700)
        for name in RELEASE_DIRECTORIES:
            os.mkdir(os.path.join(temporary, name), 0o700)
        for _role, path, _kind, _source, _cap in ROSTER:
            directory, name = path.split("/")
            descriptor = os.open(os.path.join(temporary, directory), os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
            try:
                write_exclusive(descriptor, name, roster_bytes[path], 0o444)
            finally:
                os.close(descriptor)
        descriptor = os.open(temporary, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            write_exclusive(descriptor, "hdk-manifest.json", manifest_bytes, 0o444)
        finally:
            os.close(descriptor)
        for name in RELEASE_DIRECTORIES:
            fsync_directory(os.path.join(temporary, name))
            os.chmod(os.path.join(temporary, name), 0o555)
        fsync_directory(temporary)
        os.chmod(temporary, 0o555)
        need(not os.path.lexists(output), "HDK_OUTPUT_EXISTS", "output-exists")
        os.rename(temporary, output)
        renamed = True
        fsync_directory(os.path.dirname(output))
        parent = os.open(os.path.dirname(output), os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            try:
                write_exclusive(parent, os.path.basename(trust_path), trust_bytes, 0o644)
            except FileExistsError:
                refuse("HDK_OUTPUT_EXISTS", "trust-candidate-exists")
            os.fsync(parent)
        finally:
            os.close(parent)
    except BaseException:
        try:
            remove_tree(temporary)
            if renamed:
                remove_tree(output)
        except OSError:
            pass
        raise
    return trust_path


# -- builder ---------------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refusal("HDK_USAGE", "arguments")


def parse_arguments(argv):
    parser = Parser(prog="build_hdk.py", allow_abbrev=False, add_help=False)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--formal-trust", required=True)
    parser.add_argument("--renode-root", required=True)
    parser.add_argument("--hdk-id", default=DEFAULT_HDK_ID)
    parser.add_argument("--hdk-version", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args(argv)
    need(HDK_ID.fullmatch(arguments.hdk_id) is not None, "HDK_USAGE", "hdk-id")
    need(VERSION.fullmatch(arguments.hdk_version) is not None, "HDK_USAGE", "hdk-version")
    need(TRUST_ID.fullmatch(arguments.hdk_id + "-" + arguments.hdk_version) is not None, "HDK_USAGE",
         "trust-id-length")
    for value in (arguments.bundle, arguments.formal_trust, arguments.renode_root, arguments.output):
        need(value and "\x00" not in value, "HDK_USAGE", "path")
        try:
            os.fsencode(value).decode("utf-8")
        except (UnicodeError, ValueError):
            refuse("HDK_USAGE", "path-encoding")
    output = os.path.abspath(arguments.output)
    need(os.path.basename(output) not in ("", ".", ".."), "HDK_USAGE", "output")
    arguments.output = output
    return arguments


def build(arguments):
    step = "usage"
    try:
        status, top = git("rev-parse", "--show-toplevel")
        need(status == 0 and top.decode("utf-8", "replace").strip() == str(REPOSITORY_ROOT), "HDK_USAGE",
             "repository-root")
        need(HERE == REPOSITORY_ROOT / SOURCE_DIRECTORY, "HDK_USAGE", "builder-location")

        step = "output"  # 1
        output = arguments.output
        trust_path = output + ".trust-candidate.json"
        need(not os.path.lexists(output) and not os.path.lexists(trust_path), "HDK_OUTPUT_EXISTS",
             "output-exists")

        step = "bundle"  # 2
        bundle_manifest_digest, members = read_bundle(arguments.bundle)

        step = "trust"  # 3
        trust_bytes, _size, _value = read_path(arguments.formal_trust, FORMAL_TRUST_LIMIT, "HDK_TRUST_INVALID",
                                               "trust")
        trust = parse_formal_trust(trust_bytes)
        selected = [build for build in trust["builds"] if build["bundleManifestDigest"] == bundle_manifest_digest]
        need(len(selected) == 1, "HDK_BUNDLE_UNTRUSTED", "no-single-trusted-build")
        selected = selected[0]

        step = "receipt"  # 4
        code = "HDK_RECEIPT_MISMATCH"
        receipt_bytes = members["build-receipt.json"]
        receipt = strict_json(receipt_bytes, code, "build-receipt")
        need(isinstance(receipt, dict), code, "build-receipt-object")
        verification = receipt.get("verification")
        inputs = verification.get("inputs") if isinstance(verification, dict) else None
        artifacts = receipt.get("artifacts")
        model_pin = artifacts.get("model") if isinstance(artifacts, dict) else None
        need(isinstance(inputs, dict) and isinstance(model_pin, dict) and "tools" in receipt, code,
             "build-receipt-fields")
        need(selected["buildReceiptDigest"] == bytes_digest(receipt_bytes), code, "build-receipt-digest")
        need(selected["verificationReceiptDigest"] == object_digest(verification), code,
             "verification-receipt-digest")
        need(selected["sourceRevision"] == receipt.get("sourceRevision"), code, "source-revision")
        tool_identity = inputs.get("toolIdentityDigest")
        need(is_digest(tool_identity) and tool_identity == object_digest(receipt["tools"])
             and tool_identity == selected["approvedToolIdentityDigest"], code, "tool-identity")
        integration_source = receipt.get("integrationSourceDigest")
        need(is_digest(integration_source), code, "integration-source-digest")
        model_bytes = members["libVtop.so"]
        need(model_pin.get("sha256") == bytes_digest(model_bytes), code, "model-digest")

        step = "runtime"  # 5
        code = "HDK_RUNTIME_MISMATCH"
        closure = runtime_closure(arguments.renode_root)
        renode = trust["renode"]
        need(object_digest(closure) == renode["closureDigest"], code, "closure-digest")
        measured = [item for item in closure["files"] if item["path"] == RENODE_APPHOST]
        trusted = [item for item in renode["files"] if item["path"] == RENODE_APPHOST]
        need(len(measured) == 1 and len(trusted) == 1 and measured[0] == trusted[0], code, "apphost")
        need(renode["archiveSha256"] == RENODE_ARCHIVE_SHA256, code, "archive-digest")

        step = "source"  # 6
        status, porcelain = git("status", "--porcelain=v1", "--untracked-files=all", "--", SOURCE_DIRECTORY)
        need(status == 0 and porcelain == b"", "HDK_SOURCE_DIRTY", "hdk-source-directory")
        status, head = git("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
        platform_revision = head.decode("ascii", "replace").strip()
        need(status == 0 and is_revision(platform_revision), "HDK_SOURCE_DIRTY", "platform-revision")
        # Self-verify the committed directory (commit, trees and blobs re-hashed in Python) and require the
        # working tree to hold exactly those files, byte for byte; publish the verified blob bytes.
        committed = committed_source_files(platform_revision)
        present = working_tree_files(ignored_paths())
        need(set(committed) <= set(present), "HDK_SOURCE_DIRTY", "hdk-source-missing")
        need(set(present) <= set(committed), "HDK_SOURCE_DIRTY", "hdk-source-untracked")
        need(all(git_blob_id(present[path]) == git_blob_id(committed[path]) for path in committed),
             "HDK_SOURCE_DIRTY", "hdk-source-blob")
        sources = {}
        for _role, path, kind, source, cap in ROSTER:
            if kind == "source":
                need(source in committed, "HDK_SOURCE_DIRTY", "hdk-source-missing")
                need(len(committed[source]) <= cap, "HDK_LIMIT", "hdk-source-limit")
                sources[path] = committed[source]
        # No tracked file of the directory (the builder included) may hide worktree state behind the
        # skip-worktree or assume-unchanged index flags: every `git ls-files -v` tag must be "H".
        status, listing = git("ls-files", "-v", "-z", "--", SOURCE_DIRECTORY)
        entries = [entry for entry in listing.split(b"\0") if entry]
        need(status == 0 and entries and all(entry.startswith(b"H ") for entry in entries), "HDK_SOURCE_DIRTY",
             "hdk-source-index-flags")

        step = "platform"  # 7
        code = "HDK_PLATFORM_UNREVIEWED"
        templates = receipt.get("templates")
        need(isinstance(templates, dict), code, "templates")
        for name, reviewed in PLATFORM_DIGESTS.items():
            pin = templates.get(name)
            value = bytes_digest(members[name])
            need(isinstance(pin, dict) and pin.get("sha256") == value and value == reviewed, code, name)

        step = "notices"  # 8
        license_notices = parse_notices(sources["docs/LICENSE-NOTICES.md"])

        step = "model"  # 9
        abi = model_abi(model_bytes)

        step = "write"  # 10
        roster_bytes = {}
        entries = []
        for role, path, kind, source, _cap in ROSTER:
            data = sources[path] if kind == "source" else members[source]
            roster_bytes[path] = data
            entries.append({"role": role, "path": path, "sizeBytes": len(data), "sha256": bytes_digest(data)})
        need(sum(item["sizeBytes"] for item in entries) <= ROSTER_TOTAL_LIMIT, "HDK_LIMIT", "release-total")
        need(all(item["sizeBytes"] >= 1 for item in entries), "HDK_IO", "empty-roster-file")
        entries.sort(key=lambda item: item["path"].encode("utf-8"))
        runtime_identity = {
            "renodeVersion": renode["version"],
            "archiveSha256": renode["archiveSha256"],
            "apphostSha256": trusted[0]["sha256"],
            "closureDigest": renode["closureDigest"],
        }
        manifest = {
            "schemaVersion": SCHEMA_VERSION,
            "hdkId": arguments.hdk_id,
            "version": arguments.hdk_version,
            "targetContractId": TARGET_CONTRACT_ID,
            "platformRevision": platform_revision,
            "derivedFrom": {
                "bundleManifestDigest": selected["bundleManifestDigest"],
                "buildReceiptDigest": selected["buildReceiptDigest"],
                "verificationReceiptDigest": selected["verificationReceiptDigest"],
                "sourceRevision": selected["sourceRevision"],
            },
            "rtlSourceDigest": selected["rtlSourceDigest"],
            "integrationSourceDigest": integration_source,
            "toolchainIdentity": {"toolIdentityDigest": tool_identity},
            "runtimeIdentity": runtime_identity,
            "modelAbi": abi,
            "files": entries,
            "limitations": list(LIMITATIONS),
            "licenseNotices": license_notices,
        }
        manifest_bytes = canonical_bytes(manifest)
        manifest_digest = bytes_digest(manifest_bytes)
        candidate = {
            "schemaVersion": TRUST_SCHEMA_VERSION,
            "trustId": arguments.hdk_id + "-" + arguments.hdk_version,
            "hdks": [{
                "hdkId": arguments.hdk_id,
                "version": arguments.hdk_version,
                "manifestDigest": manifest_digest,
                "modelSha256": bytes_digest(model_bytes),
                "runtime": dict(runtime_identity),
                "operatorNote": OPERATOR_NOTE,
            }],
        }
        trust_candidate_bytes = (json.dumps(candidate, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode()
        trust_path = publish(output, roster_bytes, manifest_bytes, trust_candidate_bytes)
    except OSError:
        raise Refusal("HDK_IO", step + "-os-error") from None
    return {"hdkManifestDigest": manifest_digest, "output": output, "trustCandidate": trust_path}


def main(argv=None):
    global GIT_HOME
    try:
        arguments = parse_arguments(sys.argv[1:] if argv is None else argv)
        with tempfile.TemporaryDirectory(prefix="build-hdk-git-home-") as home:
            GIT_HOME = home
            result = build(arguments)
    except Refusal as refusal:
        sys.stderr.write(f"{refusal.code}: {refusal.reason}\n")
        sys.stderr.flush()
        return 2 if refusal.code == "HDK_USAGE" else 3
    sys.stdout.write(canonical_bytes(result).decode("utf-8") + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
