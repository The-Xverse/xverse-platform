#!/bin/bash
# Usage: run.sh CASE [extra pytest args...]; writes out/CASE.{xml,log,exit,argv.json}
ST=$(cd "$(dirname "$0")" && pwd); CASE=$1; shift
cd $ST/src
ARGV=(-m pytest -q -p no:cacheprovider -o xfail_strict=true -rfE "$@" --junitxml=../out/$CASE.xml tests)
python3 -c 'import json,sys;print(json.dumps(sys.argv[1:]))' "${ARGV[@]}" > $ST/out/$CASE.argv.json
A002_CASE=$CASE PYTHONDONTWRITEBYTECODE=1 "$PY" "${ARGV[@]}" > $ST/out/$CASE.log 2>&1; echo $? > $ST/out/$CASE.exit
