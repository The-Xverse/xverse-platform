#!/usr/bin/env bash
# Offline verification on the exact assembled revisions before advancing the local main refs.
set -euo pipefail
root=$1
worktree=$2
out=$3
expected=$4
kit_root="$root/scratch/dx-t011-paired-e38/kit"
export VSDX_ROOT="$root"
source "$kit_root/paired-env.sh"
expected_main=$5
studio_expected=$6
studio_main=$7
cd "$worktree"
KIT="$kit_root"
mkdir "$out"
export DX_OWN_WORKTREES=platform-dx-main-verify,studio-main-dx
export DX_RUN_PID=$$
export DX_RUN_TAG=dx-t011-platform-assembled-main
export DX_RESERVATION_PATH="$root/HOST-RESERVED"
export DX_ABORT_RECORD="$out/abort.txt"
export DX_OWN_RESERVATION="DX-T011 assembled platform verification, $(date -u +%Y-%m-%dT%H:%M:%SZ)"
source "$KIT/reservation.sh"
python3 -I "$KIT/gate.py" wait "$out/gate.log" assembled-platform 10800
reserve
arm_release

capture_candidate() {
  git rev-parse HEAD 'HEAD^{tree}' refs/heads/main
  status=$(git status --porcelain --untracked-files=all)
  printf '%s\n' "$status"
  test -z "$status"
  test "$(git rev-parse HEAD)" = "$expected"
  test "$(git rev-parse refs/heads/main)" = "$expected_main"
}
capture_candidate > "$out/candidate-before.txt"
capture_studio() {
  git -C "$STUDIO_DX_WT" rev-parse HEAD 'HEAD^{tree}' refs/heads/main
  status=$(git -C "$STUDIO_DX_WT" status --porcelain --untracked-files=all)
  printf '%s\n' "$status"
  test -z "$status"
  test "$(git -C "$STUDIO_DX_WT" rev-parse HEAD)" = "$studio_expected"
  test "$(git -C "$STUDIO_DX_WT" rev-parse refs/heads/main)" = "$studio_main"
}
capture_studio > "$out/studio-candidate-before.txt"
"$STUDIO_DX_WT/.venv/bin/python" -m pytest --version > "$out/studio-tool-versions.txt"
cat > "$out/studio-selection.txt" <<'CASES'
tests/contract/test_platform_owner.py::test_two_normal_stop_runs_keep_same_core_with_owned_children_only
tests/contract/test_platform_owner.py::test_host_recovery_preserves_original_sources_and_owner_history_then_runs_again
tests/contract/test_dx_cli.py::test_cl13_pending_run_ended_by_attach_timeout_is_terminal_then_fresh
tests/contract/test_dx_cli.py::test_cl36_pending_unknown_current_owner_is_kept_until_adoption
tests/contract/test_dx_boundaries.py::test_bd01_formal_inventory_unchanged_and_sdk_pin_equals_the_base
tests/integration/test_dx_formal_preservation.py::test_fp02_formal_identity_and_readiness_are_preserved_under_the_dx_launcher
CASES
mapfile -t studio_selection < "$out/studio-selection.txt"
run_studio() (
  cd "$STUDIO_DX_WT"
  export DX_HDK="$out/m55-apb3-reference-hdk-1.1.0"
  export DX_HDK_TRUST="$DX_HDK.trust-candidate.json"
  timeout 1800 .venv/bin/python -m pytest -p no:cacheprovider -rA -v \
    --basetemp="$TMPDIR/dx-t011-e38-delivery-studio" --junitxml="$out/studio-junit.xml" "${studio_selection[@]}"
)

{
  uname -srm
  git --version
  uv --version
  .venv/bin/python --version
  .venv/bin/python -m pytest --version
  cmake --version
  ninja --version
  c++ --version
  arm-none-eabi-gcc --version
  printf '%s\n' 'Renode input selected by the admitted DX test environment.'
} > "$out/tool-versions.txt"
sha256sum uv.lock "$KIT/p0-argv.json" "$KIT/gate.py" "$KIT/hostcheck.py" \
  "$KIT/reservation.sh" "$root/dx-test-env.sh" "$root/env.sh" > "$out/configuration-inputs.sha256"
