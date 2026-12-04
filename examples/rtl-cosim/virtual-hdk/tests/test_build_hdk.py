"""T3-1..T3-12 (feature 025, DX-T003): the virtual HDK builder (contracts/hdk.md section 6).

Inputs come from the test environment: RTL_BUNDLE, RTL_TRUST_CANDIDATE, RENODE_ROOT, RVI_ROOT,
VERILATOR_SRC. A missing variable fails the test that needs it. All outputs and mutated input
copies live under pytest's tmp_path. The builder is always run as a subprocess from a clean commit
of examples/rtl-cosim/virtual-hdk/m55-apb3 (these tests live outside that directory).
"""

import hashlib
import json
import os
import re
import shutil
import time
import zlib
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

REPOSITORY = Path(__file__).resolve().parents[4]
HDK_SOURCE = "examples/rtl-cosim/virtual-hdk/m55-apb3"
BUILDER = REPOSITORY / HDK_SOURCE / "build_hdk.py"
CONTRACTS = REPOSITORY / "specs/025-virtual-silicon-dx/contracts"

ROSTER = {
    "docs/LICENSE-NOTICES.md": ("license-notices", "source", "LICENSE-NOTICES.md"),
    "docs/README.md": ("readme", "source", "README.md"),
    "include/xverse_ref_ip.h": ("c-header", "source", "include/xverse_ref_ip.h"),
    "model/libVtop.so": ("native-model", "bundle", "libVtop.so"),
    "platform/platform-no-irq.repl": ("platform-description-no-irq", "bundle", "platform-no-irq.repl"),
    "platform/platform.repl": ("platform-description", "bundle", "platform.repl"),
    "provenance/build-receipt.json": ("build-provenance", "bundle", "build-receipt.json"),
    "provenance/reference-provenance.json": ("source-provenance", "bundle", "reference-provenance.json"),
}
NOTICE_SECTIONS = (
    ("Renode IntegrationLibrary", "MIT"),
    ("renode-verilator-integration", "MIT"),
    ("Verilator runtime", "LGPL-3.0-only OR Artistic-2.0"),
    ("X-Verse reference RTL and firmware", "Apache-2.0"),
)
VERILATOR_LICENSE_SHA256 = "e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118"
VERILATOR_ARTISTIC_SHA256 = "4cabb00406b10ab960d3ebb5c14e5042cf54d2b970cc4047588aa28c703525fe"
REFUSAL = re.compile(r"(HDK_[A-Z_]+): ([^\n]+)\n")


def environment(name):
    value = os.environ.get(name)
    if not value:
        pytest.fail(f"{name} is not set in the test environment")
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def strict_load(data):
    """Strict JSON: refuses duplicate keys, NaN/Infinity and non-integer numbers."""

    def pairs(items):
        result = {}
        for key, value in items:
            assert key not in result, f"duplicate key {key!r}"
            result[key] = value
        return result

    def refuse(text):
        raise AssertionError(f"non-integer or non-finite number {text!r}")

    return json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_float=refuse, parse_constant=refuse)


def validate(schema_name, document):
    schema = strict_load((CONTRACTS / schema_name).read_bytes())
    jsonschema.Draft202012Validator(schema).validate(document)


def run_builder(output, *, bundle=None, trust=None, renode=None, builder=BUILDER, env=None):
    argv = [sys.executable, "-I", str(builder),
            "--bundle", str(bundle or environment("RTL_BUNDLE")),
            "--formal-trust", str(trust or environment("RTL_TRUST_CANDIDATE")),
            "--renode-root", str(renode or environment("RENODE_ROOT")),
            "--hdk-version", "1.0.0", "--output", str(output)]
    return subprocess.run(argv, cwd=builder.parents[4], stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=600, check=False, env={**os.environ, **(env or {})})


