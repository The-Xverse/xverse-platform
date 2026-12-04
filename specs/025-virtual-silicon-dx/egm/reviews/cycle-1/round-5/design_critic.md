# Design Critic (Goldfish) — DX cycle 1, round 5

Mode: REVIEW. Target: frozen `reviews/DX/cycle-1/round-5/target/` (platform 025 incl. `contracts/`, `probes/`; Studio 003). Standard: `feature-spec-standard.md`. Requirements input: the `xverse-dx` addendum (D-DX01..07, DX-FR-001..014). Read-only context: actual Studio code at `d2f11311` (via `git show`), platform `worktrees/platform-024` (024 spec, amendments, SDK, reference example), uvicorn 0.41.0 in the Studio `.venv`, and the pinned Renode tree under `$RENODE_ROOT`. I read no other reviewer's report, disposition or prior round.

Overall: the package meets the standard's structure. It has a problem statement, goals and non-goals, architecture, alternatives for each decision, risks, failure semantics and tests. The lane separation (no change to `SP/`, a separate DX package, a static dev descriptor and a separate evidence lane) is coherent. The RSP filter, ELF admission and HDK trust chain are specified carefully. The findings below are where the design disagrees with the real code, or where a consequence is missing or mis-stated.

---

## Blocker

### DXC1R5-D-01 — The dev-only launch fails in Studio's own parser: `--renode-root` alone is passed through to a launcher that requires all three formal flags
- **Location:** `design.md` §1 "Formal flags" (l.22), §2.1 (l.61), §4.1 step (4) (l.162), §7.2 "Argument hand-off" (l.218) and option table (l.226); `acceptance.md` DX-AC17 step (1); `spec.md` §3 Goals.
- **Evidence:**
  - The design requires that development use its own data root, "launched without the formal bundle/trust flags (only `--renode-root`)" (§2.1).
  - The canonical command is `xverse-studio-dx --data-dir <dev root> --renode-root <renode> --dx-hdk <hdk> --dx-hdk-trust <trust> --dx-policy <policy> --local-client` (§4.1).
  - The hand-off rule says DX declares `--renode-root` only as "a read-only mirror". Then "The DX options are removed from the copy; every other token, in order, is handed unchanged to Studio" (§7.2 (1)–(2)).
  - The actual launcher (`SP/host/launcher.py` @ `d2f11311`, l.70–72) does this:
    ```python
    rtl_options = (args.renode_root, args.rtl_reference_bundle, args.rtl_trust_record)
    if any(value is not None for value in rtl_options) and not all(value is not None for value in rtl_options):
        parser.error("--renode-root, --rtl-reference-bundle and --rtl-trust-record must be selected together.")
    ```
  - Even past this check, l.166 enrolls the formal provider whenever `renode_root` is set (`install_from_launcher(owned, renode_root=…, bundle_root=None, …)`).
  - The glossary itself says the three flags are "all or none, as in `xverse-studio`" (l.22). This contradicts the dev-only command.
  - No LA, CN or RR case launches with `--renode-root` alone and `--dx-*` (LA-02 compares formal launches only).
  - DX-AC17 step (1), L-12, L-17 and every live session on a development root depend on exactly this launch.
- **Impact:** The primary supported deployment, a development data root without formal enrollment, cannot start. M1-DX cannot close as designed.
- **Recommendation:** Make this a decision in §7.2 and rewrite the option table. Either:
  - (a) Give the dev lane its own `--dx-renode-root` (CN-07 and LA-10 updated). This is preferable: the formal flags keep their exact meaning.
  - (b) Have DX consume `--renode-root` from the pass-through when `--rtl-reference-bundle`/`--rtl-trust-record` are absent. Handle both the `=` and the separate-token forms.

  Add an LA case that launches dev-only and asserts that formal is not enrolled and dev is `available`.

---

## Major

