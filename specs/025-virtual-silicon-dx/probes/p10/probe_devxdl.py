"""P10 (static only): the dev templates compile under the registered experiment-lite profile alone."""
import json, sys, hashlib
from pathlib import Path
tdir, schema = Path(sys.argv[1]), Path(sys.argv[2])
from xverse_xdl import SourceInput, compile_experiment_sources
sha = lambda b: "sha256:" + hashlib.sha256(b).hexdigest()
P = lambda i, t, v, u: {"id": i, "valueType": t, "value": v, "unitSemantics": u, "mutability": "configuration"}
RUN = [P("dx-contract-ref", "string", "urn:xverse:verification:m55-apb3-reference:v1", "none"), P("dx-irq-connected", "boolean", True, "boolean"),
       P("dx-lane", "string", "developer", "none"), P("dx-session-kind", "string", "run", "none"),
       P("dx-virtual-duration-ns", "integer", 110000000, "ns"), P("dx-wall-timeout-seconds", "integer", 30, "s")]
names = [p.name for p in sorted(tdir.glob("*.xdl.template.json"))]
fw, model, hdk = sha(b"SYNTHETIC-FW"), sha(b"SYNTHETIC-MODEL"), sha(b"SYNTHETIC-HDK")
vals = {"FIRMWARE_URI": "urn:xverse:dev-firmware:" + fw, "FIRMWARE_DIGEST": fw, "MODEL_URI": "urn:xverse:artifact:" + model,
        "MODEL_DIGEST": model, "HDK_URI": "urn:xverse:virtual-hdk:m55-apb3-reference-hdk:1.0.0", "HDK_MANIFEST_DIGEST": hdk,
        "SESSION_KIND": "run", "SESSION_PARAMETERS": RUN}
def subst(x):
    if isinstance(x, str) and x.startswith("{{") and x.endswith("}}"): return vals[x[2:-2]]
    if isinstance(x, list): return [subst(v) for v in x]
    if isinstance(x, dict): return {k: subst(v) for k, v in x.items()}
    return x
docs = [SourceInput(n.replace(".template", ""), (json.dumps(subst(json.loads((tdir / n).read_text())), indent=2) + "\n").encode()) for n in names]
r = compile_experiment_sources(docs, profile_schema_paths=[schema], run_id="p10-static")
DEBUG = [P("dx-attach-timeout-seconds","integer",120,"s"), RUN[0], RUN[1], RUN[2], P("dx-lease-seconds","integer",1800,"s"),
         P("dx-mmio-debugger-reads","string","refuse","none"), P("dx-session-kind","string","debug","none"), P("dx-workspace-key","string","w-0123456789abcdef","none")]
vals["SESSION_KIND"]="debug"; vals["SESSION_PARAMETERS"]=DEBUG
docs2 = [SourceInput(n.replace(".template", ""), (json.dumps(subst(json.loads((tdir / n).read_text())), indent=2) + "\n").encode()) for n in names]
r2 = compile_experiment_sources(docs2, profile_schema_paths=[schema], run_id="p10-static-debug")
print("debug valid", r2.is_valid, [d.code for d in r2.diagnostics][:5])
print(json.dumps({"valid": r.is_valid, "diagnostics": [{"code": d.code, "pointer": d.pointer, "message": d.message} for d in r.diagnostics][:20],
                  "selection": r.plan["selection"] if r.is_valid else None}, indent=1))
