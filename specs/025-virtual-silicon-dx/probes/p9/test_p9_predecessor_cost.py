"""P9 (exploratory): cost of SDK predecessor verification vs number of retired predecessors."""
import json, os, sys, time
from dataclasses import replace
sys.path.insert(0, os.environ["SDK_TESTS"])
from test_inspection import inputs  # noqa: F401
from test_runtime import runtime  # noqa: F401
from test_planning import permit_for
from test_recovery import successor, grant
from xverse.maestro.execution import plan_lifecycle, prepare_execution
from xverse.maestro.execution.recovery import root_claims, verified

N = int(os.environ.get("P9_N", "128"))

def run_once(service, prepared, provider, rid):
    new = prepare_execution(replace(prepared.submission, run_id=rid), service.host, (provider,))
    graph = plan_lifecycle(new, provider.lifecycle_phases(new.providers[0].configuration, new))
    running = service.start(new, graph, permit_for(new, service.host, graph, service), idempotency_key="k-" + rid)
    stopped = service.stop(rid, expected_version=running["stateVersion"])
    assert stopped["cleanup"] == "released", stopped

def test_p9(runtime):
    service, prepared, graph, permit, provider = runtime
    t0 = time.perf_counter()
    for i in range(N):
        run_once(service, prepared, provider, "p9-run-%03d" % i)
    t_runs = time.perf_counter() - t0
    service.close()
    s = successor(service, provider)
    keys = sorted(root_claims(s))
    t0 = time.perf_counter(); insp_t = []; ret_t = []
    for k in keys:
        a = time.perf_counter(); ins = s.inspect_recovery(k); insp_t.append(time.perf_counter() - a)
        assert ins.to_data()["eligible"], ins.to_data()
        a = time.perf_counter(); s.retire_released(ins, grant(s, ins)); ret_t.append(time.perf_counter() - a)
    t_retire = time.perf_counter() - t0
    samples = {}
    for n in sorted({1, 16, 32, 64, N}):
        a = time.perf_counter()
        assert all(verified(s, k) for k in keys[:n])
        samples[n] = time.perf_counter() - a
    # one real start with N foreign verified predecessors
    a = time.perf_counter()
    run_once(s, prepared, provider, "p9-after")
    t_start = time.perf_counter() - a
    out = {"N": N, "createRunsSeconds": round(t_runs, 3), "retireAllSeconds": round(t_retire, 3),
           "inspectMaxSeconds": round(max(insp_t), 4), "retireMaxSeconds": round(max(ret_t), 4),
           "verifiedLoopSeconds": {str(k): round(v, 4) for k, v in samples.items()},
           "startWithAllPredecessorsSeconds": round(t_start, 3)}
    print("P9RESULT " + json.dumps(out))
    s.close()