### DXC1R5-D-02 — The browser sign-in form POST is refused by Studio's middleware in real browsers (`Referrer-Policy: no-referrer` ⇒ `Origin: null`)
- **Location:** `contracts/local-client-credential.md` §6 (l.47–49), §7 LC-19/LC-22; `design.md` D-DX08, §7.3, §8 "Web pages" row; `cli.md` CL-33.
- **Evidence:**
  - The page is "a static HTML page (no inline script …) containing one `<form method="post" action="/dx/sign-in">`". The exchange "requires the exact local Origin for this mutation".
  - `SP/api/app.py` @ `d2f11311` sets `result.headers["Referrer-Policy"] = "no-referrer"` on every response through `secure_response` (l.175). That includes responses for DX routes, because the middleware wraps `call_next`.
  - The Fetch standard ("append a request Origin header") serializes the Origin of a non-CORS, non-GET request whose referrer policy is `no-referrer` as `null`. A same-origin HTML form submission therefore sends `Origin: null`. This is the well-known failure mode of frameworks that check Origin (for example Django's "Origin checking failed - null").
  - The boundary middleware then answers 403, because `if mutation and origin != "http://" + host` (l.210).
  - LC-19, LC-22 and CL-33 drive the exchange with Python clients that set the exact Origin, so they cannot detect this. No browser e2e case covers `/dx/sign-in`. UI-01…UI-09 use the existing sign-in.
  - Related: a form-encoded body needs `python-multipart` if FastAPI `Form` is used. Studio's dependencies (fastapi, uvicorn, pydantic, psutil, xverse-xdl) do not include it, and DX may not change dependencies (`uv lock --check` unchanged). The contract does not say how the body is parsed.
- **Impact:** `xverse-dx studio --open`, the only way back into Studio without a restart (the stated reason for rejecting v1.3), fails in Chrome and Firefox. The browser shows a JSON 403 page.
- **Recommendation:** Use one of these:
  - Put `<meta name="referrer" content="same-origin">` in the page. The meta element updates the document's policy after the header.
  - Serve a same-origin script (`/dx/sign-in.js`, allowed by `script-src 'self'`) that performs a `fetch` POST, which always sends the Origin.

  Specify manual parsing of the `application/x-www-form-urlencoded` body (exact Content-Type, `urllib.parse.parse_qs`, single `t`, size cap). Add a real-browser Playwright case (DX-T008) that performs mint → navigation → POST → cookie → `GET /api/v1/session`.

### DXC1R5-D-03 — The DX shutdown fallback runs after Studio has released data-root ownership, so a quick relaunch still strands the session (D-DX21 claim is wrong)
- **Location:** `design.md` §7.2 "Signals and shutdown" (l.222), D-DX21; `runtime-roots.md` §7; NS-20, LA-08; DX-AC11 (m).
- **Evidence:**
  - The design says: "After `main()` returns or raises `DxShutdown`/`KeyboardInterrupt`, DX always runs its fallback … `dev_binding.close_backend_owner()` … (up to 15 s)". It also says only "the fallback was abandoned or the process was SIGKILLed — the only paths that strand".
  - In uvicorn 0.41.0 (`server.py` l.322–339), `capture_signals` restores the previous handlers and then calls `signal.raise_signal(captured_signal)` inside `uvicorn.run`. DX's handler therefore raises `DxShutdown` inside `_owned_main`, which runs within `with prepare_root(root) as prepared, own_root(prepared) as owned:` (launcher l.93–104).
  - The exception unwinds `own_root` before DX's fallback runs, so the data-root lock is free during the up-to-15 s fallback.
  - On double Ctrl+C (force exit) the lifespan shutdown was skipped (`if not self.force_exit: await self.lifespan.shutdown()`, l.300). The dev run record is still `running`.
  - A developer who presses Ctrl+C twice and immediately relaunches gets a new launcher that acquires the free root. Its startup reconciliation sees a backend-task run with no task. Because the old process has not yet written the terminal `state.json`, `_terminal_after_exit` finds no terminal report, and the run becomes `unknown`/`OWNERSHIP_UNKNOWN` (runs `service.py` l.992–1009). The run is stranded.
  - Two processes also write into the same data root concurrently, which breaks the single-owner invariant Studio's `own_root` enforces.
  - NS-20 relaunches only after the fallback finished, so it cannot see the race.
  - Related: when SIGHUP comes from closing the terminal (the motivating case of D-DX21), the first fallback step, `print(... file=stderr)`, raises `OSError(EIO)` on the hung-up tty. That aborts the `finally` sequence before `LocalClientIssuer.stop()`. NS-18 and LA-07 send SIGHUP with `kill` while the tty is alive.
- **Recommendation:**
  - Run the fallback inside the owned scope. Catch `DxShutdown`/`KeyboardInterrupt` in `dx_uvicorn_run` around the original `uvicorn.run` call (still inside `_owned_main`/`own_root`), close the dev owner there, then re-raise.
  - Wrap every diagnostic write in `try/except OSError`, and order the security- and lifecycle-relevant steps before the diagnostics.
  - Add an NS case that relaunches during the fallback and expects a terminal record, and an LA case that closes a real pty.

### DXC1R5-D-04 — Abbreviated Studio options desynchronize DX's view of the data root and port, which bypasses the `--formal-disposable-root` guard
- **Location:** `design.md` §7.2 (1) and (3) (l.218), option table (l.229); `tasks.md` LA-10 (l.47); `local-client-credential.md` §3 (`port`), §4.
- **Evidence:**
  - DX parses with `allow_abbrev=False` and mirrors `--data-dir`, `--port` and the formal flags. "(3) The data root DX uses is `--data-dir` if given, else `xverse_studio.host.launcher.default_root()`."
  - Studio's parser keeps the default `allow_abbrev=True` (inventory row "Launcher").
  - For `xverse-studio-dx --data /srv/formal … --formal-disposable-root`, DX does not recognize `--data`. It checks the formal ledger of `default_root()`, while Studio serves `/srv/formal`.
  - The guard "--formal-disposable-root requires a data root without formal claims" is therefore evaluated against the wrong root. `xverse-dx test` can then consume and fence a verification engineer's formal root, the exact harm D-DX18 exists to prevent.
  - In the same way, `--po 9000` leaves DX believing port 8765, so `local-client.json.baseUrl` points at the wrong instance. The `--local-client-dir` "not inside the data root" check also uses the wrong root.
  - LA-10 only proves that DX options and Studio options are not prefixes of each other. It does not cover abbreviations of the mirrored options.
- **Recommendation:** Do not derive root or port from DX's own mirror. Inside `dx_create_app` (which receives Studio's resolved `root` and `allowed_hosts`), perform:
  - the disposable-root ledger check,
  - the credential-directory containment check,
  - the port selection.

  Fail before serving. Alternatively, refuse any token that is a strict prefix of a Studio option string (taken from `xverse-studio --help`, CN-07). Add an LA case using `--data` and `--po`.

