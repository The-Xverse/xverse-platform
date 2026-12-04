# Contract — launcher-minted local client credential and one-use browser sign-in

Status: PLANNED. Requirements: DX-FR-004, DX-FR-010, DX-FR-012. Task: DX-T004 (`SDX/local_client.py`, DX launcher flag). Acceptance: DX-AC04 (LC-01…LC-14, LC-17…LC-25), DX-AC05 (LC-19; UI-11 drives the exchange in a real browser), DX-AC15 (LC-15), DX-AC16c (LC-07, LC-16).

## 1. Problem and constraint
Studio's only login is a single-use 300 s bootstrap for the browser. A CLI needs its own ordinary session, and a browser that missed the bootstrap (or whose 24 h session expired) needs a way back in without a restart. 025 may not edit `SP/` (formal identity, `design.md` §2.3), so no Studio route or middleware changes: the CLI credential is created by trusted host code (the DX launcher) in Studio's session store exactly as Studio's login does, and the browser sign-in exchange is a DX route **outside `/api/`**, where Studio's middleware requires no session but still enforces Host and the exact Origin for mutations (§6).

## 2. Threat model
| Actor | Must / must not |
| --- | --- |
| Same local user | Already able to write `studio.sqlite` and so to create sessions; the credential is a convenience, not a new capability. |
| Other local users | Cannot read the 0600 file in a 0700 directory outside the data root; need the cookie to use the API. |
| Web content | No cookie is ever set in a browser by this feature; Host/Origin/CSRF unchanged. |
| Backups | The secret is never under the data root, so `--backup-full` never copies it; only session digests (no secrets) are kept in `<data-root>/dx/local-client-issued.json`. |

## 3. `LocalClientIssuer` (`SDX/local_client.py`)
```python
class LocalClientIssuer:
    def __init__(self, *, store, data_root: Path, credential_dir: Path, port: int): ...
    def start(self) -> None   # purge, issue, write file, start rotation thread
    def stop(self) -> None    # stop thread, purge own sessions, remove file
```
- **Credential directory:** `--local-client-dir`, else `${XDG_STATE_HOME:-$HOME/.local/state}/xverse-studio-dx/<dataRootKey>` with `dataRootKey` = first 16 hex of SHA-256 over the UTF-8 real path of the data root; every component created 0700 if absent and verified real/owned/0700. The default is deliberately **not** under `$XDG_RUNTIME_DIR`: systemd-logind removes that directory when the user's last session ends, which would delete the credential of a launcher that outlives the login. The directory is kept across logout and restarts; only the file is removed at stop.
- **Issue:** `token = secrets.token_urlsafe(32)`; record `{"csrfToken": secrets.token_urlsafe(32), "expiresAt": now + 86400}` with `store.put("session", sha256_hex(token), record)` (same shape as browser sessions; `valid_session` accepts it); append `{digest, expiresAt}` to the issued list.
- **Issued list** `<data-root>/dx/local-client-issued.json` (0600, `dx/` 0700): `{"schemaVersion":"xverse.dx-local-client-issued/1.0","entries":[{"digest":"<64 hex>","expiresAt":<float>}]}`, ≤ 4 entries; atomic temp + `os.replace`.
- **Start:** read the issued list (missing → empty; malformed → treat as empty and log `DX_LOCAL_CLIENT_STATE_INVALID`); delete every listed session record (`DELETE FROM records WHERE kind='session' AND id=?` inside `store.tx()`), write an empty list; issue one session; write the credential file.
- **Rotation (wall-clock driven):** a daemon thread checks every `ROTATION_CHECK_SECONDS = 60` (module constant) and rotates when **any** holds: `current.expiresAt - time.time() < ROTATE_BEFORE_SECONDS` (`= 43200`, module constant; wall clock, so a suspend of any length is detected at the first check after resume), the credential file is missing, or its bytes differ from the bytes last written. Rotation issues a new session, rewrites the file (recreating the directory 0700 if it was removed), then deletes every listed session except the new one and the one it replaced; so ≤ 2 live CLI sessions exist and a CLI that read the previous cookie keeps a valid session for ≥ 12 h of wall time (far beyond the longest CLI wait of 360 s). If the workstation was suspended past both expiries, the first check after resume (≤ 60 s) issues a fresh session; a CLI that gets 401 meanwhile re-reads the file once (§4) and, if still refused, exits `DX_AUTH_FAILED` with the hint "retry within 60 s; the launcher rotates the local client credential after resume".
- **Stop:** delete all listed session records, empty the list, unlink the credential file if its bytes are still the ones written.
- **Crash:** the next `start` purges every listed session.
- **Lifecycle robustness:** `stop()` runs in the launcher's `finally` (also after a port-bind failure or `DxShutdown`, `design.md` §7.2).

