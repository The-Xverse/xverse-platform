"""Design-only static compatibility probe; synthetic identities, no runtime permit."""
from pathlib import Path
import json,hashlib,sys,argparse
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--sdk-root',type=Path,required=True)
args=parser.parse_args()
sdk=args.sdk_root.resolve()
sys.path.insert(0,str(sdk/'src'))
from xverse_xdl import SourceInput,compile_experiment_sources
from xverse.maestro.execution import CanonicalSubmission, ExperimentSelection, InspectionHost,SchemaPin,TargetBinding,EffectiveConfiguration,prepare_execution,LifecyclePhase,plan_lifecycle
root=Path(__file__).resolve().parent.parent
sha=lambda b:'sha256:'+hashlib.sha256(b).hexdigest()
templates={p.name.replace('.template',''):json.loads(p.read_text()) for p in sorted((root/'reference-xdl').glob('*.template.json'))}
schemas=[sdk/'xdl/profiles/experiment-lite-v0.1.schema.json',root/'rtl-profile.schema.json']
fixture={x+'_DIGEST':sha(('STATIC-NONEXECUTABLE-GRAPH-FIXTURE:'+x).encode()) for x in ['FIRMWARE','MODEL','BUILD_RECEIPT']}
fixture.update({x+'_URI':'urn:xverse:artifact:sha256:'+fixture[x+'_DIGEST'].split(':')[1] for x in ['FIRMWARE','MODEL','BUILD_RECEIPT']})
def subst(x,d):
 if isinstance(x,str) and x.startswith('{{') and x.endswith('}}'):return d[x[2:-2]]
 if isinstance(x,list):return [subst(v,d) for v in x]
 if isinstance(x,dict):return {k:subst(v,d) for k,v in x.items()}
 return x
records=[]
for case,trace in [('poll-and-irq',{'format':'none'}),('irq-disconnected',{'format':'none'}),('poll-and-irq',{'format':'vcd','maxBytes':8388608,'maxCycles':110000,'signalSet':'reference-public-v1'}),('irq-disconnected',{'format':'vcd','maxBytes':8388608,'maxCycles':110000,'signalSet':'reference-public-v1'})]:
 docs=tuple((n,(json.dumps(subst(v,fixture|{'CASE_ID':case,'IRQ_CONNECTED':case=='poll-and-irq','TRACE':trace}),sort_keys=True,separators=(',',':'))+'\n').encode()) for n,v in templates.items())
 result=compile_experiment_sources([SourceInput(n,b) for n,b in docs],profile_schema_paths=schemas,run_id='static-graph-check')
 if not result.is_valid:
  print(json.dumps([{'code':d.code,'message':d.message,'pointer':d.pointer} for d in result.diagnostics],indent=2));sys.exit(1)
 p=result.plan
 req=CanonicalSubmission('static-graph-check',docs,'sha256:'+p['digest']['value'],'sha256:'+p['provenance']['inputSemanticDigest']['value'],ExperimentSelection(*(p['selection'][k]['uri'] for k in ['system','deployment','scenario'])))
 impl=sha(b'STATIC-GRAPH-ONLY-NO-RUNTIME-PROVIDER')
 host=InspectionHost('static-graph-host',(TargetBinding('rtl-process-target','renode.verilator',impl,('simulated',),('process',)),),tuple(SchemaPin(s,sha(s.read_bytes())) for s in schemas))
 class StaticProvider:
  provider_id='renode.verilator';implementation_digest=impl
  def prepare_effective_configuration(self,submission,inspection):return EffectiveConfiguration(submission.documents,b'{}')
 prep=prepare_execution(req,host,(StaticProvider(),))
 units=prep.inspection.to_data()['units']
 by={u['logicalRef']['element']:u['logicalId'] for u in units}
 phase_input=[('fw-prepare','firmware','prepare',()),('fw-start','firmware','start',('fw-prepare',)),('ip-prepare','ip','prepare',()),('ip-start','ip','start',('ip-prepare',)),('cpu-prepare','cpu','prepare',('fw-start','ip-start')),('cpu-start','cpu','start',('cpu-prepare',)),('cpu-ready','cpu','ready',('cpu-start',)),('fw-ready','firmware','ready',('fw-start','cpu-ready')),('ip-ready','ip','ready',('ip-start','cpu-ready'))]
 graph=plan_lifecycle(prep,tuple(LifecyclePhase(i,by[u],'renode.verilator',op,needs,10) for i,u,op,needs in phase_input))
 assert set(by)=={'cpu','firmware','ip'} and len(units)==3 and len(graph.phases)==9
 records.append({'caseId':case,'trace':trace['format'],'compile':'PASS','publicInspection':'PASS','lifecycleCoverage':'PASS','planDigest':req.expected_plan_digest,'inputSemanticDigest':req.expected_input_semantic_digest,'units':units,'phaseOrder':[p.phase_id for p in graph.phases],'sourceDigests':{n:sha(b) for n,b in docs}})
print(json.dumps({'scope':'STATIC_GRAPH_ONLY','runtime':'NOT_RUN','providerAdmission':'NOT_IMPLEMENTED','fixtureDigests':'synthetic; not enrolled or executable authority','sdkRevision':'7e6f91e385f836f0f0e944b8c830aee930f5c771','records':records},indent=2))
