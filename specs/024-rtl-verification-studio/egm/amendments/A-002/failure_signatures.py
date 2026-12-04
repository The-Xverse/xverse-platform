"""A-002 failure signatures and the section 9.3 pass check (stdlib only).

The authoritative input is a pytest JUnit XML report (`--junitxml`). Console logs are for display only.

derive XML [XML ...]
    Print the signatures of every failed or errored testcase, and the skipped/xfailed testcase IDs, as JSON.
    A testcase ID is "<classname>::<name>", so same-named tests in different modules are distinct.

check --junit XML --argv ARGV.json --exit-code N --baseline BASELINE.json [--scope full|files]
    Apply A-002 section 9.3. ARGV.json is the recorded pytest argument list (after "python").
    Exit 0 = pass; 1 = not passed (stop); 2 = input not parseable (stop).

derive-log LABEL=LOG [...]
    Historical: re-derive the console-log signatures retained in failure-signatures.json ("base"/"head").
"""
import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET

CRASH = re.compile(r"^([^\s:]+\.py):(\d+): ([A-Za-z_][\w.]*)$")
NORMALIZE = [
    (re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"), "<uuid>"),
    (re.compile(r"sha256:[0-9a-f]{64}"), "sha256:<hex>"),
    (re.compile(r"\b[0-9a-f]{64}\b"), "<hex>"),
    (re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?"), "<timestamp>"),
    (re.compile(r"\b[0-9a-f]{40}\b"), "<commit>"),
    (re.compile(r"\b1\d{9}(?:\.\d+)?\b"), "<epoch>"),
    (re.compile(r"0x[0-9a-f]+"), "<addr>"),
    (re.compile(r"(?<![\w.:/])/(?:[^\s'\"/]+/)+[^\s'\"]*"), "<path>"),
]
# Options that select, reorder, stop early or hide outcomes are not allowed in acceptance commands.
FORBIDDEN = re.compile(r"^(-k|-m|-x|--exitfirst|--maxfail(=.*)?|--lf|--last-failed|--ff|--failed-first|--sw|--stepwise"
                       r"|--stepwise-skip|--co|--collect-only|--ignore(=.*)?|--ignore-glob(=.*)?|--deselect=.*|--runxfail"
                       r"|--continue-on-collection-errors|--pdb|--trace|-p|--override-ini.*)$")
REQUIRED = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "xfail_strict=true", "-rfE"]


class InputError(Exception):
    pass


def normalize(text):
    for pattern, replacement in NORMALIZE:
        text = pattern.sub(replacement, text)
    return re.sub(r"\s+", " ", text).strip()


def testcases(path):
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as error:
        raise InputError(f"JUnit XML not parseable: {error}") from None
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    if not suites:
        raise InputError("no testsuite element")
    cases, declared = [], 0
    for suite in suites:
        declared += int(suite.get("tests", "-1"))
        cases += list(suite.iter("testcase"))
    if declared != len(cases):
        raise InputError(f"testsuite declares {declared} tests but contains {len(cases)} testcases")
    result = {}
    for case in cases:
        node = f'{case.get("classname", "")}::{case.get("name", "")}'
        if node in result:
            raise InputError(f"duplicate testcase ID {node}")
        children = [c for c in case if c.tag in ("failure", "error", "skipped")]
        if len(children) > 1:
            outcome = "error" if any(c.tag == "error" for c in children) else "failed"
            child = next(c for c in children if c.tag == ("error" if outcome == "error" else "failure"))
        elif not children:
            outcome, child = "passed", None
        elif children[0].tag == "skipped":
            outcome = "xfailed" if children[0].get("type") == "pytest.xfail" else "skipped"
            child = children[0]
        else:
            outcome, child = ("failed" if children[0].tag == "failure" else "error"), children[0]
        result[node] = {"outcome": outcome, "child": child}
    return result


def signature(node, child):
    message = (child.get("message") or "").split("\n", 1)[0]
    crashes = [CRASH.match(l) for l in (child.text or "").splitlines() if CRASH.match(l)]
    crash = crashes[-1] if crashes else None
    exc = crash.group(3) if crash else ""
    normalized = normalize(message)
    return {"exceptionType": exc, "location": f"{crash.group(1)}:{crash.group(2)}" if crash else "",
            "normalizedMessage": normalized, "key": f"{node} | {exc} | {normalized}"}


def derive(paths):
    out = {}
    for path in paths:
        cases = testcases(path)
        out[path] = {
            "testcases": len(cases),
            "failures": {n: {"outcome": c["outcome"], **signature(n, c["child"])}
                         for n, c in sorted(cases.items()) if c["outcome"] in ("failed", "error")},
            "skipped": sorted(n for n, c in cases.items() if c["outcome"] == "skipped"),
            "xfailed": sorted(n for n, c in cases.items() if c["outcome"] == "xfailed"),
        }
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


def module_of(path):
    return path[:-3].replace("/", ".") if path.endswith(".py") else None


def in_files(node, modules):
    classname = node.split("::", 1)[0]
    return any(classname == m or classname.startswith(m + ".") for m in modules)


def check(argv):
    parser = argparse.ArgumentParser(prog="failure_signatures.py check")
    parser.add_argument("--junit", required=True)
    parser.add_argument("--argv", required=True)
    parser.add_argument("--exit-code", type=int, required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--scope", choices=["full", "files"], default="full")
    args = parser.parse_args(argv)
    try:
        baseline = json.load(open(args.baseline, encoding="utf-8"))["junit"]
        command = json.load(open(args.argv, encoding="utf-8"))
        if not isinstance(command, list) or not all(isinstance(a, str) for a in command):
            raise InputError("argv must be a JSON list of strings")
        cases = testcases(args.junit)
    except (InputError, OSError, ValueError, KeyError) as error:
        print(json.dumps({"pass": False, "reasons": ["INPUT_ERROR"], "detail": str(error)}))
        return 2
    reasons = []
    # 1. The recorded command: fixed options, exactly the allowed deselections, no selection or early stop.
    if command[:len(REQUIRED)] != REQUIRED:
        reasons.append("ARGV_REQUIRED_OPTIONS_MISSING")
    rest, deselected, positional, junit_flags = command[len(REQUIRED):], [], [], 0
    i = 0
    while i < len(rest):
        arg = rest[i]
        if arg == "--deselect" and i + 1 < len(rest):
            deselected.append(rest[i + 1]); i += 2; continue
        if arg == "--owned-failure-dir" and i + 1 < len(rest):
            i += 2; continue
        if arg.startswith("--junitxml="):
            junit_flags += 1; i += 1; continue
        if FORBIDDEN.match(arg) or arg.startswith("-"):
            reasons.append(f"ARGV_FORBIDDEN:{arg}"); i += 1; continue
        positional.append(arg); i += 1
    if junit_flags != 1:
        reasons.append("ARGV_JUNITXML_MISSING")
    if sorted(deselected) != sorted(baseline["deselected"]):
        reasons.append("ARGV_DESELECTION_CHANGED")
    if args.scope == "full":
        if positional != ["tests"]:
            reasons.append("ARGV_SCOPE_NOT_FULL")
        modules = None
    else:
        modules = [module_of(p) for p in positional]
        if not positional or None in modules:
            reasons.append("ARGV_FILES_INVALID")
            modules = [m for m in modules if m]
    def scoped(ids):
        return sorted(ids) if modules is None else sorted(n for n in ids if in_files(n, modules))
    # 2. Totals and outcome sets against the recorded baseline.
    total = len(cases)
    if args.scope == "full" and total < baseline["selected"]:
        reasons.append("SELECTED_BELOW_BASELINE")
    if total == 0:
        reasons.append("NO_TESTCASES")
    skipped = sorted(n for n, c in cases.items() if c["outcome"] == "skipped")
    xfailed = sorted(n for n, c in cases.items() if c["outcome"] == "xfailed")
    if skipped != scoped(baseline["skipped"]):
        reasons.append("SKIPPED_SET_CHANGED")
    if xfailed != scoped(baseline["xfailed"]):
        reasons.append("XFAILED_SET_CHANGED")
    # 3. Every failure and error must match a known entry by ID, type, message and location.
    known = {k: v for k, v in baseline["known"].items() if modules is None or in_files(v["id"], modules)}
    by_signature = {(v["key"], v["location"]): k for k, v in known.items()}
    matched, unmatched = {}, {}
    for node, case in sorted(cases.items()):
        if case["outcome"] not in ("failed", "error"):
            continue
        sig = signature(node, case["child"])
        kid = by_signature.get((sig["key"], sig["location"])) if case["outcome"] == "failed" else None
        if kid:
            matched[node] = kid
        else:
            unmatched[node] = {"outcome": case["outcome"], "exceptionType": sig["exceptionType"], "location": sig["location"]}
    if unmatched:
        reasons.append("UNMATCHED_FAILURES")
    # 4. Each known entry must have run: absent or skipped is not "passing".
    known_passed, known_absent, known_not_run = [], [], []
    for kid, entry in sorted(known.items()):
        case = cases.get(entry["id"])
        if case is None:
            known_absent.append(kid)
        elif case["outcome"] in ("skipped", "xfailed"):
            known_not_run.append(kid)
        elif case["outcome"] == "passed":
            known_passed.append(kid)
    if known_absent:
        reasons.append("KNOWN_ABSENT")
    if known_not_run:
        reasons.append("KNOWN_NOT_RUN")
    # 5. The pytest exit code must agree with the outcomes.
    bad = len(matched) + len(unmatched)
    if args.exit_code not in (0, 1) or (args.exit_code == 0) != (bad == 0):
        reasons.append(f"EXIT_CODE_INCONSISTENT:{args.exit_code}")
    transient = baseline.get("transient", {})
    verdict = {
        "pass": not reasons, "reasons": reasons, "scope": args.scope, "testcases": total,
        "counts": {o: sum(1 for c in cases.values() if c["outcome"] == o)
                   for o in ("passed", "failed", "error", "skipped", "xfailed")},
        "deselected": len(deselected), "matched": matched, "unmatched": unmatched,
        "knownPassed": known_passed, "knownAbsent": known_absent, "knownNotRun": known_not_run,
        # Section 9.3 rerun allowance applies only when this is true.
        "transientCandidate": (reasons == ["UNMATCHED_FAILURES"] and list(unmatched) == [transient.get("id")]
                               and unmatched[transient.get("id")]["exceptionType"] == transient.get("exceptionType")),
    }
    print(json.dumps(verdict, indent=1, sort_keys=True))
    return 0 if not reasons else 1


# ---- historical console-log derivation (reproduces failure-signatures.json "base"/"head") ----
HEADER = re.compile(r"^_+ (test_\S+?) _+$")


def derive_log(arguments):
    out = {}
    for arg in arguments:
        label, path = arg.split("=", 1)
        text = open(path, encoding="utf-8").read()
        failed = re.findall(r"^FAILED (\S+)", text, re.M)
        start = text.find("= FAILURES =")
        lines = text[start:text.find("short test summary info", start)].splitlines()
        sections, name, body = {}, None, []
        for line in lines:
            match = HEADER.match(line)
            if match:
                if name:
                    sections[name] = body
                name, body = match.group(1), []
            elif name:
                body.append(line)
        if name:
            sections[name] = body
        result = {}
        for node in failed:
            names = [n for n in sections if node.endswith("::" + n)]
            if len(names) != 1:
                raise SystemExit(f"ambiguous or missing section for {node}")
            body = sections[names[0]]
            first_e = next((l[1:].strip() for l in body if l.startswith("E ")), "")
            crashes = [CRASH.match(l) for l in body if CRASH.match(l)]
            crash = crashes[-1] if crashes else None
            exc = crash.group(3) if crash else ""
            message = normalize(first_e)
            result[node] = {"outcome": "failed", "exceptionType": exc,
                            "location": f"{crash.group(1)}:{crash.group(2)}" if crash else "",
                            "normalizedMessage": message, "key": f"{node} | {exc} | {message}"}
        out[label] = result
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "check":
        raise SystemExit(check(sys.argv[2:]))
    if command == "derive":
        try:
            raise SystemExit(derive(sys.argv[2:]))
        except InputError as error:
            raise SystemExit(f"INPUT_ERROR: {error}")
    if command == "derive-log":
        raise SystemExit(derive_log(sys.argv[2:]))
    raise SystemExit(__doc__)
