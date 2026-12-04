#!/bin/bash
# A-002 section 9 S-A acceptance run (items 1 and 3) in the studio-002 Git checkout.
source <build-root>/env.sh
O=$VSDX_ROOT/scratch/a002-s-a
A2=$PLATFORM_WT/specs/024-rtl-verification-studio/egm/amendments/A-002
# Run-private TMPDIR (A-002 section 3 "private scratch directory"): attempt 1 lost its pytest basetemp
# to an external prune of the shared scratch<tmp>/pytest-of-<user> directory.
export TMPDIR=$O/tmp; rm -rf $TMPDIR; mkdir -p $TMPDIR
cd $STUDIO_WT || exit 9
others() { pgrep -f 'python[0-9.]* -m pytest' | grep -v -x -e "$$" -e "${OURPID:-0}" ; }
# wait (bounded 4 h) for an idle host
for i in $(seq 1 1440); do [ -z "$(others)" ] && break; sleep 10; done
date -u +%FT%TZ > $O/started.txt
git status --porcelain > $O/status-before.txt
RUNENV=(env -u PYTEST_ADDOPTS -u PYTEST_PLUGINS PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$STUDIO_WT/services/studio-api/src)
"${RUNENV[@]}" .venv/bin/python -c 'import os,sys,xverse_studio,pytest;print(xverse_studio.__file__);print(sys.version.split()[0], pytest.__version__);print({k:os.environ.get(k) for k in ("PYTEST_ADDOPTS","PYTEST_PLUGINS","PYTEST_DISABLE_PLUGIN_AUTOLOAD","PYTHONPATH")})' > $O/import-identity.txt 2>&1
monitor() { while sleep 20; do n=$(pgrep -f 'python[0-9.]* -m pytest' | wc -l); echo "$(date -u +%FT%TZ) pytest_procs=$n $(pgrep -af 'python[0-9.]* -m pytest' | grep -v -- "$1" | grep -c .)"; done; }
X1=tests/contract/test_capabilities.py::test_studio_required_hosts_and_verified_hosts_are_separate_from_provider_declarations
X2=tests/contract/test_platform_argus.py::test_unsupported_host_reports_actionable_integration_limit
PFX=(-m pytest -q -p no:cacheprovider -o xfail_strict=true -rfE)
# item 1: six edited files
mkdir -p $O/owned-1 $O/owned-3
ARGV1=("${PFX[@]}" --owned-failure-dir $O/owned-1 --junitxml=$O/edited.xml tests/contract/test_profiles.py tests/integration/test_model_roundtrip.py tests/integration/test_project_import.py tests/integration/test_project_inspection.py tests/integration/test_deployment_variants.py tests/platform/test_root_ownership.py)
python3 -I -c 'import json,sys;print(json.dumps(sys.argv[1:]))' "${ARGV1[@]}" > $O/edited.argv.json
monitor "$O/edited.xml" > $O/edited.concurrency.txt & M=$!
"${RUNENV[@]}" .venv/bin/python "${ARGV1[@]}" > $O/edited.log 2>&1; echo $? > $O/edited.exit
kill $M
# item 3: full suite
ARGV3=("${PFX[@]}" --owned-failure-dir $O/owned-3 --deselect $X1 --deselect $X2 --junitxml=$O/full.xml tests)
python3 -I -c 'import json,sys;print(json.dumps(sys.argv[1:]))' "${ARGV3[@]}" > $O/full.argv.json
monitor "$O/full.xml" > $O/full.concurrency.txt & M=$!
"${RUNENV[@]}" .venv/bin/python "${ARGV3[@]}" > $O/full.log 2>&1; echo $? > $O/full.exit
kill $M
git status --porcelain > $O/status-after.txt
python3 -I $A2/failure_signatures.py check --junit $O/full.xml --argv $O/full.argv.json --exit-code $(cat $O/full.exit) --baseline $A2/failure-signatures.json --scope full > $O/full.verdict.json; echo $? > $O/full.verdict.exit
date -u +%FT%TZ > $O/finished.txt