sha256sum "$RTL_BUNDLE_M2/bundle-manifest.json" "$RTL_BUNDLE_M2/build-receipt.json" \
  "$RTL_BUNDLE_M2/libVtop.so" "$RTL_BUNDLE_M2.trust-candidate.json" > "$out/bundle-inputs.sha256"
cp "$KIT/p0-argv.json" "$out/platform-selection.json"
mapfile -t selection < <(python3 -I -c 'import json,sys; print("\n".join(arg for arg in json.load(open(sys.argv[1])) if arg.startswith(("tests/", "examples/"))))' "$out/platform-selection.json")
test "${#selection[@]}" = 79

start=$(date -u +%Y-%m-%dT%H:%M:%SZ)
python3 -I "$KIT/hostcheck.py" sample "$out" "$out/.sampler-stop" > "$out/host-samples.log" 2>&1 &
sampler=$!
export XVERSE_XCOM_TOOLCHAIN="$root/toolchains/xcom-prefix-7e6"
export XVERSE_XCOM_PACKAGE_MANIFEST="$root/toolchains/xcom-packages-7e6/package-manifest.json"
export XVERSE_XCOM_T025_TEST_TOOLCHAIN=/
export XVERSE_RTL_BUILD_DIR="$PLATFORM_WT/build/rtl-verification"
export PYTHONDONTWRITEBYTECODE=1
export XVERSE_MPX_NATIVE_EXCHANGE="$out/native/tests/maestro_public/native/xverse_maestro_public_native_exchange"

run() {
  local name=$1
  shift
  local result=0
  "$@" > "$out/$name.log" 2>&1 || result=$?
  printf '%s\n' "$result" > "$out/$name.exit"
  return "$result"
}
code=0
run native-configure cmake -S . -B "$out/native" -G Ninja -DBUILD_TESTING=ON &&
run native-build cmake --build "$out/native" --target xverse_maestro_public_native_exchange &&
run platform-pytest timeout 10800 .venv/bin/python -m pytest -p no:cacheprovider -rA -v \
  --basetemp="$out/pytest-temp" --junitxml="$out/platform-junit.xml" \
  "${selection[@]}" examples/rtl-cosim/virtual-hdk/tests &&
run hdk-rebuild .venv/bin/python -I examples/rtl-cosim/virtual-hdk/m55-apb3/build_hdk.py \
  --bundle "$RTL_BUNDLE_M2" --formal-trust "$RTL_BUNDLE_M2.trust-candidate.json" \
  --renode-root "$RENODE_ROOT" --hdk-version 1.1.0 --output "$out/m55-apb3-reference-hdk-1.1.0" &&
run studio-pytest run_studio || code=$?
end=$(date -u +%Y-%m-%dT%H:%M:%SZ)
printf '%s\n' "$end" > "$out/tests-ended.txt"
sleep 11
touch "$out/.sampler-stop"
wait "$sampler"
python3 -I "$KIT/gate.py" verdict "$out/host-samples.log" "$start" "$end" "$out/verdict.json"
capture_candidate > "$out/candidate-after.txt"
cmp "$out/candidate-before.txt" "$out/candidate-after.txt"
capture_studio > "$out/studio-candidate-after.txt"
cmp "$out/studio-candidate-before.txt" "$out/studio-candidate-after.txt"
python3 -I "$KIT/hostcheck.py" run-temporaries "$$" "$TMPDIR/dx-t011-e38-delivery-studio" > "$out/studio-temporary-survivors.txt"
test "$(cat "$out/studio-temporary-survivors.txt")" = 0
python3 -I "$KIT/hostcheck.py" run-temporaries "$$" "$out" > "$out/temporary-survivors.txt"
test "$(cat "$out/temporary-survivors.txt")" = 0
release
if test -e "$DX_RESERVATION_PATH"; then
  printf '%s\n' 'A reservation exists after releasing this run marker.' > "$out/reservation-after.txt"
else
  printf '%s\n' 'No reservation remains.' > "$out/reservation-after.txt"
fi
printf '%s\n' "$code" > "$out/combined.exit"
test "$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["verdict"])' "$out/verdict.json")" = valid
exit "$code"