### DXC1R5-D-05 — The mandated multi-instance deployment collides on the port-agnostic `studio_session` cookie, and the consequence for the formal lane is unstated
- **Location:** `design.md` §2.1 (separate dev, formal and disposable data roots, so separate launchers), D-DX08, §7.3, §8; `local-client-credential.md` §6; `spec.md` §2.
- **Evidence:**
  - Deployment is "one Linux x86_64 workstation, one Unix account". Development, formal and disposable roots are separate launchers on `127.0.0.1` with different ports.
  - The exchange sets `Set-Cookie: studio_session=…; SameSite=Strict; Path=/` with no Domain, the same as Studio's login.
  - Cookies are scoped by host, not port (RFC 6265 §8.5), and same-site is also port-agnostic. Signing the browser into the dev Studio overwrites the formal Studio's cookie, and vice versa. The other tab then receives an unknown session and gets 401.
  - A formal Studio launched with plain `xverse-studio` can only be re-entered through its one-use, 300 s bootstrap, which means a restart. A restart fences a formal root that holds claims (024 post-restart fence, FU-1).
  - The sign-in URL is fixed to `http://127.0.0.1:<port>` (`baseUrl`), so the `localhost`-versus-`127.0.0.1` separation that Studio's `allowed_hosts` would permit is not used.
