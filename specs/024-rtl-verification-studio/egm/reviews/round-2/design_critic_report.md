# Round2 Design Critic — retained complete findings

Reviewer `/root/goldfish_r2_critic`, fresh native fork_turns=none. COMPLETE / NOT CLEAN:0Blocker,2Major,1Nit. This is an author-normalized retention of every finding and the completion attestation, not a verbatim transcript.

## G2-D-001 — Major — cancellation acceptance lacks a delivery seam

The frozen runtime contract61–63 starts a5second deadline at authenticated acceptance and says the handler sets the owner Event; line81 gives already accepted cancellation priority. Studio api/app.py668–675 delegates to Runs.command. runs/service.py1220–1237 persists accepted operation;1238–1271 later signs/publishes command.json containing only operationId,kind,signature for stop/cancel. storage/core.py130–137 adds no timestamp. Existing maestro_worker.py217–229 polls later. The owner cannot recover acceptedControlMonotonic or serialize its terminal-intent lock with earlier DB acceptance; reading a file immediately before completion does not close the acceptance-to-publication gap. runs/service.py is outside the84-file allowlist.

Remedy: either specify/allowlist a generic acceptance hook carrying operation/kind/time and atomically arbitrating with owner completion, or explicitly narrow the guarantee to verified provider receipt, changing timing/priority language. Test paused delivery after acceptance racing complete capture, terminal reason and deadline origin. No private Maestro amendment is needed.

## G2-D-002 — Major — different canonical cases are both rejected and incompatible

Canonical§10 line299 and AC21 assign verified case mismatch to a retained incompatible result. Runtime contract164 requires both mapping IDs to equal the same case and declares mapping different cases unsupported;166 again says differing case/config is incompatible. A valid native poll-and-irq and external irq-disconnected mapping therefore has two conflicting outcomes.

Remedy: validate each mapping ID against its own actual source, disallow arbitrary aliases, then classify different canonical cases as incompatible. Alternatively explicitly choose rejection and repair canonical table/case. This is semantic disagreement, not shorthand.

## G2-D-003 — Nit — repeated same-timestamp dumps are ignored

Runtime144 promises a repeated evaluation without clock transition can update VCD at the same timestamp. Verilator5.032 verilated_trace_imp.h530–539 ignores dump when timeui<=m_timeLastDump; verilated_vcd_c.h292–295 forwards to that API. Current IntegrationLibrary APB callback alternates transitions, so no active reference failure was demonstrated. Specify one committed sample per clock transition or coalescing before commit; do not invent later timestamps.

## Read/integrity/completion attestation

Persona and feature standard fully read, all17 requiredFullReads completed including truncated rereads. All22 manifest file hashes/sizes verified twice, zero mismatches. Target SHA59faabe871aab6cba9cb748582ea3e4558c19ec2ef2a28d6fbb87b850a7a7580; manifest SHA144417b638d4c52056de74d3429bcbea79e3064410a7ecf5410d822e4d313839. SDK/Studio HEADs match selected7e6f91e/00569aa; ten directly checked source files match selected Git blobs. Relevant SDK/runtime/process, Studio command/provider, Argus, reference firmware/RTL/adapter and installed native interfaces inspected. No writes/builds/tests/native launches/static probe reruns/history/memory/other review reports/latercanonical edits. M0 futurequalification and gatedM3 are not findings. Full native final was received before author repair.
