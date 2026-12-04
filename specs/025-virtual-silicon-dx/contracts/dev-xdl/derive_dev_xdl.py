"""Derive the five dev XDL templates from the 024 reference templates (dev-xdl.md E1-E8)."""
import json, sys, copy, hashlib
from pathlib import Path
src, out = Path(sys.argv[1]), Path(sys.argv[2])
NS_OLD, NS_NEW = "org.xverse.studio.rtl", "org.xverse.studio.rtl-dev"
LIM = ["Developer session only; exploratory observations, never a verification verdict.",
       "Static compilation is not execution or runtime acceptance."]
def walk(x, f):
    if isinstance(x, dict): return {k: walk(v, f) for k, v in x.items()}
    if isinstance(x, list): return [walk(v, f) for v in x]
    return f(x)
names = ["component", "system", "deployment", "scenario", "experiment-lite-profile"]   # E3: rtl-verification-profile omitted
docs = {n: json.loads((src / f"{n}.xdl.template.json").read_text()) for n in names}
for n, d in docs.items():
    d = walk(d, lambda v: NS_NEW if v == NS_OLD else v)                              # E1
    d["metadata"]["provenance"]["limitations"] = list(LIM)                           # E2
    docs[n] = d
dep = docs["deployment"]["spec"]                                                       # E4/E5
dep["targets"][0]["capabilities"] = ["developer-renode-verilator"]
docs["deployment"] = walk(docs["deployment"], lambda v: v.replace("rtl-reference-", "rtl-developer-") if isinstance(v, str) and v.startswith("rtl-reference-") else v)
dep = docs["deployment"]["spec"]
dep["artifacts"] = [
    {"id": "firmware", "artifactKind": "firmware", "version": "1.0.0", "sourceRef": "{{FIRMWARE_URI}}", "digest": "{{FIRMWARE_DIGEST}}", "maturity": "prototype"},
    {"id": "model", "artifactKind": "model", "version": "1.0.0", "sourceRef": "{{MODEL_URI}}", "digest": "{{MODEL_DIGEST}}", "maturity": "prototype"},
    {"id": "hdk", "artifactKind": "data", "version": "1.0.0", "sourceRef": "{{HDK_URI}}", "digest": "{{HDK_MANIFEST_DIGEST}}", "maturity": "prototype"}]
[b for b in dep["bindings"] if b["id"] == "cpu-binding"][0]["artifactIds"] = ["firmware", "model", "hdk"]
dep["readiness"]["requiredConditions"] = ["developer-hdk-enrolled", "admitted-developer-firmware", "execution-capacity-available"]
sc = docs["scenario"]                                                                   # E6
sc = walk(sc, lambda v: "developer-session" if v == "reference-case" else v)
sc["spec"]["initialConditions"] = {"reset": "reference-contract", "sessionKind": "{{SESSION_KIND}}"}
step = sc["spec"]["steps"][0]
step["id"] = "run-developer-session"; step["action"]["operation"] = "run-developer-session"
step["extensions"]["io.xverse.experiment"]["target"]["element"] = "run-developer-session"
fw_target = sc["spec"]["observers"][0]["targetRef"]                                   # E7
sc["spec"]["observers"] = [{"id": "developer-observation", "targetRef": fw_target, "timeDomainId": "host-observation",
    "samplingIntent": "Read the four RAM mailbox words once when the session ends; no MMIO address is read.",
    "payloadSchema": "urn:xverse:dx-observation:1.0", "unitSemantics": "unsigned-32-bit-words", "evidenceSinkRef": "urn:xverse:dx-argus:1.0"}]
sc["spec"]["metrics"] = [{"id": "developer-observation-record", "observerIds": ["developer-observation"],
    "calculationRef": "urn:xverse:development:no-assessment:v1", "unitSemantics": "observation-only",
    "acceptance": "Exploratory observation only; no firmware verdict or case assessment is computed."}]
sc["spec"]["acceptanceIntent"] = "Exploratory developer session; it never produces a verification verdict."
del sc["extensions"]["io.xverse.verification.rtl"]                                      # E8
sc["extensions"]["io.xverse.experiment"]["parameters"] = "{{SESSION_PARAMETERS}}"
docs["scenario"] = sc
out.mkdir(parents=True, exist_ok=True)
sums = []
for n in names:
    raw = (json.dumps(docs[n], indent=2, ensure_ascii=False) + "\n").encode()
    (out / f"{n}.xdl.template.json").write_bytes(raw)
    sums.append(f"{hashlib.sha256(raw).hexdigest()}  {n}.xdl.template.json")
(out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
print("\n".join(sums))