- **Impact:** Routine use of `xverse-dx studio --open` can lock the verification engineer out of the formal Studio. The documented remedy then costs the formal lane on that root. This is not mentioned in §8, §16 or the guide scope (DX-T011).
- **Recommendation:** State the consequence and mitigate it. Options:
  - Recommend or mandate distinct hostnames per instance, for example a dev sign-in URL on `localhost:<port>`.
  - Require formal launchers that share a browser to run as `xverse-studio-dx --local-client`, so `xverse-dx studio --open --data-dir <formal root>` can re-sign without a restart.

  Add the scenario to the guide and an e2e case with two instances in one browser context.

### DXC1R5-D-06 — Stranded-run slot exhaustion is a permanent failure for a daily-use lane, its remedy is destructive, and in-scope mitigations were not evaluated
- **Location:** `design.md` §1 "Stranded run", §7.8 (l.261), §11 "Stranded runs" (l.306), D-DX21, FU-2; `runtime-roots.md` §7.
- **Evidence:**
  - "each permanently occupies one of Studio's four active-run slots on that data root until FU-2, and with four strands (any lane) Studio refuses every start with `RESOURCE_BUSY` (remedy: a new data root)".
  - Confirmed in code: `Runs.start` refuses when `sum(r["state"] in ACTIVE …) >= 4` (runs `service.py` l.585), with `unknown ∈ ACTIVE`, and retention refuses active runs.
  - Strands come from SIGKILL, OOM kills, power or battery loss, hard reboots and abandoned fallbacks (see also D-03) during a session. A dev workstation is in sessions for long stretches (lease default 1800 s, up to 3540 s).
  - The remedy, a new data root, abandons the dev projects, firmware store, history and runtime roots of the old root. It also forces `retarget --new-project` in every workspace.
  - No alternative is evaluated. The package already writes Studio's `state.json` for dev runs through `DevStudioReport`, and Studio settles a backend-task run from a terminal report whose `ownerDigest`/`pid`/`createTime` match (`_terminal_after_exit`, l.889–907).
  - A DX-side post-mortem settlement is therefore feasible without editing `SP/`. At enrollment, for a previous-launch root whose `owner.lock` is free and whose ledger entry is `attempted`, DX could publish a terminal `failed`/cleanup `unknown` report for that run. PID-namespace teardown has already proven the process gone.
- **Recommendation:** Do one of the following and record the trade-off:
  - (a) Specify such a DX-side settlement (cleanup stays `unknown`, never `released`, so the "unknown stays unknown" rule holds) with an NS case.
  - (b) Make FU-2 a prerequisite of M1-DX acceptance.
  - (c) Raise this risk explicitly to the user as an acceptance condition.

  At minimum, add it to §16 as a risk with a measured-frequency assumption, and add it to D-DX13/D-DX19 alternatives.

