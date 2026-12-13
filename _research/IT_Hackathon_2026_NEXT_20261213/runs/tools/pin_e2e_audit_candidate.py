"""Separate fixed solver identity from later allowed-cohort data packaging."""
import hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent;R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
manifest=json.loads((P/'benchpub/e2e26/SOURCES.json').read_text())
selected={k:v for k,v in manifest.items() if not k.startswith('e2e26/') or k in ['e2e26/RETAINED.json','e2e26/solve_next.py']}
result=dict(files=selected,sha256=hashlib.sha256(json.dumps(selected,sort_keys=True).encode()).hexdigest(),
    no_algorithm_edits_during_step7=True)
target=R/'STEP7_FIXED_SOLVER.json'
if target.exists():assert json.loads(target.read_text())==result
else:target.write_text(json.dumps(result,indent=2),encoding='utf8')
hold={c['id'] for c in json.loads((R/'STEP7_HOLDOUT_PLAN.json').read_text())['cases']}
dev={c['id'] for c in json.loads((R/'DEV40.json').read_text())['cases']}
val={c['id'] for c in json.loads((R/'VAL49.json').read_text())['cases']}
(R/'STEP7_HOLDOUT_OVERLAP.json').write_text(json.dumps(dict(dev_overlap=sorted(hold&dev),val_overlap=sorted(hold&val),
    report_counts=[100,len(hold-dev),len(hold-dev-val)],not_claimed_wholly_unseen=True),indent=2))
print(json.dumps(dict(solver_sha256=result['sha256'],files=len(selected),holdout_subsets=[100,len(hold-dev),len(hold-dev-val)])))