Credential file `local-client.json` (0600, written with `O_CREAT|O_EXCL` temp + `os.replace`):
```json
{"schemaVersion": "xverse.dx-local-client/2.0", "baseUrl": "http://127.0.0.1:8765", "host": "127.0.0.1:8765",
 "sessionCookie": "<token>", "csrfToken": "<csrf>", "expiresAt": 1795000000.0,
 "dataRootKey": "<16 hex>", "launcherInstanceId": "<32 hex>"}
```

## 4. CLI use (`SDX/cli/client.py`)
Locate the file with `--local-client-dir`, else `$XVERSE_DX_LOCAL_CLIENT_DIR`, else `${XDG_STATE_HOME:-$HOME/.local/state}/xverse-studio-dx/<dataRootKey of the resolved data root>`; read with `O_NOFOLLOW`; regular, owner euid, mode 0600, ≤ 4 KiB, exact schema, `baseUrl == "http://127.0.0.1:<port>"` (else `DX_CREDENTIAL_MISSING`/`DX_CREDENTIAL_UNSAFE`, exit 4). Send `Cookie: studio_session=<cookie>`, `Host`, `Origin = "http://"+host`, `x-studio-contract-version: 1.0`, `x-csrf-token` on mutations. On a 401, re-read the file once (rotation) and retry the same request once; a second 401 → `DX_AUTH_FAILED` exit 4. No session is created or deleted by the CLI.

## 5. Rollback residual
If the DX launcher crashed and the operator then runs `xverse-studio` instead, the CLI sessions listed in `dx/local-client-issued.json` stay valid until their `expiresAt` (≤ 24 h), because only a DX start purges them; the guide documents this (purge by one `xverse-studio-dx` start, or wait).

## 6. Browser sign-in exchange
- **Mint:** `POST /api/v1/dx/browser-sign-in` (ordinary `/api/` route: session cookie + CSRF + exact Origin; body `{}`; no Idempotency-Key) → 201 `{"signInUrl": "http://<host>/dx/sign-in#<token>", "expiresAt": <float>}` with `token = secrets.token_urlsafe(32)` (43 characters `[A-Za-z0-9_-]`) and `<host>` = the credential's `host` (`127.0.0.1:<port>`); the launcher keeps only `{sha256(token): expiresAt}` in memory (≤ 4 outstanding; a 5th mint evicts the oldest), validity 120 s. 404 unless the launcher runs with `--local-client`.
- **Page:** `GET /dx/sign-in` (outside `/api/`, no session needed) returns a constant HTML document (≤ 2 KiB, no inline script, no inline event handler) with a status paragraph, a `<noscript>` notice ("Enable JavaScript to sign in.") and `<script src="/dx/sign-in.js"></script>`. `GET /dx/sign-in.js` returns a constant same-origin script (`Content-Type: text/javascript`), allowed by Studio's CSP `script-src 'self'` (CN-05). The token is in the URL **fragment**, which browsers never send to the server and which is not part of the `Referer`.
- **Script (exact behavior):** read `location.hash.slice(1)`; if it does not match `^[A-Za-z0-9_-]{43}$` show "This sign-in link is invalid." and stop; `history.replaceState(null, "", "/dx/sign-in")` (removes the token from the address bar and history); `fetch("/dx/sign-in", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({token}), credentials: "same-origin", referrerPolicy: "same-origin", redirect: "error"})`; on status 204 `location.replace("/")`; otherwise show "This sign-in link is invalid or expired; run `xverse-dx studio --open` again." `referrerPolicy: "same-origin"` makes the browser serialize the request's `Origin` for this same-origin POST, although Studio sends `Referrer-Policy: no-referrer` for the document (with `no-referrer` a POST would carry `Origin: null`, which Studio's middleware refuses).
- **Exchange:** `POST /dx/sign-in` (outside `/api/`; Studio's middleware requires the exact local Origin for this mutation): require `Content-Type: application/json`; read `await request.body()`; length ≤ 1024 bytes; `json.loads` with duplicate-key refusal into an object with **exactly one** key `token` whose value matches `^[A-Za-z0-9_-]{43}$`; no form parsing and no `python-multipart`. Under a lock: digest present and unexpired → remove it (single use), create `{"csrfToken": secrets.token_urlsafe(32), "expiresAt": now + 86400}` with `store.put("session", sha256_hex(session_token), record)` and respond **204** with `Set-Cookie: studio_session=<session_token>; HttpOnly; SameSite=Strict; Max-Age=86400; Path=/` (Studio's login attributes; CN-04). Any other input (wrong type, size, extra key, unknown/used/expired token) → 400 `{"code": "DX_SIGN_IN_INVALID"}` and no cookie. The resulting browser session is an ordinary Studio session (not in the issued list; expires like any browser session).
- **Threats:** the token is unguessable, one-use, 120 s, in memory only, never sent in a URL query or `Referer`; a cross-site page cannot read it and cannot send the exact Origin; another local user cannot mint tokens without the 0600 CLI credential. **Cookie scope:** all Studio instances on one host name share the `studio_session` cookie in a browser profile (no `Domain`, ports not separated); signing in replaces another instance's browser session (`design.md` §7.3: one interactive instance per browser profile).

