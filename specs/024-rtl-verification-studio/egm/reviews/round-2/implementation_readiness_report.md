# Round2 readiness — valid fresh retry

Reviewer `/root/goldfish_r2_readiness_retry`, fork_turns=none. COMPLETE / NOT CLEAN:0Blocker,2Major,0Nit. This is author-normalized retention of every finding and completion attestation, not verbatim. It supersedes only the invalid isolation status of the retained first attempt; it does not erase that attempt.

## G2-IR-001 — Major — accepted-command boundary is not connected

Runtime61,63,81 and canonical222 require immediate owner cancellation at authenticated acceptance, original acceptance-time5second deadline and priority over completion. Studio api/app.py668 only delegates; Runs.command1220 creates an accepted operation without timestamp,1241 creates stop/cancel command and1269 publishes signed command.json; BackendTask13 supplies identity/launch/poll/wait but no control callback. Existing Autoverse supervisor polls. A provider cannot reconstruct acceptance time or order accepted-but-undelivered commands against localcompletion. runs/service.py is outsideallowlist.

Choose exact delivery boundary/time/ownership synchronization, handling pre-registration commands, idempotency and publication failure; amend exactpaths if addingbridge. Test deliberate notificationdelay and command-beforecompletion. This is architectural gap, not a demand for prematurely executing M0.

## G2-IR-002 — Major — durable/public comparison representation unspecified

Runtime164 defines request and166 defines algorithm;168 leaves exact source/report/capture pins, row results, qualification/reason codes and original-versus-current projection unnamed. Canonical demands strict generated API/TS models and persistent1.0schema. Existing generic comparison/runs.py147 is nonpersistent different semantics, so it cannot supply the shape. The implementer would choose externally visible fields/rows/sourcepins/currentIntegrity/currentStatus independently.

Define a normative closed persisted record and POST/GET envelope: exact digest meanings, mapping/phase/selected pair values/firmware verdict rows/status/reasons; qualification; immutable original versus current source integrity; timestamps/nulls/bounds/unknown rejection. Include schema-valid examples for equal expected-negative, differing field, initiallyindeterminate and latercorruptedsource preservingoriginal result.

## Read/completion/identity attestation

Persona and implementation standard readfully; targetmanifest and17requiredFullReads readfully (274302bytes); all22hashes/sizes checked twice with0mismatch. TargetSHA59faabe871aab6cba9cb748582ea3e4558c19ec2ef2a28d6fbb87b850a7a7580. SDK7e6f91e385f836f0f0e944b8c830aee930f5c771 andStudio00569aaef5bf5a52de5199cd6ffa947656af7989 verified; inspectedproductionpaths unchanged. Referencefirmware/adapter/platform read from70ca421.84allowlistpaths audited (31platform/53Studio), modify/create actions allmatchedbaselinepresence. No writes/builds/tests/browser/collaboration-agent-list calls; no history/personalcontext/otherreviews/latercanonicalfiles. M0nativequalification and M3gates correctlyseparated. Full nativefinal received before successorrepair.
