import json,re
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P/'benchpub';R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
state=json.loads((R/'E2E_STATE.json').read_text());assert state['current_step']==4
baseline=state.get('retained_engine','control90')
dev=json.loads((ROOT/'e2e26/DEV40.json').read_text())
plan=json.loads((ROOT/'e2e26/PLAN.json').read_text());plan.pop('infrastructure_revision',None)
plan.update(step=4,attempt=1,cases=dev['cases'],methods=[baseline,'mrr_only','paired'],cohort='dev',
    data_dir='e2e26_data',data_archive='e2e26/dev40.tar.enc',
    method_notes={'mrr_only':'MRR rigid normalization, same original quantities, full cold block slices',
        'paired':'MRR+grid/refine convex-hull proxies;gap1.025,density>=.85,bbox gain>=.02;equal-budget MRR alternative per block;short raw refinement'})
(ROOT/'e2e26/PLAN.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
config=dict(use_tuned=bool(state.get('step3_accepted',False)),baseline=baseline,pair_seconds=8,
    density_min=.85,gain_min=.02,internal_gap=1.025,paired_choice='lower certified mm/kit per block',proxy='conservative convex hull')
(ROOT/'e2e26/GEOM_CONFIG.json').write_text(json.dumps(config,indent=2),encoding='utf8')
(R/'STEP4_DEV1_PLAN.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
p=ROOT/'e2e26/worker.py';s=p.read_text(encoding='utf8')
s=s.replace("'tuned_serial':'e2e_tuned_pipeline.py'", "'tuned_serial':'e2e_tuned_pipeline.py','mrr_only':'e2e_geometry_pipeline.py','paired':'e2e_geometry_pipeline.py'")
s=s.replace("cmd=[sys.executable,str(ROOT/'lib/m_arch'/script)]", "cmd=[sys.executable,str(ROOT/'lib/m_arch'/script)]\n            if method in ['mrr_only','paired']:cmd+=['--mode','mrr' if method=='mrr_only' else 'pairs']")
p.write_text(s,encoding='utf8')
wf=ROOT/'.github/workflows/e2e26.yml';s=wf.read_text(encoding='utf8')
s=s.replace('E2E step3 confirmed parameter pipeline','E2E step4 MRR and paired geometry')
prefix,rest=s.split('  paired:',1)
coverage="--include='*/e2e_geometry_pipeline.py,*/e2e_proxy_block.py,*/e2e_pairs.py,*/e2e_tuned_pipeline.py'"
tests='lib/m_arch/test_e2e_geometry_pipeline.py lib/m_arch/test_e2e_proxy_block.py lib/m_arch/test_e2e_pairs.py lib/m_arch/test_e2e_tuned_pipeline.py e2e26/test_block_metrics.py e2e26/test_partition_analysis.py'
prefix=re.sub(r'python -m coverage run[^\n]*',f'python -m coverage run {coverage} -m pytest {tests} -q',prefix)
wf.write_text(prefix+'  paired:'+rest,encoding='utf8')
print(json.dumps(dict(step=4,baseline=baseline,use_tuned=config['use_tuned'],methods=plan['methods'])))