### DXC1R5-D-07 — The base and DX4 rebase plan is out of date relative to the actual 024 branch, and main integration order is undefined
- **Location:** `START_HERE.md` Gates 2 (l.21); `design.md` §2.2 row "Original 024 M2" (l.69), §3.1 rows (l.98–102), §13 "Integration order" (l.340); `spec.md` DX-FR-013; `tasks.md` BD-01 (l.48), DX-T010 step 0 (l.93); Studio 003 README "Base".
- **Evidence:**
  - The design pins "024 M2 progress … `feature/024` at `97bc52dd85ae…` (RV-T005 + A-003 + A-004)". It calls Studio `ed193be7` "the final M1 pair" and asserts "Studio keeps `xverse-xdl` at the 024 pin". BD-01 hard-codes "`xverse-xdl` installed commit = `ba3439a7…`".
  - `feature/024-rtl-verification-studio` is at `67ae3c52b`. It contains an RV-T005 repair successor (`f9a3f9565`, "repair review round 1 findings (code commit)") and records the superseded evidence.
  - It also contains amendment **A-002** (PROPOSED, `fe7809dd5`/`67ae3c52b`). A-002 edits existing Studio tests, the compatibility checker and its manifest on top of `ed193be7`. It states (§1, C4): "SDK pin moved from `7e6f91e3` to the feature 024 candidate `ba3439a7` (interim); it moves again to the final candidate."
  - The 024 design also anticipates updating "pyproject/lock/compatibility/PLATFORM_REVISION together" (`design_draft.md` l.374).
  - The package mentions none of this. After the expected re-pin, BD-01 fails by construction. The dev `implementationDigest` (which includes `PLATFORM_REVISION`) changes. The "final M1 pair" may be superseded by an A-002 Studio commit.
  - Separately, `e1eb2ca5` is not an ancestor of platform `main` (024 M1 is unmerged). Yet §13 allows "M1-DX may be accepted and merged before 024 M2 integration". Merging DX would carry unaccepted or unmerged 024 commits into `main`, against the AGENTS.md rule to merge only the exact accepted artifacts.
- **Recommendation:**
  - Re-inventory `feature/024` at freeze time, including A-002 and the RV-T005 successor.
  - Make BD-01 compare against "the pin recorded by the rebased Studio base" rather than a literal value.
  - Add to DX-T010 step 0 the handling of an SDK re-pin (re-derived identities, BD-01, the CN seams, and the `m2-none` digests from the accepted M2 bundle).
  - State the main-integration dependency explicitly: DX merges only after 024 M1 (and A-002 if accepted) is accepted and on `main`, or the acceptance request names the 024 commits it carries.

---

## Nits

### DXC1R5-D-08 — `test --create-project` step ordering is circular and its JUnit behavior is unclear
- **Location:** `junit-mapping.md` §0, §0.1, §5.
- **Issues:**
  - §0's capacity check runs "one formal preflight of the project" before the first case. §0.1 creates the project "after the §0 checks", so with `--create-project` no project exists for the §0 preflight.
  - Step 5 ("exit per `cli.md` §3.2") does not say whether the JUnit file with skipped cases is written, which DX-FR-012 requires for "every refusal".
  - `--create-project` is redundant, since omitting `--project` already creates the project.
- **Recommendation:** Order the steps as disposable check → project creation or reuse → capacity preflight. Require the skipped-case JUnit file on every step-5 refusal.

### DXC1R5-D-09 — The Studio allocation contradicts D-DX08
- **Location:** `studio/003…/plan.md` §3; §5.
- **Issues:**
  - "the CLI never mints browser logins" is wrong: `studio --open` mints a one-use sign-in token through `POST /api/v1/dx/browser-sign-in`.
  - §5 lists FU-2 twice.
- **Recommendation:** Align the wording with D-DX08 and remove the duplicate.

### DXC1R5-D-10 — Stale reference in a normative schema
- **Location:** `dev-policy.schema.json` `description`.
- **Issue:** It cites "design.md 7.2; claim-retirement.md 4", a contract that no longer exists (per-launch roots replaced retirement). The schema is byte-copied into Studio (SCH-01).
- **Recommendation:** Fix the reference before the copy is made.

### DXC1R5-D-11 — The DX package escapes Studio's architecture checker
- **Location:** `design.md` §7.10.
- **Issue:** `scripts/check_architecture.py` scans only `services/studio-api/src/xverse_studio`. Its checks (no eval or exec, no shell execution, domain-dispatch rules, dependency direction) do not cover `xverse_studio_dx`. BD-02 checks only formal-provider imports and writes under `SP/`.
- **Recommendation:** Have BD-02 import and apply the checker's `inspect_source` to every `SDX/` module. This is a test-side reuse with no script edit.

