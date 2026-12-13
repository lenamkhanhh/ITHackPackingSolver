"""Statistics only; consumes independently rejudged private rows, no solver."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'benchpub'
RUNS=ROOT.parent/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
sys.path.insert(0,str(ROOT/'budget31'))
from analyze import summarize
plan=json.loads((ROOT/'e2e26/PLAN.json').read_text())
from manage_e2e import run_tag
tag=run_tag(plan)
rows=[json.loads(line) for line in (RUNS/(tag+'_ROWS.jsonl')).read_text().splitlines()]
candidate=plan['methods'][-1];reference=plan['methods'][0]
result=summarize(plan,rows,candidate=candidate,references=(reference,))
selected=[r for r in rows if r['method']==candidate]
result['grow30']=dict(cases=len(selected),actual_ge30=sum(r.get('grow_seconds',0)>=30 for r in selected),
    actual_ge35=sum(r.get('grow_seconds',0)>=35 for r in selected),
    success=sum(r.get('n_plus_1_success',False) for r in selected),
    skipped_excess=sum(any(e.get('skipped')=='excess_over_limit' for e in r.get('grow',[])) for r in selected))
comparison=result['comparisons'][reference]
result['acceptance']=dict(dev_quality=comparison['kit_delta']>=0 and comparison['sources']['BTC']['kit_delta']>0,
    all_valid_margin=result['gates']['valid_and_margin'],max_wall_110=result['gates']['max_wall_110'],
    literal_grow90=result['grow30']['actual_ge30']/len(selected)>=.9,validation_used=False)
result['acceptance']['dev_pass']=all(result['acceptance'][k] for k in ['dev_quality','all_valid_margin','max_wall_110','literal_grow90'])
if plan['step']==2:
    from e2e_block_stats import paired_block_stats
    blocks=paired_block_stats(rows,candidate,reference);result['continuous_blocks']=blocks
    btc=blocks['sources']['BTC'];overall=blocks['overall']
    continuous=(overall['mean_mm_per_kit_delta'] is not None and overall['mean_mm_per_kit_delta']<0
                and btc['mean_mm_per_kit_delta'] is not None and btc['mean_mm_per_kit_delta']<0)
    result['acceptance']=dict(continuous_improvement=continuous,
        matched_btc_coverage=btc['cases']/28,nonworse_kits=comparison['kit_delta']>=0 and comparison['sources']['BTC']['kit_delta']>=0,
        all_valid_margin=result['gates']['valid_and_margin'],max_wall_110=result['gates']['max_wall_110'],validation_used=False)
    result['acceptance']['dev_pass']=all(result['acceptance'][k] for k in ['continuous_improvement','nonworse_kits','all_valid_margin','max_wall_110'])
if plan['step']==3:
    confirmation=json.loads((RUNS/'STEP3_CONFIRM_SUMMARY.json').read_text())
    result['acceptance']=dict(block_confirmation_pass=confirmation['block_confirmation_pass'],
        nonworse_kits=comparison['kit_delta']>=0,btc_nondecreasing=comparison['sources']['BTC']['kit_delta']>=0,
        all_valid_margin=result['gates']['valid_and_margin'],max_wall_110=result['gates']['max_wall_110'],
        validation_used=False)
    result['acceptance']['dev_pass']=all(result['acceptance'][k] for k in ['block_confirmation_pass','nonworse_kits','btc_nondecreasing','all_valid_margin','max_wall_110'])
if plan['step']==5:
    component=json.loads((RUNS/'STEP5_COMPONENT2_SUMMARY.json').read_text())
    gates=dict(component_pass=component['component_pass'],nonworse_kits=comparison['kit_delta']>=0,
        btc_improves=comparison['sources']['BTC']['kit_delta']>0,wa_not_increased=comparison['mean_case_wa_delta']<=0,
        all_valid_margin=result['gates']['valid_and_margin'],max_wall_110=result['gates']['max_wall_110'])
    result['acceptance']=dict(**gates,validation_used=False,dev_pass=all(gates.values()))
if plan['step']==1:result['gates']['literal_grow90']=result['acceptance']['literal_grow90']
else:result['gates'].pop('literal_grow90',None)
result.update(step=plan['step'],attempt=plan['attempt'],not_validation=True,not_default_promotion=True)
(RUNS/(tag+'_SUMMARY.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result,indent=2))