## 7. Tests
File `tests/contract/test_dx_local_client.py` (DX-T004; real `create_app` + DX router; a test fixture `CredentialClient` performs §4 with `http.client`, standing in for the CLI) except: LC-08 and LC-16 also run through the real CLI client in `tests/contract/test_dx_cli.py` (DX-T005); LC-15 lives in `tests/contract/test_dx_junit.py` (DX-T010).
| Case | Stimulus | Expected |
| --- | --- | --- |
| LC-01 | launcher without `--local-client` | no file; issued list untouched |
| LC-02 | `--local-client` start | file 0600 in a 0700 dir outside the data root; schema exact; `GET /api/v1/session` with its cookie 200 |
| LC-03 | mutation with cookie + CSRF + exact Origin | accepted |
| LC-04 | mutation without CSRF | 403 "The CSRF token is invalid." |
| LC-05 | `Origin: http://evil.example` | 403 |
| LC-06 | `Host: 127.0.0.2:8765` | 403 |
| LC-07 | `ROTATION_CHECK_SECONDS` monkeypatched to 0.1 and `time.time` advanced by 12 h + 1 s | new cookie in file; old cookie still valid until its expiry; ≤ 2 live |
| LC-08 | old cookie past expiry (`time.time` advanced), rotation already done | 401; client re-reads file and succeeds (fixture in DX-T004; real CLI in DX-T005) |
| LC-09 | stop | listed records deleted; file removed; a file with replaced bytes kept |
| LC-10 | crash (no stop), restart | previous cookie 401 after restart; issued list contains only the new digest |
| LC-11 | bootstrap login before/after | unchanged one-use behavior |
| LC-12 | start `xverse-studio-dx --local-client`; SIGKILL the launcher (so the issued list is not emptied); run `xverse-studio --data-dir <root> --backup-full <new dir>` (requires the root lock, which the dead launcher no longer holds) | backup contains no `local-client.json`; `dx/local-client-issued.json` in the backup holds digest entries only |
| LC-13 | `--local-client-dir` inside the data root | launcher `parser.error` |
| LC-14 | launcher stdout/stderr/logs | no cookie or CSRF value |
| LC-15 | formal-only launch (formal trio + `--local-client` + `--formal-disposable-root`, no dev options) | credential works; `xverse-dx test` path usable (DX-T010) |
| LC-16 | 600 s poll with `ROTATE_BEFORE_SECONDS` set so rotation happens every ~1 s | no `DX_AUTH_FAILED` (fixture in DX-T004; real CLI in DX-T005) |
| LC-17 | suspend simulation: `time.time` advanced by 25 h while the monotonic clock does not move; one check tick | both previous sessions expired; a new session issued within one tick; client succeeds after one 401 + re-read |
| LC-18 | credential directory deleted while running (logout simulation) | next tick recreates the directory 0700 and the file; client succeeds |
| LC-19 | mint with the CLI credential; `GET /dx/sign-in` and `/dx/sign-in.js`; POST `{"token": …}` as JSON with the exact Origin | page has no inline `<script>` body and references `/dx/sign-in.js`; the script's text equals the contract constant; 204 with the cookie attributes exactly as Studio's login; `GET /api/v1/session` with the new cookie 200 |
| LC-20 | POST the same token twice | second 400 `DX_SIGN_IN_INVALID`, no cookie |
| LC-21 | token after 121 s (`time.time` advanced) | 400 |
| LC-22 | `POST /dx/sign-in` with `Origin: http://evil.example`, with `Origin: null`, or with no Origin | 403 (Studio middleware); token not consumed |
| LC-23 | mint without session / without CSRF | 401 / 403 |
| LC-24 | five mints | the first token is rejected (evicted), the other four work once each |
| LC-25 | bodies: form-encoded `t=…`, JSON with an extra key, JSON with a duplicate `token` key, 1 025-byte body, `token` of 42 characters | each 400 `DX_SIGN_IN_INVALID`; token not consumed |