### DXC1R5-D-12 — `doctor sandbox` probes a different bwrap than the one used at runtime
- **Location:** `cli.md` `doctor`.
- **Issue:** `doctor sandbox` uses `shutil.which("bwrap")`, while sessions use `policy.sandbox.bwrapPath` with a pinned digest.
- **Recommendation:** Probe the policy path, which status already knows.

### DXC1R5-D-13 — Empty runtime roots from failed launches distort pruning
- **Location:** `runtime-roots.md` §2, §5.
- **Issue:** The root is created at enrollment, before uvicorn binds. A failed launch (for example port in use, uvicorn `sys.exit(3)`) leaves an empty root that counts toward `runtimeRoots.keep`. That evicts history-bearing roots into `removable` sooner.
- **Recommendation:** Exclude zero-claim roots from the `keep` count, or classify them separately.

### DXC1R5-D-14 — An alternative for full runtime roots was not evaluated
- **Location:** D-DX13, §11.
- **Issue:** In-launch rotation to a fresh root when 128 claims are reached is not considered. A new service root has no predecessors, so the same logic as D-DX19 applies. As designed, a launcher left running for more than about three days at 40 sessions/day must be restarted (`RTL_DEV_RUN_ROOT_FULL`), which contradicts "no maintenance step is required".
- **Recommendation:** Evaluate the alternative, or state the restart cadence.

### DXC1R5-D-15 — No F5 latency budget despite full re-verification at preflight and dispatch
- **Location:** `design.md` §7.2 (`verify_current` "before every preflight/dispatch").
- **Issue:** Each verification walks and hashes the whole Renode closure. Measured on `$RENODE_ROOT`: 1,898 files, about 184 MB. It also re-hashes four packages' source and the model. That happens twice per F5, and no end-to-end F5 latency target or measurement is stated.
- **Recommendation:** State a budget and measure it in DX-T009, or cache the closure verification per launch keyed by (dev, inode, mtime_ns, size).

### DXC1R5-D-16 — RSP filter text conflicts with its own rules
- **Location:** `debug-session.md` §6.3.
- **Issues:**
  - `pending_injected = b"$E01#a6"` is a `bytes` literal that TT-7 forbids.
  - The claim that the allow-list "covers the packets GDB 15.2 and Cortex-Debug 1.12.1 sent in P5/P8" should list `!`. GDB sends it for `target extended-remote`; it is harmless because GDB ignores the reply, but it is not on the list.
- **Recommendation:** Specify `bytearray` constants. List `!` explicitly (relay or answer empty) so NS-02 does not count it as an unexpected `unsupported`.

### DXC1R5-D-17 — DX enrollment does not use Studio's anchored data root
- **Location:** `design.md` §7.2, `hdk.md` §7.
- **Issue:** `DEV.install_from_launcher(root, …)` receives a path. Studio's own enrollment receives the owned data-root anchor (`install_from_launcher(owned, …)`, launcher l.172; A-002 C3). The inbox, firmware store, runtime-root and installation-copy I/O are therefore path-based, not descriptor-anchored.
- **Recommendation:** State this as an accepted same-user residual, or capture the anchor (for example through a CN-pinned seam) and use it.

### DXC1R5-D-18 — An addendum UI item is dropped without a recorded reinterpretation
- **Location:** `design.md` §17.
- **Issue:** The addendum's Studio allocation lists "local HDK selection" in the UI. The design enrolls the HDK only at the launcher, and reinterpretation 4 covers only the mode selector.
- **Recommendation:** Add a reinterpretation row for HDK selection.

---

## Counts
- Blocker: 1 (D-01)
- Major: 6 (D-02 … D-07)
- Nit: 11 (D-08 … D-18)
- Total: 18
