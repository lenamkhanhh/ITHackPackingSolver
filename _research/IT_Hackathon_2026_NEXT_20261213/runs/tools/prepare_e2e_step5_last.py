"""Freeze the last DEV design and both endpoints before either result is seen."""
import json
from pathlib import Path
P=Path(__file__).resolve().parent;B=P/'benchpub';R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
state=json.loads((R/'E2E_STATE.json').read_text());assert state['current_step']==5 and state['dev_attempts']['5']==1
assert not state['validation_used']['5'] and not state['step4_accepted']
plan=json.loads((B/'e2e26/PLAN_LNS.json').read_text());assert plan['attempt']==1
plan.update(attempt=2,version='E2E_STEP5_COMPONENT_DEV2',methods=['global','hybrid'])
for path in [B/'e2e26/PLAN_LNS.json',R/'STEP5_COMPONENT2_PLAN.json']:
    path.write_text(json.dumps(plan,indent=2),encoding='utf8')
pipeline=json.loads((B/'e2e26/PLAN.json').read_text())
pipeline.update(step=5,attempt=2,version='E2E_STEP5_DEV2',methods=['control90','windows'],
    method_notes=dict(windows='Cold50percent serial,plain default parameters,max96,slide<=2s;4s target screen then guillotine windows;global when no window'))
for path in [B/'e2e26/PLAN.json',R/'STEP5_DEV2_PLAN.json']:
    path.write_text(json.dumps(pipeline,indent=2),encoding='utf8')
rule=dict(design_revision=2,no_further_dev_revisions=True,shared_epoch_component_and_pipeline=True,
    component=dict(cases=37,BTC=28,seed=42,seconds=35,primary='Actual-process-wall mm/sec difference',
        gates='100% valid+margin;family-bootstrap lower95>0 on ALL and BTC'),
    pipeline=dict(cases=40,BTC=28,seed=42,outer=120,inner=105,
        gates='kits>=control90;BTC kits>control90;meanWA<=0;all valid+margin;maxwall<=110'),
    validation='Only if both frozen endpoints pass;VAL49 once;CI WA upper<0;worst kit loss>=-1',
    source='Own code on upstream Sparrow; no tuned/SIMD/geometry-pair flags reactivated')
(R/'STEP5_DEV2_RULE.json').write_text(json.dumps(rule,indent=2),encoding='utf8')
state['step5_dev2_component_and_pipeline_shared_epoch']=True
(R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
for name in ['e2e26.yml','e2e26-lns.yml']:
    path=B/'.github/workflows'/name;text=path.read_text()
    text=text.replace('E2E step4','E2E step5').replace('Frozen DEV n+1 global versus windows','Last DEV n+1 global versus hybrid')
    text=text.replace("*/e2e_window_lns.py'","*/e2e_window_lns.py,*/e2e_lns_hybrid.py,*/e2e_lns_pipeline.py'")
    if name=='e2e26.yml':
        text=text.replace("*/e2e_geometry_pipeline.py'","*/e2e_geometry_pipeline.py,*/e2e_lns_hybrid.py,*/e2e_lns_pipeline.py'")
        text=text.replace('lib/m_arch/test_e2e_geometry_pipeline.py e2e26/',
            'lib/m_arch/test_e2e_geometry_pipeline.py lib/m_arch/test_e2e_lns_hybrid.py lib/m_arch/test_e2e_lns_pipeline.py e2e26/')
    else:
        text=text.replace('lib/m_arch/test_e2e_window_lns.py -q',
            'lib/m_arch/test_e2e_window_lns.py lib/m_arch/test_e2e_lns_hybrid.py lib/m_arch/test_e2e_lns_pipeline.py -q')
    path.write_text(text,encoding='utf8')
print('Final DEV design frozen; component2 and full pipeline predeclared together, VAL untouched')