def assert_refused(completed, code, output, reason):
    """Exit 3, empty stdout, exactly `<code>: <reason>` on stderr, nothing written."""
    assert completed.returncode == 3, completed.stderr
    assert completed.stdout == b""
    match = REFUSAL.fullmatch(completed.stderr.decode("utf-8"))
    assert match is not None, completed.stderr
    assert match.groups() == (code, reason), completed.stderr
    output = Path(output)
    assert not Path(str(output) + ".trust-candidate.json").exists()
    assert not [path for path in output.parent.iterdir() if path.name.startswith(output.name + ".tmp-")]


def copy_bundle(tmp_path):
    copy = tmp_path / "bundle"
    shutil.copytree(environment("RTL_BUNDLE"), copy)
    for path in copy.iterdir():
        path.chmod(0o644)
    return copy


def load_json(path):
    return strict_load(Path(path).read_bytes())


def write_trust(tmp_path, trust):
    path = tmp_path / "formal-trust.json"
    path.write_bytes(canonical(trust))
    return path


def repin_bundle(tmp_path, bundle, receipt):
    """Re-serialize the build receipt and re-make every pin so steps 2-6 accept the copy."""
    receipt_bytes = canonical(receipt)
    (bundle / "build-receipt.json").write_bytes(receipt_bytes)
    manifest = load_json(bundle / "bundle-manifest.json")
    for item in manifest["files"]:
        data = (bundle / item["path"]).read_bytes()
        item["sizeBytes"], item["sha256"] = len(data), digest(data)
    manifest["buildReceiptDigest"] = digest(receipt_bytes)
    manifest_bytes = canonical(manifest)
    (bundle / "bundle-manifest.json").write_bytes(manifest_bytes)
    trust = load_json(environment("RTL_TRUST_CANDIDATE"))
    (build,) = trust["builds"]
    build["bundleManifestDigest"] = digest(manifest_bytes)
    build["buildReceiptDigest"] = digest(receipt_bytes)
    assert build["verificationReceiptDigest"] == digest(canonical(receipt["verification"]))
    return write_trust(tmp_path, trust)


def git(*arguments, cwd=REPOSITORY, env=None):
    return subprocess.run(["git", *arguments], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                          check=True, env={**os.environ, "LC_ALL": "C", **(env or {})})


class TemporaryWorktree:
    """A detached temporary worktree at HEAD.

    Deviation DX-T003-D2 (recorded in the evidence README): only the virtual-hdk subtree is
    materialized (index read from HEAD, `checkout -- examples/rtl-cosim/virtual-hdk`), because a
    full checkout of this repository does not fit the build disk. The builder's clean-tree check
    covers exactly the HDK source directory, which is fully present.
    """

    def __init__(self, path):
        self.path = Path(path)

    def __enter__(self):
        git("worktree", "add", "--no-checkout", "--detach", str(self.path), "HEAD")
        git("read-tree", "HEAD", cwd=self.path)
        git("checkout", "--", "examples/rtl-cosim/virtual-hdk", cwd=self.path)
        assert git("status", "--porcelain=v1", "--untracked-files=all", "--", HDK_SOURCE,
                   cwd=self.path).stdout == b""
        return self.path

    def __exit__(self, *_exc):
        subprocess.run(["git", "worktree", "remove", "--force", str(self.path)], cwd=REPOSITORY,
                       stdin=subprocess.DEVNULL, capture_output=True, check=False)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    output = tmp_path_factory.mktemp("first") / "m55-apb3-reference-hdk-1.0.0"
    completed = run_builder(output)
    assert completed.returncode == 0, completed.stderr
    return output, completed


