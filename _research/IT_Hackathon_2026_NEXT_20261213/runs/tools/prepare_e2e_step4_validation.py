"""Select the frozen DEV winner; reuse byte-identical VAL49 roster/archive."""
import json
from pathlib import Path
P=Path(__file__).resolve().parent; B=P/'benchpub'
R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
winner=json.loads((R/'STEP4_DEV1_SUMMARY.json').read_text())['selected_for_one_time_validation']
assert winner=='paired'
state=json.loads((R/'E2E_STATE.json').read_text())
assert state['current_step']==4 and not state['validation_used']['4']
previous=json.loads((B/'e2e26/PLAN_VAL.json').read_text())
plan=json.loads((B/'e2e26/PLAN.json').read_text())
plan.update(version='E2E_STEP4_VAL49',cases=previous['cases'],methods=[state['retained_engine'],winner],
    data_dir=previous['data_dir'],data_archive=previous['data_archive'],source_counts=previous['source_counts'],
    cohort='val',reference40_excluded=True,one_use=True)
for path in [B/'e2e26/PLAN_VAL.json',R/'STEP4_VAL_PLAN.json']:
    path.write_text(json.dumps(plan,indent=2),encoding='utf8')
wf=B/'.github/workflows/e2e26-val.yml'
text=wf.read_text().replace('E2E step3','E2E step4')
text=text.replace("*/e2e_pairs.py'", "*/e2e_pairs.py,*/e2e_proxy_block.py,*/e2e_geometry_pipeline.py'")
text=text.replace('lib/m_arch/test_e2e_pairs.py e2e26/',
    'lib/m_arch/test_e2e_pairs.py lib/m_arch/test_e2e_proxy_block.py lib/m_arch/test_e2e_geometry_pipeline.py e2e26/')
wf.write_text(text,encoding='utf8')
print('Frozen paired winner selected; same VAL49 inputs/seed, no locked data')
