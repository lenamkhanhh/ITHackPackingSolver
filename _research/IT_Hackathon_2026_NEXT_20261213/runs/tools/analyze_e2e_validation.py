"""One-use acceptance verdict; no retuning after this script."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'benchpub';P=ROOT.parent/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=P/'runs'
sys.path.insert(0,str(ROOT/'budget31'))
from analyze import summarize
plan=json.loads((ROOT/'e2e26/PLAN_VAL.json').read_text(encoding='utf8'));step=plan['step'];tag=f'STEP{step}_VAL'
rows=[json.loads(s) for s in (R/(tag+'_ROWS.jsonl')).read_text(encoding='utf8').splitlines()]
candidate=plan['methods'][-1];reference=plan['methods'][0]
result=summarize(plan,rows,candidate=candidate,references=(reference,))
comparison=result['comparisons'][reference]
selected=[r for r in rows if r['method']==candidate]
gates=dict(wa_ci_entirely_negative=comparison['wa_delta_ci95'][1]<0,
    no_loss_over_one=comparison['worst_kit_delta']>=-1,
    all_valid_margin=all(r['accepted'] and r['margin']['margin_ok'] for r in selected),
    max_wall_110=max(r['execution']['wall_seconds'] for r in selected)<=110,
    btc_nondecreasing=comparison['sources']['BTC']['kit_delta']>=0)
result.update(acceptance_gates=gates,accepted_step=all(gates.values()),validation_used=True,
    primitive_confirmation_required=step==3,default_promoted=False)
if step==3:
    result['accepted_step']&=json.loads((R/'STEP3_CONFIRM_SUMMARY.json').read_text())['block_confirmation_pass']
result.pop('grow',None);result['gates']=gates
(R/(tag+'_SUMMARY.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
state=json.loads((R/'E2E_STATE.json').read_text());assert state['validation_used'][str(step)]
state[f'step{step}_accepted']=result['accepted_step']
if result['accepted_step']:state['retained_engine']=candidate
else:state.setdefault('retained_engine','control90')
state['current_step']=step+1
(R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
print(json.dumps(dict(step=step,candidate=candidate,methods=result['methods'],comparison=comparison,gates=gates,
    accepted_step=result['accepted_step'],retained_engine=state['retained_engine']),indent=2))