def test_t3_01_build_produces_canonical_schema_valid_release(built):
    output, completed = built
    assert completed.stderr == b""
    lines = completed.stdout.decode("utf-8").split("\n")
    assert len(lines) == 2 and lines[1] == ""
    result = strict_load(lines[0].encode("utf-8"))
    assert lines[0].encode("utf-8") == canonical(result)
    assert set(result) == {"hdkManifestDigest", "output", "trustCandidate"}
    assert result["output"] == str(output.absolute())
    assert result["trustCandidate"] == str(output.absolute()) + ".trust-candidate.json"

    found = sorted(str(path.relative_to(output)) for path in output.rglob("*") if not path.is_dir())
    assert found == sorted([*ROSTER, "hdk-manifest.json"])
    assert len(found) == 9
    assert sorted(path.name for path in output.iterdir() if path.is_dir()) == [
        "docs", "include", "model", "platform", "provenance"]
    for path in output.rglob("*"):
        assert not path.is_symlink()
        assert (path.stat().st_mode & 0o777) == (0o555 if path.is_dir() else 0o444)

    manifest_bytes = (output / "hdk-manifest.json").read_bytes()
    manifest = strict_load(manifest_bytes)
    validate("hdk-manifest.schema.json", manifest)
    assert manifest_bytes == canonical(manifest)
    assert result["hdkManifestDigest"] == digest(manifest_bytes)

    assert [item["path"] for item in manifest["files"]] == sorted(ROSTER, key=lambda path: path.encode())
    bundle = Path(environment("RTL_BUNDLE"))
    for item in manifest["files"]:
        role, kind, source = ROSTER[item["path"]]
        data = (output / item["path"]).read_bytes()
        assert item["role"] == role
        assert item["sizeBytes"] == len(data) and item["sha256"] == digest(data)
        origin = bundle / source if kind == "bundle" else REPOSITORY / HDK_SOURCE / source
        assert data == origin.read_bytes()

    trust = load_json(environment("RTL_TRUST_CANDIDATE"))
    (build,) = trust["builds"]
    receipt = load_json(bundle / "build-receipt.json")
    assert manifest["platformRevision"] == git("rev-parse", "HEAD").stdout.decode().strip()
    assert manifest["derivedFrom"] == {
        "bundleManifestDigest": digest((bundle / "bundle-manifest.json").read_bytes()),
        "buildReceiptDigest": build["buildReceiptDigest"],
        "verificationReceiptDigest": build["verificationReceiptDigest"],
        "sourceRevision": build["sourceRevision"]}
    assert manifest["rtlSourceDigest"] == build["rtlSourceDigest"]
    assert manifest["integrationSourceDigest"] == receipt["integrationSourceDigest"]
    assert manifest["toolchainIdentity"] == {"toolIdentityDigest": build["approvedToolIdentityDigest"]}
    (apphost,) = [item for item in trust["renode"]["files"] if item["path"] == "renode"]
    assert manifest["runtimeIdentity"] == {
        "renodeVersion": "1.17.0", "archiveSha256": trust["renode"]["archiveSha256"],
        "apphostSha256": apphost["sha256"], "closureDigest": trust["renode"]["closureDigest"]}
    assert manifest["licenseNotices"] == [
        {"component": component, "license": expression, "noticePath": "docs/LICENSE-NOTICES.md"}
        for component, expression in NOTICE_SECTIONS]


def test_t3_02_existing_output_is_refused_and_nothing_written(tmp_path):
    output = tmp_path / "hdk"
    output.mkdir()
    completed = run_builder(output)
    assert_refused(completed, "HDK_OUTPUT_EXISTS", output, "output-exists")
    assert list(output.iterdir()) == []
    assert sorted(path.name for path in tmp_path.iterdir()) == ["hdk"]


