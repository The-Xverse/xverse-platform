# Round2 author repairs — successor candidate3

Completed independent reports were retained before repair. The invalid readiness attempt remains recorded and does not count; a genuinely fresh valid retry completed. These are proposed author resolutions, subject to subsequent review.

| Finding | Explicit successor decision |
| --- | --- |
| G2-C-001 Nit | Define Autoverse at first use as existing automotive demonstration/provider and point to actual Studio001 specification. |
| G2-D-001 Major; G2-I-001 informative invalid attempt; G2-IR-001 Major | Deliberately narrow v1 to the existing asynchronous signed command channel. The owner supervisor validates receipt, selects intent under shortlock and starts5second budget there. HTTP acceptance has no atomic priority or timestamp guarantee. Late commands settle RUN_TERMINAL_BEFORE_COMMAND through current reconciliation. Fixed signature/parser/idempotency/state-report and race rules are documented; no generic source/SDK change. |
| G2-D-002 Major | Mapping IDs name their respective original canonical cases. Different valid cases reach compatibility and retain incompatible; unknown aliases remain request rejection. |
| G2-D-003 Nit | VCD commits one sample per clock transition. Repeated no-transition evaluation has no extra dump; intermediate combinational changes are not separately represented. No fabricated timestamp. |
| G2-IR-002 Major | Add closed comparison-result.schema.json, precise record/current envelope contract and concrete synthetic examples; immutable original results remain separate from current source integrity. |

The control guarantee change is intentional, not an assertion that a missing hook exists. A future requirement for an HTTP-acceptance-time deadline would need a separately reviewed generic contract and exact write allocation. New integration/runtime tests remain NOT_RUN.
