"""Confirm one frozen parameter vector; case bootstrap, not seed pseudoreplication."""
import json,sys
from pathlib import Path
from e2e_block_stats import paired_block_stats
ROOT=Path(__file__).resolve().parent/'benchpub';R=ROOT.parent/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
sys.path.insert(0,str(ROOT/'e2e26'))
from tune_rejudge import validate_partition
plan=json.loads((ROOT/'e2e26/TUNE_CONFIRM.json').read_text(encoding='utf8'))
rows=[json.loads(s) for s in (R/'STEP3_CONFIRM_ROWS.jsonl').read_text(encoding='utf8').splitlines()]
receipts=json.loads((R/'STEP3_CONFIRM_RECEIPTS.json').read_text())
for receipt in receipts:
    subset=[r for r in rows if r['repository']==receipt['repository']]
    validate_partition(plan,subset,receipt['repository'],receipt['run_id'],receipt['plan_sha256'],receipt['source_manifest_sha256'])
converted=[]
for r in rows:
    observations=[dict(b,retained=bool(r['accepted'] and b['retained'])) for b in r['observations']]
    if not observations:observations=[dict(k=r['k'],seed=r['seed'],retained=False,valid=False,margin_ok=False,mm_per_kit=None)]
    converted.append(dict(r,block_observations=observations))
stats=paired_block_stats(converted,'trial','baseline')
index={(r['case_id'],r['variant'],r['method']):r for r in rows}
failures=0;wins=0;ties=0;losses=0
for c in plan['cases']:
    for v in plan['variants']:
        old=index[c['id'],v,'baseline'];new=index[c['id'],v,'trial']
        failures+=bool(old['accepted'] and not new['accepted'])
        if old['accepted'] and new['accepted']:
            delta=new['mm_per_kit']-old['mm_per_kit']
            wins+=delta<-1e-6;ties+=abs(delta)<=1e-6;losses+=delta>1e-6
overall=stats['overall'];btc=stats['sources']['BTC']
gates=dict(at_least300finite_pairs=overall['pairs']>=300,overall_ci_negative=overall['ci95'] is not None and overall['ci95'][1]<0,
    btc_improves=btc['mean_mm_per_kit_delta'] is not None and btc['mean_mm_per_kit_delta']<0,no_new_native_failure=failures==0)
result=dict(planned_pairs=400,rows=len(rows),stats=stats,continuous_WTL=[int(wins),int(ties),int(losses)],
    trial_failures_where_control_succeeded=int(failures),max_method_wall=max(r['execution']['wall_seconds'] for r in rows),
    gates=gates,block_confirmation_pass=all(gates.values()),fullpipeline_dev_passed=False,validation_used=False,default_promoted=False)
(R/'STEP3_CONFIRM_SUMMARY.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in result.items() if k!='stats'}|dict(overall=overall,BTC=btc),indent=2))