def test_t3_03_bundle_member_byte_flip_is_a_bundle_mismatch(tmp_path):
    bundle = copy_bundle(tmp_path)
    model = bytearray((bundle / "libVtop.so").read_bytes())
    model[len(model) // 2] ^= 0xFF
    (bundle / "libVtop.so").write_bytes(bytes(model))
    output = tmp_path / "hdk"
    assert_refused(run_builder(output, bundle=bundle), "HDK_BUNDLE_MISMATCH", output, "bundle-member-digest")
    assert not output.exists()


def test_t3_04_trust_naming_another_bundle_is_untrusted(tmp_path):
    trust = load_json(environment("RTL_TRUST_CANDIDATE"))
    (build,) = trust["builds"]
    build["bundleManifestDigest"] = "sha256:" + "1" * 64
    output = tmp_path / "hdk"
    assert_refused(run_builder(output, trust=write_trust(tmp_path, trust)), "HDK_BUNDLE_UNTRUSTED", output, "no-single-trusted-build")
    assert not output.exists()


def test_t3_05_trust_with_another_runtime_closure_is_a_runtime_mismatch(tmp_path):
    trust = load_json(environment("RTL_TRUST_CANDIDATE"))
    renode = trust["renode"]
    entry = next(item for item in renode["files"] if item["path"] != "renode")
    entry["sha256"] = "sha256:" + ("2" * 64 if entry["sha256"] != "sha256:" + "2" * 64 else "3" * 64)
    renode["closureDigest"] = digest(canonical({"files": renode["files"], "links": renode["links"]}))
    output = tmp_path / "hdk"
    assert_refused(run_builder(output, trust=write_trust(tmp_path, trust)), "HDK_RUNTIME_MISMATCH", output, "closure-digest")
    assert not output.exists()


def test_t3_06_modified_hdk_source_is_dirty(tmp_path):
    with TemporaryWorktree(tmp_path / "worktree") as worktree:
        readme = worktree / HDK_SOURCE / "README.md"
        readme.write_bytes(readme.read_bytes() + b"\nLocal edit.\n")
        output = tmp_path / "hdk"
        completed = run_builder(output, builder=worktree / HDK_SOURCE / "build_hdk.py")
        assert_refused(completed, "HDK_SOURCE_DIRTY", output, "hdk-source-directory")
        assert not output.exists()
    assert not (tmp_path / "worktree").exists()


def test_t3_06b_skip_worktree_edit_is_refused_by_the_blob_check(tmp_path):
    """Successor r1 (review X3-01): an index flag that hides an edit from `git status` is caught."""
    with TemporaryWorktree(tmp_path / "worktree") as worktree:
        relative = f"{HDK_SOURCE}/README.md"
        git("update-index", "--skip-worktree", "--", relative, cwd=worktree)
        readme = worktree / relative
        readme.write_bytes(readme.read_bytes() + b"\nHidden local edit.\n")
        assert git("status", "--porcelain=v1", "--untracked-files=all", "--", HDK_SOURCE,
                   cwd=worktree).stdout == b""
        output = tmp_path / "hdk"
        completed = run_builder(output, builder=worktree / HDK_SOURCE / "build_hdk.py")
        assert_refused(completed, "HDK_SOURCE_DIRTY", output, "hdk-source-blob")
        assert not output.exists()
    assert not (tmp_path / "worktree").exists()


COMMIT_IDENTITY = ("-c", "user.name=DX-T003 test", "-c", "user.email=dx-t003-test@invalid",
                   "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null")


class TemporaryClone:
    """A throw-away repository at HEAD that borrows this repository's objects read-only.

    `git init` plus `objects/info/alternates`; HEAD detached at this repository's HEAD; only the
    virtual-hdk subtree is in the index and the worktree (as DX-T003-D2). Replace refs, config and
    forged objects are written only inside it, so nothing shared is modified.
    """

    def __init__(self, path):
        self.path = Path(path)

    def __enter__(self):
        head = git("rev-parse", "HEAD").stdout.decode().strip()
        common = Path(git("rev-parse", "--git-common-dir").stdout.decode().strip())
        objects = (common if common.is_absolute() else REPOSITORY / common).resolve() / "objects"
        git("init", "-q", str(self.path))
        (self.path / ".git/objects/info/alternates").write_text(f"{objects}\n")
        git("update-ref", "--no-deref", "HEAD", head, cwd=self.path)
        git("read-tree", "--prefix=examples/rtl-cosim/virtual-hdk/", f"{head}:examples/rtl-cosim/virtual-hdk",
            cwd=self.path)
        git("checkout", "--", "examples/rtl-cosim/virtual-hdk", cwd=self.path)
        assert git("status", "--porcelain=v1", "--untracked-files=all", "--", HDK_SOURCE,
                   cwd=self.path).stdout == b""
        return self.path

    def __exit__(self, *_exc):
        shutil.rmtree(self.path, ignore_errors=True)


def forge_staged_readme(clone):
    """Stage an edited README and return the id of a commit whose tree contains it."""
    relative = f"{HDK_SOURCE}/README.md"
    readme = clone / relative
    readme.write_bytes(readme.read_bytes() + b"\nInjected through forged history.\n")
    git("add", "--", relative, cwd=clone)
    tree = git("write-tree", cwd=clone).stdout.decode().strip()
    return git(*COMMIT_IDENTITY, "commit-tree", tree, "-p", "HEAD", "-m", "forged", cwd=clone).stdout.decode().strip()


@pytest.mark.parametrize("variant", ["replace-ref-global-config", "replace-ref-repository-config", "forged-loose-object"])
def test_t3_06c_forged_history_cannot_substitute_the_committed_sources(tmp_path, variant):
    """Successors r2/r3 (reviews X3-R2-01, X3R3-01, X3R3-02): what git reports as HEAD's tree is not trusted.

    Each variant makes plain git report an empty status for a staged README edit: a replace ref
    honoured through `core.useReplaceRefs=true` in a global (HOME) or repository config, or a forged
    loose tree object stored under the name of the committed tree. The builder must refuse.
    """
    env = {}
    with TemporaryClone(tmp_path / "clone") as clone:
        if variant == "forged-loose-object":
            unique = clone / HDK_SOURCE / "sample-workspace" / "t3-6c-unique.txt"
            unique.write_bytes(b"Throw-away file that makes the committed HDK trees unique to this test.\n")
            git("add", "--", str(unique.relative_to(clone)), cwd=clone)
            git(*COMMIT_IDENTITY, "commit", "-q", "--no-verify", "-m", "T3-6c base", cwd=clone)
            committed = git("rev-parse", f"HEAD:{HDK_SOURCE}", cwd=clone).stdout.decode().strip()
            forged = forge_staged_readme(clone)
            content = git("cat-file", "tree", f"{forged}:{HDK_SOURCE}", cwd=clone).stdout
            loose = clone / ".git/objects" / committed[:2] / committed[2:]
            assert loose.is_file()
            loose.chmod(0o644)
            loose.write_bytes(zlib.compress(b"tree %d\0" % len(content) + content))
            expected = "hdk-source-object-hash"
        else:
            forged = forge_staged_readme(clone)
            git("replace", "HEAD", forged, cwd=clone)
            if variant == "replace-ref-global-config":
                home = tmp_path / "home"
                home.mkdir()
                (home / ".gitconfig").write_text("[core]\n\tuseReplaceRefs = true\n")
                env = {"HOME": str(home)}
            else:
                git("config", "core.useReplaceRefs", "true", cwd=clone)
            expected = "hdk-source-directory"
        assert git("status", "--porcelain=v1", "--untracked-files=all", "--", HDK_SOURCE,
                   cwd=clone, env=env).stdout == b""
        output = tmp_path / "hdk"
        completed = run_builder(output, builder=clone / HDK_SOURCE / "build_hdk.py", env=env)
        assert_refused(completed, "HDK_SOURCE_DIRTY", output, expected)
        assert not output.exists()
    assert not (tmp_path / "clone").exists()


def test_t3_06e_stat_hidden_same_size_edit_of_the_builder_is_refused(tmp_path):
    """Successor r3 (review X3R3-03): a same-size edit hidden by trustctime/checkStat is caught by hashing."""
    with TemporaryClone(tmp_path / "clone") as clone:
        builder = clone / HDK_SOURCE / "build_hdk.py"
        old = time.time_ns() - 86_400 * 10**9
        os.utime(builder, ns=(old, old))
        git("update-index", "--refresh", cwd=clone)
        git("config", "core.trustctime", "false", cwd=clone)
        git("config", "core.checkStat", "minimal", cwd=clone)
        data = builder.read_bytes()
        original, edited = b"not a user SoC.", b"INJECTED SoC.  "
        assert len(original) == len(edited) and data.count(original) == 1
        with open(builder, "r+b") as handle:
            handle.write(data.replace(original, edited))
        os.utime(builder, ns=(old, old))
        assert git("status", "--porcelain=v1", "--untracked-files=all", "--", HDK_SOURCE,
                   cwd=clone).stdout == b""
        output = tmp_path / "hdk"
        completed = run_builder(output, builder=builder)
        assert_refused(completed, "HDK_SOURCE_DIRTY", output, "hdk-source-blob")
        assert not output.exists()
    assert not (tmp_path / "clone").exists()


@pytest.mark.parametrize("flag, relative", [
    ("--skip-worktree", "build_hdk.py"),
    ("--assume-unchanged", "sample-workspace/src/main.c"),
])
def test_t3_06d_index_flags_in_the_source_directory_are_refused(tmp_path, flag, relative):
    """Successor r2 (review X3-R2-02): skip-worktree/assume-unchanged on any tracked file is refused."""
    with TemporaryWorktree(tmp_path / "worktree") as worktree:
        git("update-index", flag, "--", f"{HDK_SOURCE}/{relative}", cwd=worktree)
        output = tmp_path / "hdk"
        completed = run_builder(output, builder=worktree / HDK_SOURCE / "build_hdk.py")
        assert_refused(completed, "HDK_SOURCE_DIRTY", output, "hdk-source-index-flags")
        assert not output.exists()
    assert not (tmp_path / "worktree").exists()


def test_t3_07_trust_candidate_is_schema_valid_and_bound_to_the_release(built):
    output, completed = built
    result = strict_load(completed.stdout.strip())
    candidate_path = Path(result["trustCandidate"])
    candidate = load_json(candidate_path)
    validate("hdk-trust.schema.json", candidate)
    assert candidate["trustId"] == "m55-apb3-reference-hdk-1.0.0"
    manifest_bytes = (output / "hdk-manifest.json").read_bytes()
    manifest = strict_load(manifest_bytes)
    (entry,) = candidate["hdks"]
    assert entry == {
        "hdkId": "m55-apb3-reference-hdk",
        "version": "1.0.0",
        "manifestDigest": result["hdkManifestDigest"],
        "modelSha256": digest((output / "model/libVtop.so").read_bytes()),
        "runtime": manifest["runtimeIdentity"],
        "operatorNote": "Candidate written by build_hdk.py; review before use.",
    }
    assert entry["manifestDigest"] == digest(manifest_bytes)
    assert entry["modelSha256"] == next(item["sha256"] for item in manifest["files"]
                                        if item["path"] == "model/libVtop.so")


def test_t3_08_second_build_is_byte_identical(built, tmp_path):
    output, _completed = built
    second = tmp_path / "second" / "m55-apb3-reference-hdk-1.0.0"
    second.parent.mkdir()
    completed = run_builder(second)
    assert completed.returncode == 0, completed.stderr
    assert (second / "hdk-manifest.json").read_bytes() == (output / "hdk-manifest.json").read_bytes()
    assert (Path(str(second) + ".trust-candidate.json").read_bytes()
            == Path(str(output) + ".trust-candidate.json").read_bytes())


def test_t3_09_repinned_but_unreviewed_platform_description_is_refused(tmp_path):
    bundle = copy_bundle(tmp_path)
    repl = bytearray((bundle / "platform.repl").read_bytes())
    index = repl.index(b"Reference platform")
    repl[index] = ord("r")
    (bundle / "platform.repl").write_bytes(bytes(repl))
    receipt = load_json(bundle / "build-receipt.json")
    receipt["templates"]["platform.repl"]["sha256"] = digest(bytes(repl))
    receipt["templates"]["platform.repl"]["sizeBytes"] = len(repl)
    trust = repin_bundle(tmp_path, bundle, receipt)
    output = tmp_path / "hdk"
    assert_refused(run_builder(output, bundle=bundle, trust=trust), "HDK_PLATFORM_UNREVIEWED", output, "platform.repl")
    assert not output.exists()


def test_t3_10_committed_notices_without_section_three_are_invalid(tmp_path):
    with TemporaryWorktree(tmp_path / "worktree") as worktree:
        notices = worktree / HDK_SOURCE / "LICENSE-NOTICES.md"
        text = notices.read_text(encoding="utf-8")
        start = text.index("## Verilator runtime\n")
        end = text.index("## X-Verse reference RTL and firmware\n")
        notices.write_text(text[:start] + text[end:], encoding="utf-8")
        relative = f"{HDK_SOURCE}/LICENSE-NOTICES.md"
        git("-c", "user.name=DX-T003 test", "-c", "user.email=dx-t003-test@invalid", "-c", "commit.gpgsign=false",
            "-c", "core.hooksPath=/dev/null", "commit", "-q", "--no-verify", "-m",
            "T3-10: notices without section 3", "--", relative, cwd=worktree)
        assert git("status", "--porcelain=v1", "--untracked-files=all", "--", HDK_SOURCE,
                   cwd=worktree).stdout == b""
        output = tmp_path / "hdk"
        completed = run_builder(output, builder=worktree / HDK_SOURCE / "build_hdk.py")
        assert_refused(completed, "HDK_NOTICES_INVALID", output, "notices-section-count")
        assert not output.exists()
    assert not (tmp_path / "worktree").exists()


def test_t3_11_receipt_model_digest_mismatch_is_refused(tmp_path):
    bundle = copy_bundle(tmp_path)
    receipt = load_json(bundle / "build-receipt.json")
    assert receipt["artifacts"]["model"]["sha256"] == digest((bundle / "libVtop.so").read_bytes())
    receipt["artifacts"]["model"]["sha256"] = "sha256:" + "4" * 64
    trust = repin_bundle(tmp_path, bundle, receipt)
    output = tmp_path / "hdk"
    assert_refused(run_builder(output, bundle=bundle, trust=trust), "HDK_RECEIPT_MISMATCH", output, "model-digest")
    assert not output.exists()


def test_t3_12_notice_texts_equal_their_sources():
    data = (REPOSITORY / HDK_SOURCE / "LICENSE-NOTICES.md").read_bytes()
    assert len(data) <= 65536
    verilator = Path(environment("VERILATOR_SRC"))
    lgpl, artistic = (verilator / "LICENSE").read_bytes(), (verilator / "Artistic").read_bytes()
    spdx = re.findall(rb"^// SPDX-License-Identifier: (.+)$", (verilator / "include/verilated.h").read_bytes(), re.M)
    assert spdx == [NOTICE_SECTIONS[2][1].encode("ascii")]
    assert hashlib.sha256(lgpl).hexdigest() == VERILATOR_LICENSE_SHA256
    assert hashlib.sha256(artistic).hexdigest() == VERILATOR_ARTISTIC_SHA256
    sources = [
        (Path(environment("RENODE_ROOT")) / "licenses/renode-license").read_bytes(),
        (Path(environment("RVI_ROOT")) / "LICENSE").read_bytes(),
        lgpl + b"----\n" + artistic,
        (REPOSITORY / "LICENSE").read_bytes(),
    ]
    headers = [match.start() for match in re.finditer(rb"^## ", data, re.M)]
    assert headers[0] == 0 and len(headers) == 4
    for number, ((component, expression), source) in enumerate(zip(NOTICE_SECTIONS, sources)):
        end = headers[number + 1] if number + 1 < len(headers) else len(data)
        section = data[headers[number]:end]
        prefix = f"## {component}\nLicense: {expression}\n".encode("utf-8")
        assert section.startswith(prefix), component
        assert section[len(prefix):] == source, component
