#!/usr/bin/env bash
# Build test-owned RTL and HDK fixtures using the admitted Linux toolchain.
set -euo pipefail

if [[ $# != 5 && ( $# != 6 || ${6:-} != --studio-fixtures ) ]]; then
    printf 'Usage: %s REFERENCE_CHECKOUT PLATFORM_CHECKOUT RENODE_ROOT RVI_CHECKOUT OUTPUT [--studio-fixtures]\n' "$0" >&2
    exit 64
fi

reference_checkout=$(realpath -e -- "$1")
platform=$(realpath -e -- "$2")
renode=$(realpath -e -- "$3")
rvi=$(realpath -e -- "$4")
output=$(realpath -m -- "$5")
public_reference_origin=e1d5e77e00614b332c0e488be00c1c697233c968
helper_revision=c9692ca32c8c160e0c268bd0f5207359cee1626d

for path in "$reference_checkout" "$platform" "$renode" "$rvi" "$output"; do
    if [[ ! "$path" =~ ^/[a-zA-Z0-9._/+\-]+$ ]]; then
        printf 'The reference tools require plain ASCII paths.\n' >&2
        exit 64
    fi
done

git -C "$reference_checkout" merge-base --is-ancestor "$public_reference_origin" HEAD
test "$(git -C "$rvi" rev-parse HEAD)" = "$helper_revision"
test -z "$(git -C "$reference_checkout" status --porcelain --untracked-files=all)"
test -z "$(git -C "$platform" status --porcelain --untracked-files=all)"
if [[ "$output"/ == "$reference_checkout"/* || "$output"/ == "$platform"/* ]]; then
    printf 'The fixture output must be outside both source checkouts.\n' >&2
    exit 64
fi

bwrap=$(realpath -e -- "$(command -v bwrap)")
"$bwrap" --unshare-user --unshare-net --ro-bind / / -- /bin/true
# A fresh reference checkout and output keep prior receipts out of the run.
test ! -e "$reference_checkout/build/rtl-verification"
mkdir -m 0700 -- "$output"
export PYTHONDONTWRITEBYTECODE=1

reference="$reference_checkout/examples/rtl-cosim/m55-apb3/run.py"
build="$reference_checkout/build/rtl-verification"
base_args=(--renode-root "$renode" --rvi-root "$rvi" --build-dir "$build")

# Renode's Robot launcher resolves python3 on PATH. Use the same entry point.
python3 -I "$reference" qualify "${base_args[@]}" --trace-mode none | tee "$output/reference-qualification.log"
mapfile -t receipts < <(find "$build/evidence" -name verification-receipt.json -type f)
test "${#receipts[@]}" -eq 1
receipt=${receipts[0]}
bundle="$output/rtl-reference"
python3 -I "$reference" package "${base_args[@]}" --verification-receipt "$receipt" --output "$bundle" |
    tee "$output/reference-package.log"

hdk="$output/m55-apb3-reference-hdk-1.1.0"
python3 -I "$platform/examples/rtl-cosim/virtual-hdk/m55-apb3/build_hdk.py" \
    --bundle "$bundle" --formal-trust "$bundle.trust-candidate.json" --renode-root "$renode" \
    --hdk-version 1.1.0 --output "$hdk" | tee "$output/hdk-rebuild.log"

# Trace tests use the VCD build and trace-qualified bundle. The formal
# and HDK tests use the trace-off bundle packaged above.
python3 -I "$reference" qualify "${base_args[@]}" --trace-mode vcd | tee "$output/reference-vcd-qualification.log"
mapfile -t vcd_receipts < <(find "$build/evidence" -name verification-receipt.json -type f ! -path "$receipt")
test "${#vcd_receipts[@]}" -eq 1
vcd_bundle="$output/rtl-reference-vcd"
python3 -I "$reference" package "${base_args[@]}" --verification-receipt "${vcd_receipts[0]}" --output "$vcd_bundle" |
    tee "$output/reference-vcd-package.log"

if [[ ${6:-} == --studio-fixtures ]]; then
    # The Studio rerun tests enroll these exact paths and exercise a real M0-to-M2 change.
    studio_bundles="$build/bundles"
    mkdir -m 0700 -- "$studio_bundles"
    cp -a -- "$bundle" "$studio_bundles/m2r1-none"
    cp -a -- "$bundle.trust-candidate.json" "$studio_bundles/m2r1-none.trust-candidate.json"
    cp -a -- "$vcd_bundle" "$studio_bundles/m2r1-vcd"
    cp -a -- "$vcd_bundle.trust-candidate.json" "$studio_bundles/m2r1-vcd.trust-candidate.json"

    # This second-parent projection has the accepted historical M0 fixture bytes
    # with a public ancestry anchor. It is isolated from the current fixture tree.
    m0_revision=78faada87a4df251097c844b19cac122a3cc83bb
    m0_checkout="$output/m0-source"
    git -C "$platform" merge-base --is-ancestor "$m0_revision" HEAD
    git -C "$platform" worktree add --detach --no-checkout "$m0_checkout" "$m0_revision"
    git -C "$m0_checkout" sparse-checkout set examples/rtl-cosim/m55-apb3
    git -C "$m0_checkout" checkout --detach "$m0_revision"
    git -C "$m0_checkout" rev-parse HEAD 'HEAD^{tree}' > "$output/m0-source-revision.log"

    m0_reference="$m0_checkout/examples/rtl-cosim/m55-apb3/run.py"
    m0_build="$m0_checkout/build/rtl-verification"
    m0_args=(--renode-root "$renode" --rvi-root "$rvi" --build-dir "$m0_build")
    python3 -I "$m0_reference" qualify "${m0_args[@]}" --trace-mode none | tee "$output/m0-qualification.log"
    mapfile -t m0_receipts < <(find "$m0_build/evidence" -name verification-receipt.json -type f)
    test "${#m0_receipts[@]}" -eq 1
    m0_bundle="$studio_bundles/m0-final"
    python3 -I "$m0_reference" package "${m0_args[@]}" --verification-receipt "${m0_receipts[0]}" --output "$m0_bundle" |
        tee "$output/m0-package.log"

    mkdir -m 0700 -- "$output/m0-evidence"
    cp -- "${m0_receipts[0]}" "$m0_bundle"/{bundle-manifest,build-receipt,reference-provenance}.json "$output/m0-evidence/"
    cp -- "$m0_bundle.trust-candidate.json" "$output/m0-final.trust-candidate.json"
fi

runtime=$(mktemp -d /tmp/xvdx.XXXXXXXX)

# Every value contains plain ASCII path characters and can be sourced or
# appended to GITHUB_ENV by the calling verification workflow.
cat > "$output/test-environment" <<ENV
PLATFORM_WT=$reference_checkout
XVERSE_RTL_BUILD_DIR=$build
RENODE_ROOT=$renode
RVI_ROOT=$rvi
RTL_BUNDLE=$bundle
RTL_BUNDLE_M2=$bundle
RTL_TRUST_CANDIDATE=$bundle.trust-candidate.json
RTL_QUALIFICATION_DIR=$(dirname -- "$receipt")
STUDIO_RTL_TRACE_BUNDLE=$vcd_bundle
STUDIO_RTL_TRACE_TRUST=$vcd_bundle.trust-candidate.json
STUDIO_RTL_NONE_BUNDLE=$bundle
STUDIO_RTL_NONE_TRUST=$bundle.trust-candidate.json
DX_HDK=$hdk
DX_HDK_TRUST=$hdk.trust-candidate.json
DX_BWRAP=$bwrap
DX_PLATFORM_CONTRACTS=$platform/specs/025-virtual-silicon-dx/contracts
DX_SAMPLE_WORKSPACE=$platform/examples/rtl-cosim/virtual-hdk/m55-apb3/sample-workspace
DX_TEST_RUNTIME_BASE=$runtime
XDG_RUNTIME_DIR=$runtime
ENV
