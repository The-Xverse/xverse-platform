# Author findings before revision2

These are source-reconciliation notes by authors, not independent Goldfish results.

- A-001: Studio's actual preflight route is /api/v1/projects/{projectId}/preflights; the initial canonical text omitted the project scope. Witness: Studio00569 api/app.py. Repair canonical route only, preserve transport.
- A-002: The public plan_lifecycle validator requires prepare/start/ready for every compiled logical unit, and validates dependency coverage. A CPU-only three-phase graph cannot cover the specified firmware/cpu/ip units. Witness: SDK7e6 src/xverse/maestro/execution/planning.py. Revision2 must specify all nine phases and distinguish file-binding lifecycle from the sole acquired process.
- A-003: Raw result means mailboxResult or ipResult, which differ in the negative case. Closed contract must compare named fields and explicit snapshot phases, never alias result. Matches independent G1-C-002.
- A-004: Requested RunFor duration is not an observed source-clock reading. Keep requestedVirtualTimeNs as payload only; actual host/trace clocks require their own declarations.
- A-005: The helper is antmicro/renode-verilator-integration at c9692ca; IntegrationLibrary ships with Renode1.17. APB3::reset asserts one tick and releases one tick, not an unspecified two-cycle hold.
- A-006: Studio models/reader/API/results paths are shared by STV-T006,007,008; allowlist and inverse maps must include those task ownership edges.
- A-007: User asks for public RTL IP projects. Add a source-inspected GPIO/UART admission roadmap before private target integration; this does not silently unlock arbitrary DUTs in the reference-only M0–M2 provider.
