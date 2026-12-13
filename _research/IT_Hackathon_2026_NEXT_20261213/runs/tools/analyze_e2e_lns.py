"""Family-level paired bootstrap; component evidence cannot promote the solver."""
import json
import numpy as np
from pathlib import Path
P=Path(__file__).resolve().parent;R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
plan=json.loads((P/'benchpub/e2e26/PLAN_LNS.json').read_text())
tag='STEP5_COMPONENT'+(str(plan['attempt']) if plan['attempt']>1 else '')
candidate=plan['methods'][-1]
rows=[json.loads(s) for s in (R/(tag+'_ROWS.jsonl')).read_text().splitlines()]
index={(r['case_id'],r['method']):r for r in rows}
assert len(index)==len(rows)==len(plan['cases'])*2
valid=all(r['accepted'] and r['margin']['margin_ok'] and r['n']==r['target_kits'] and r['mm_per_second'] is not None for r in rows)
result=dict(cases=len(plan['cases']),all_valid=valid,methods={m:dict(
    cases=sum(r['method']==m for r in rows),mm_removed=sum(r['width_before']-r['width_after'] for r in rows if r['method']==m),
    max_wall=max(r['execution']['wall_seconds'] for r in rows if r['method']==m)) for m in plan['methods']},comparisons={})
for source in ['ALL','BTC','Vinh']:
    cases=[c for c in plan['cases'] if source=='ALL' or c['source']==source]
    if not valid:continue
    delta=np.array([index[c['id'],candidate]['mm_per_second']-index[c['id'],'global']['mm_per_second'] for c in cases])
    rng=np.random.default_rng(20261213);ci=np.quantile(rng.choice(delta,(10000,len(delta))).mean(axis=1),[.025,.975])
    result['comparisons'][source]=dict(cases=len(cases),mean_mm_per_second_delta=float(delta.mean()),ci95=ci.tolist(),
        WTL=[int(sum(delta>1e-6)),int(sum(abs(delta)<=1e-6)),int(sum(delta< -1e-6))])
result['component_pass']=valid and all(result['comparisons'][s]['ci95'][0]>0 for s in ['ALL','BTC'])
result['full_pipeline_not_yet_validated']=True
def has_window(row):
    native=(row['metric'] or {}).get('native',{})
    return bool(native.get('selected_windows') or any(e.get('info',{}).get('selected_windows') for e in native.get('events',[])))
result['selected_window_cases']=sum(has_window(r) for r in rows if r['method']==candidate)
(R/(tag+'_SUMMARY.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result,indent=2))
