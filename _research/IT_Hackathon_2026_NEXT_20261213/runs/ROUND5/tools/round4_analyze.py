"""Frozen A/A-calibrated kit-count statistics; no parameter search or solver."""
import json
import numpy as np
import round4_manage as m


def comparison(ids,own,ref):
    delta=np.asarray([own[i]['n']-ref[i]['n'] for i in ids],float)
    rng=np.random.default_rng(20261213)
    boot=rng.choice(delta,(10000,len(ids)),replace=True).sum(axis=1)
    return dict(cases=len(ids),candidate_kits=sum(own[i]['n'] for i in ids),reference_kits=sum(ref[i]['n'] for i in ids),
        kit_delta=int(delta.sum()),worst_loss=max(0,int(-delta.min())),WTL=[int((delta>0).sum()),int((delta==0).sum()),int((delta<0).sum())],
        kit_delta_sum_CI95=np.quantile(boot,[.025,.975]).tolist(),candidate_total_WA=sum(own[i]['WA'] for i in ids),
        reference_total_WA=sum(ref[i]['WA'] for i in ids),WA_delta=sum(own[i]['WA']-ref[i]['WA'] for i in ids))


def result(plan,rows,method):
    ids=[case['id'] for case in plan['cases']]
    own={r['case_id']:r for r in rows if r['method']==method};ref={r['case_id']:r for r in rows if r['method']=='control'}
    assert set(own)==set(ref)==set(ids)
    comp=comparison(ids,own,ref);noise=plan['noise_gate']
    wall=max(r['execution']['wall_seconds'] for r in own.values())
    gates=dict(total_above_AA_noise=comp['kit_delta']>noise['total_threshold'],
        bootstrap_not_worse_than_AA_noise=comp['kit_delta_sum_CI95'][0]>=noise['CI_sum_lower_floor'],
        worst_within_AA_noise=comp['worst_loss']<=noise['worst_loss_limit'],
        valid_margin=all(r['accepted'] and r['margin']['margin_ok'] for r in own.values()),maxwall110=wall<=110,
        valid_control=all(r['accepted'] and r['margin']['margin_ok'] for r in ref.values()))
    sources={source:comparison([c['id'] for c in plan['cases'] if c['source']==source],own,ref) for source in sorted({c['source'] for c in plan['cases']})}
    # Section2 still requires reporting BTC and rejects gains confined to Vinh.
    if 'BTC' in sources and len(sources)>1:gates['BTC_improves']=sources['BTC']['kit_delta']>0
    metrics=[r['metric'] or {} for r in own.values()]
    reserve=[v['fallback_seconds'] for v in metrics if v.get('fallback_used') and (v.get('flags') or {}).get('watchdog')]
    gates['watchdog_paid_fallback35']=all(t>=35 for t in reserve)
    losses=[dict(case_id=i,delta=own[i]['n']-ref[i]['n'],n=own[i]['n'],control_n=ref[i]['n'],
        chosen=(own[i]['metric'] or {}).get('chosen'),candidate_counts=(own[i]['metric'] or {}).get('candidate_counts'),
        reason=(own[i]['metric'] or {}).get('selection_reason')) for i in ids if own[i]['n']<ref[i]['n']]
    return dict(comparison=comp,sources=sources,maxwall=wall,gates=gates,passed=all(gates.values()),losses=losses,
        chosen={name:sum(v.get('chosen')==name for v in metrics) for name in ['block','fallback','minimum']},
        minimum_watchdog_fallback_seconds=min(reserve) if reserve else None,
        engine_errors=sum((v.get('engine_status') or {}).get('returncode') not in [0,-9] for v in metrics))


def analyze():
    plan=m.read(m.PROTO/'PLAN.json');epoch=plan['epoch'];state=m.read(m.R/'STATE.json')
    rows=[json.loads(s) for s in (m.R/(epoch+'_ROWS.jsonl')).read_text().splitlines()]
    assert len(rows)==len(plan['cases'])*len(plan['methods'])
    if plan['cohort']=='reference':
        ids=[c['id'] for c in plan['cases']];own={r['case_id']:r for r in rows if r['method']=='stack'};ref={r['case_id']:r for r in rows if r['method']=='minh:3'}
        summary=dict(epoch=epoch,reference_only=True,not_an_acceptance_gate=True,comparison=comparison(ids,own,ref),
            own_valid_margin=all(r['accepted'] and r['margin']['margin_ok'] for r in own.values()),blackbox_valid=all(r['accepted'] for r in ref.values()))
        state['large_used']['reference'].update(completed=True,passed=summary['own_valid_margin'])
    else:
        results={method:result(plan,rows,method) for method in plan['methods'] if method!='control'}
        summary=dict(epoch=epoch,results=results,third_use=plan.get('third_use',False),bootstrap_cases=10000,noise_gate=plan['noise_gate'])
        if plan['cohort']=='dev':
            full=results['stack']['comparison']['candidate_kits'];selected=dict(m.FULL);contributions={}
            for feature in m.FEATURES:
                arm='no_'+feature;drop_delta=full-results[arm]['comparison']['candidate_kits']
                remove=feature=='edge' or drop_delta<=0
                selected[feature]=selected[feature] and not remove
                contributions[feature]=dict(full_minus_LOO=drop_delta,removed=remove,forced_inert=feature=='edge')
            positive=[method for method,value in results.items() if value['comparison']['kit_delta']>0 and value['gates']['valid_margin'] and value['gates']['maxwall110']]
            summary.update(component_contributions=contributions,selected_flags=selected,positive_stack_arms=positive,
                selection_note='4D is component screening,not acceptance. Follow preregistered any-positive rule; one final pruned combination gets VAL for the actual AA gate. No secondDEV.')
            state['selected_flags']=selected
            state['current']='val' if positive else 'quality_stopped_DEV'
        elif plan['cohort']=='val':
            summary['passed']=results['stack']['passed'];state['VAL_passed']=summary['passed'];state['current']='large' if summary['passed'] else 'quality_stopped_VAL'
        else:
            cohort=plan['cohort'];summary['passed']=results['stack']['passed']
            cached_path=m.c.RUNS/('STEP7_'+cohort.upper()+'_CACHED_ROWS.jsonl')
            cached={r['case_id']:r for r in map(json.loads,cached_path.read_text().splitlines())}
            own={r['case_id']:r for r in rows if r['method']=='stack'}
            summary['historical_olddefault_descriptive_only']=comparison([c['id'] for c in plan['cases']],own,cached)
            state['large_used'][cohort].update(completed=True,passed=summary['passed'])
    state['epochs'][epoch]['completed']=True
    if len(state['large_used'])==3 and all(v.get('completed') for v in state['large_used'].values()):
        state['large_passed']=all(state['large_used'][name]['passed'] for name in ['holdout','btc'])
        state['current']='quality_complete_then_smoke'
    m.write(m.R/(epoch+'_SUMMARY.json'),summary);m.write(m.R/'STATE.json',state)
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':analyze()
