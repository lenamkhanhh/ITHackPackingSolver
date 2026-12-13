"""Case-paired statistics against exact cached subsets; no retuning endpoint."""
import argparse,json
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent;B=P/'benchpub';R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'


def compare(ids,candidate,reference):
    delta=np.array([candidate[k]['WA']-reference[k]['WA'] for k in ids],float)
    rng=np.random.default_rng(20261213)
    bootstrap=rng.choice(delta,(10000,len(delta)),replace=True).mean(axis=1)
    kits=[candidate[k]['n']-reference[k]['n'] for k in ids]
    return dict(cases=len(ids),candidate_kits=sum(candidate[k]['n'] for k in ids),
        reference_kits=sum(reference[k]['n'] for k in ids),kit_delta=sum(kits),worst_kit_delta=min(kits),
        WTL=[sum(d>0 for d in kits),sum(d==0 for d in kits),sum(d<0 for d in kits)],
        total_WA_delta=float(delta.sum()),mean_WA_delta=float(delta.mean()),
        mean_WA_ci95=np.quantile(bootstrap,[.025,.975]).tolist())


def analyze(cohort):
    plan=json.loads((B/f'e2e26/large/{cohort}.json').read_text());tag='STEP7_'+cohort.upper()
    rows=[json.loads(s) for s in (R/(tag+'_ROWS.jsonl')).read_text().splitlines()]
    ids=[c['id'] for c in plan['cases']];index={r['case_id']:r for r in rows if r['method']=='next'}
    assert set(index)==set(ids) and len(index)==len(ids)
    own=list(index.values());valid=all(r['accepted'] and r['margin']['margin_ok'] for r in own)
    max_wall=max(r['execution']['wall_seconds'] for r in own)
    result=dict(cohort=cohort,cases=len(ids),candidate_kits=sum(r['n'] for r in own),
        accepted=sum(r['accepted'] for r in own),margin_ok=sum(r['margin']['margin_ok'] for r in own),
        empty_output_cases=sum(r['n']==0 for r in own),
        max_wall=max_wall,budget=120,cpus=3,checker_unchanged=True,default_rerun=False,
        cached_default_is_different_runner=True,comparisons={})
    gates=dict(all_valid_margin=valid,max_wall110=max_wall<=110)
    if cohort=='reference':
        cached=[json.loads(s) for s in (R/'STEP7_REFERENCE_CACHED_ALLOWED_ROWS.jsonl').read_text().splitlines()]
        cached={r['case_id']:r for r in cached if r['variant']=='minh:3'}
        fresh={r['case_id']:r for r in rows if r['method']=='minh:3'}
        assert set(cached)==set(fresh)==set(ids)
        result['comparisons']['cached_minh33']=compare(ids,index,cached)
        result['comparisons']['same_runner_minh33']=compare(ids,index,fresh)
        result['minh_same_runner_accepted']=sum(r['accepted'] for r in fresh.values())
        result['minh_max_wall']=max(r['execution']['wall_seconds'] for r in fresh.values())
        gates.update(fresh_blackbox_valid=all(r['accepted'] for r in fresh.values()),
            kits_ge_cached_minh33=result['comparisons']['cached_minh33']['kit_delta']>=0,
            kits_ge_same_runner_minh33=result['comparisons']['same_runner_minh33']['kit_delta']>=0)
        result['fresh_pairing_same_runner']=True
    else:
        cached=[json.loads(s) for s in (R/(tag+'_CACHED_ROWS.jsonl')).read_text().splitlines()]
        cached={r['case_id']:r for r in cached};assert set(cached)==set(ids)
        result['comparisons']['cached_default']=compare(ids,index,cached)
        comp=result['comparisons']['cached_default']
        if cohort=='holdout':
            overlap=json.loads((R/'STEP7_HOLDOUT_OVERLAP.json').read_text())
            dev=set(overlap['dev_overlap']);val=set(overlap['val_overlap'])
            for name,subset in [('exclude_DEV40',[k for k in ids if k not in dev]),
                                ('exclude_DEV40_VAL49',[k for k in ids if k not in dev|val])]:
                result['comparisons'][name]=compare(subset,index,cached)
            result['overlap']=overlap
            gates.update(WA_ci_entirely_negative=comp['mean_WA_ci95'][1]<0,no_loss_over_one=comp['worst_kit_delta']>=-1)
        else:gates['kits_gt_cached790']=comp['kit_delta']>0
    result.update(gates=gates,passed=all(gates.values()),no_default_promotion=True)
    (R/(tag+'_SUMMARY.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
    state=json.loads((R/'E2E_STATE.json').read_text());state[f'step7_{cohort}_passed']=result['passed']
    if all(state.get(f'step7_{name}_completed') for name in ['holdout','reference','btc']):
        state['step7_passed']=all(state.get(f'step7_{name}_passed',False) for name in ['holdout','reference','btc'])
        state['step7_all_cohorts_completed']=True
    (R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cohort',required=True,choices=['holdout','reference','btc']);a=p.parse_args();analyze(a.cohort)
