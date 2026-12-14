"""Frozen case bootstrap gates and explicit final objective, no search."""
import json
import numpy as np
import round5_manage as m
from round4_analyze import comparison,result


def analyze():
    p=m.read(m.PROTO/'PLAN.json');s=m.read(m.R/'STATE.json');c=p['component'];cohort=p['cohort'];epoch=p['epoch'];cs=s['components'][c]
    rows=[json.loads(line) for line in (m.R/(epoch+'_ROWS.jsonl')).read_text().splitlines()]
    ids=[q['id'] for q in p['cases']];own={r['case_id']:r for r in rows if r['method']=='stack'}
    assert set(own)==set(ids) and len(rows)==len(ids)*len(p['methods'])
    if cohort=='reference':
        ref={r['case_id']:r for r in rows if r['method']=='minh:3'};v=comparison(ids,own,ref)
        gates=dict(kits_ge_minh3=v['kit_delta']>=0,own_valid_margin=all(r['accepted'] and r['margin']['margin_ok'] for r in own.values()),
            own_maxwall110=max(r['execution']['wall_seconds'] for r in own.values())<=110,blackbox_valid=all(r['accepted'] for r in ref.values()))
        summary=dict(epoch=epoch,component=c,cohort=cohort,comparison=v,gates=gates,passed=all(gates.values()),fresh_samehost=True)
        cs['audits'][cohort].update(completed=True,passed=summary['passed']);s['current']=c+'_BTC'
    else:
        value=result(p,rows,'stack')
        value['engine_errors']=sum((r.get('metric') or {}).get('engine_execution',{}).get('returncode',0) not in [0,-9] for r in own.values())
        summary=dict(epoch=epoch,component=c,cohort=cohort,results=dict(stack=value),noise_gate=p['noise_gate'])
        if cohort=='btc':
            v=value['comparison'];gates=dict(total_ge_control90=v['kit_delta']>=0,worstloss_le2=v['worst_loss']<=2,
                valid_margin=value['gates']['valid_margin'],maxwall110=value['gates']['maxwall110'],valid_control=value['gates']['valid_control'])
            summary.update(gates=gates,passed=all(gates.values()),AA_total_threshold_not_applied_here='Section10.5 says BTC nondecrease; A/A isDEV/VAL gate')
            cs['audits'][cohort].update(completed=True,passed=summary['passed'])
            s['target_reached']=cs['audits']['reference']['passed'] and summary['passed'];s['current']='target_reached' if s['target_reached'] else ('5C' if c=='5B' else 'components_exhausted')
        else:
            if cohort=='val' and c=='5C' and s.get('5C_VAL_exception',{}).get('authorized'):
                ref={r['case_id']:r for r in rows if r['method']=='control'}
                delta=np.asarray([own[i]['WA']-ref[i]['WA'] for i in ids],float)
                boot=np.random.default_rng(20261213).choice(delta,(10000,len(ids)),replace=True).sum(axis=1)
                value['WA_delta_sum_CI95']=np.quantile(boot,[.025,.975]).tolist()
                value['original_AA_gates_report_only']=value['gates']
                value['gates']=dict(total_delta_positive=value['comparison']['kit_delta']>0,
                    worst_loss_le2=value['comparison']['worst_loss']<=2,valid_margin=value['gates']['valid_margin'],
                    maxwall110=value['gates']['maxwall110'],valid_control=value['gates']['valid_control'])
                value['passed']=all(value['gates'].values())
                summary['explicit_user_exception']=True
                summary['CI_is_report_only_not_a_gate']=True
                summary['positive_delta_statistically_supported']=value['comparison']['kit_delta_sum_CI95'][0]>0
            elif cohort=='val' and s.get('VAL_common_section3',False):
                ref={r['case_id']:r for r in rows if r['method']=='control'}
                delta=np.asarray([own[i]['WA']-ref[i]['WA'] for i in ids],float)
                boot=np.random.default_rng(20261213).choice(delta,(10000,len(ids)),replace=True).sum(axis=1)
                ci=np.quantile(boot,[.025,.975]).tolist();value['WA_delta_sum_CI95']=ci
                value['gates'].update(VAL_section3_WA_CI_negative=ci[1]<0,VAL_section3_worstloss_le1=value['comparison']['worst_loss']<=1)
                value['passed']=all(value['gates'].values())
            summary['passed']=value['passed']
            if cohort=='dev':
                cs['dev_passed']=summary['passed'];cs['last_DEV_epoch']=epoch
                s['current']=c+'_VAL' if summary['passed'] else ('5C' if c=='5B' else 'components_exhausted')
            elif cohort=='val':
                cs['val_passed']=summary['passed'];cs['accepted']=summary['passed']
                if summary['passed']:
                    s['accepted_stack']=p['candidate_components'];s['current']=c+'_REFERENCE'
                else:s['current']='stopped_after_5C_exception_VAL_fail' if c=='5C' and s.get('5C_VAL_exception',{}).get('authorized') else ('5C' if c=='5B' else 'components_exhausted')
    metrics=[r.get('metric') or {} for r in own.values()]
    summary['mechanism']=dict(holes_added_kits=sum(v.get('holes',{}).get('added_kits',0) for v in metrics),
        holes_attempted_cases=sum(bool(v.get('holes',{}).get('events')) for v in metrics),
        holes_error_cases=sum('holes_error' in v for v in metrics),
        holes_targets_accepted=sum(e.get('accepted',False) for v in metrics for e in v.get('holes',{}).get('events',[])),
        dense_engine_cases=sum('dense' in v.get('components',[]) for v in metrics))
    s['epochs'][epoch]['completed']=True
    m.write(m.R/(epoch+'_SUMMARY.json'),summary);m.write(m.R/'STATE.json',s)
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':analyze()
