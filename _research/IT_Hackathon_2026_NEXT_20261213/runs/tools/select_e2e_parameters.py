"""Apply the frozen selection rule to independently rejudged native probes."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import hashlib,json,math,sys
from pathlib import Path
from collections import defaultdict
import numpy as np
from e2e_parameter_model import fit_effects
ROOT=Path(__file__).resolve().parent/'benchpub'
R=ROOT.parent/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
sys.path.insert(0,str(ROOT/'e2e26'))
from tune_rejudge import validate_partition
plan=json.loads((ROOT/'e2e26/TUNE_SEARCH.json').read_text(encoding='utf8'))
rows=[json.loads(s) for s in (R/'STEP3_SEARCH1_ROWS.jsonl').read_text(encoding='utf8').splitlines()]
receipts=json.loads((R/'STEP3_SEARCH1_RECEIPTS.json').read_text())
for receipt in receipts:
    subset=[r for r in rows if r['repository']==receipt['repository']]
    validate_partition(plan,subset,receipt['repository'],receipt['run_id'],receipt['plan_sha256'],receipt['source_manifest_sha256'])
schema=plan['parameters'];parameters=[p['name'] for p in schema]
index={(r['case_id'],r['variant'],r['method']):r for r in rows}
groups=[];counts=defaultdict(int);descriptions=[]
for case,block in zip(plan['cases'],plan['blocks']):
    x=[[0.]*len(parameters)];y=[0.];measured=0
    for variant in plan['variants']:
        old=index[case['id'],variant,'baseline'];new=index[case['id'],variant,'trial']
        counts['planned_pairs']+=1
        if not old['accepted'] or not new['accepted']:
            counts['baseline_failed']+=not old['accepted'];counts['trial_failed']+=not new['accepted']
            counts['trial_failed_when_baseline_succeeded']+=old['accepted'] and not new['accepted'];continue
        settings=json.loads((ROOT/block['configs'][variant]).read_text())
        x.append([math.log(settings[p['name']]/p['upstream_default'])/math.log(p['high']/p['low']) for p in schema])
        y.append(math.log(new['mm_per_kit']/old['mm_per_kit']));measured+=1;counts['finite_pairs']+=1
    if measured:
        groups.append((x,y));descriptions.append(dict(case_id=case['id'],source=case['source'],pairs=measured))
assert len(groups)>=25,'Too few informative independent cases for23parameter model'
fit=fit_effects(groups,len(parameters));assert fit['rank']==len(parameters),'Insufficient parameter rank'
ranking=sorted(range(len(parameters)),key=lambda i:(-abs(fit['t_values'][i]),parameters[i]))[:6]
selected={p['name']:p['upstream_default'] for p in schema};effects=[]
for i,p in enumerate(schema):
    if i in ranking:
        quantile=.75 if fit['coefficients'][i]<0 else .25
        value=math.exp(math.log(p['low'])+quantile*math.log(p['high']/p['low']))
        selected[p['name']]=max(p['low'],min(p['high'],round(value))) if p['integer'] else float(f'{value:.9g}')
    effects.append(dict(parameter=p['name'],coefficient=float(fit['coefficients'][i]),cluster_se=float(fit['standard_errors'][i]),
        t_value=float(fit['t_values'][i]),selected_for_change=i in ranking,unconstrained_value=selected[p['name']]))
selected['poles1']=min(selected['poles1'],selected['poles0']);selected['poles2']=min(selected['poles2'],selected['poles1'])
selected['gls_max_inc']=max(selected['gls_max_inc'],selected['gls_min_inc'])
selected['cmpr_shrink_min']=min(selected['cmpr_shrink_min'],selected['cmpr_shrink_max'])
for p in schema:assert p['low']<=selected[p['name']]<=p['high']
target=ROOT/'e2e26/tune_configs/selected.json'
if target.exists():assert json.loads(target.read_text())==selected,'A setting is already frozen; no retrospective change'
else:target.write_bytes(json.dumps(selected,indent=2).encode('utf8'))
confirmation=dict(version='E2E_STEP3_CONFIRM',mode='confirmation',step=3,cases=plan['cases'],blocks=plan['blocks'],
    repositories=plan['repositories'],variants=list(range(10)),confirmation_seeds=list(range(20261213,20261223)),
    selected_settings='e2e26/tune_configs/selected.json',selected_settings_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
    native_seconds=40,method_hard_seconds=50,pair_hard_seconds=120,case_bootstrap=10000,
    independent_case_count=40,planned_block_seed_pairs=400,
    primary_gate='At least300finitepairs; overall case-mean mm/kit CI95<0; BTCmean<0; no trial failure wherecontrol succeeded',
    not_final_solver_benchmark=True,no_validation_used=True)
out=ROOT/'e2e26/TUNE_CONFIRM.json'
if out.exists():assert json.loads(out.read_text())==confirmation,'Confirmation already frozen'
else:out.write_text(json.dumps(confirmation,indent=2),encoding='utf8')
model=dict(counts=dict(counts),informative_cases=descriptions,rows=fit['rows'],clusters=fit['clusters'],rank=fit['rank'],
    ridge=fit['ridge'],effects=effects,selected_settings=selected,selection_rule='STEP3_SELECTION_RULE.json',
    inference='Exploratory regression; no performance conclusion before fresh-seed confirmation')
(R/'STEP3_SEARCH1_MODEL.json').write_text(json.dumps(model,indent=2),encoding='utf8')
(R/'STEP3_CONFIRM_PLAN.json').write_text(json.dumps(confirmation,indent=2),encoding='utf8')
print(json.dumps(dict(counts=dict(counts),clusters=fit['clusters'],rank=fit['rank'],selected_changes=[parameters[i] for i in ranking],
    planned_new_pairs=400,validation_used=False),indent=2))
