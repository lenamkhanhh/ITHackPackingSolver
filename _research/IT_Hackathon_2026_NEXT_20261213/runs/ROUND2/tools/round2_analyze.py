"""Prespecified case bootstrap; no solver execution or parameter search."""
import argparse,json,math
import numpy as np
import round2_manage as m
from analyze_e2e_large import compare


def margin_fallback(metric):
    metric=metric or {}
    return metric.get('margin_fallback_count',0)>0 or (metric.get('fallback_meta') or {}).get('margin_fallback_used',False)


def summarize(plan,rows,method,reference='control'):
    ids=[c['id'] for c in plan['cases']]
    own={r['case_id']:r for r in rows if r['method']==method}
    ref={r['case_id']:r for r in rows if r['method']==reference}
    assert set(own)==set(ref)==set(ids)
    comp=compare(ids,own,ref) if all(math.isfinite(r['WA']) for r in [*own.values(),*ref.values()]) else None
    sources={s:compare([c['id'] for c in plan['cases'] if c['source']==s],own,ref)
             for s in sorted({c['source'] for c in plan['cases']})} if comp else {}
    maxwall=max(r['execution']['wall_seconds'] for r in own.values())
    valid=all(r['accepted'] and r['margin']['margin_ok'] for r in own.values())
    gates=dict(valid_margin=valid,max_wall110=maxwall<=110,finite_scores=comp is not None)
    gates['control_valid_margin']=all(r['accepted'] and r['margin']['margin_ok'] for r in ref.values())
    gates['control_maxwall110']=max(r['execution']['wall_seconds'] for r in ref.values())<=110
    if comp:
        gates.update(total_nondecreasing=comp['kit_delta']>=0,BTC_improves=sources['BTC']['kit_delta']>0)
        if plan['cohort']=='val':gates.update(WA_ci_negative=comp['mean_WA_ci95'][1]<0,worst_loss_le1=comp['worst_kit_delta']>=-1)
    default_comp=None
    if plan['step']=='R1':
        # Audit the actual paid budget, not the old child flag which only
        # covered aborts before the first certified block. Raw rows stay intact.
        gates['fallback35']=all((not ((r['metric'] or {}).get('fallback_used') or (r['metric'] or {}).get('source')=='timed_original_default' or (r['metric'] or {}).get('block_abort_s') is not None))
            or (r['metric'] or {}).get('fallback_seconds',0)>=35 for r in own.values())
        if 'default' in plan['methods']:
            default={r['case_id']:r for r in rows if r['method']=='default'}
            gates['default_loss_le1']=min(own[k]['n']-default[k]['n'] for k in ids)>=-1
            default_comp=compare(ids,own,default)
    if plan['step']=='R2':
        gates['margin_fallback_no_increase']=sum(margin_fallback(r['metric']) for r in own.values())<=sum(margin_fallback(r['metric']) for r in ref.values())
    diagnostics={}
    for name,index in [('candidate',own),('control',ref)]:
        metrics=[r['metric'] or {} for r in index.values()]
        gaps=[v['true_minimum_gap_mm'] for v in metrics if v.get('true_minimum_gap_mm') is not None]
        diagnostics[name]=dict(jitter_repaired_cases=sum(v.get('jitter_repaired',False) for v in metrics),
            margin_fallback_cases=sum(margin_fallback(v) for v in metrics),
            true_minimum_gap_mm=min(gaps) if gaps else None,
            early_abort_cases=sum(v.get('block_abort_s') is not None for v in metrics),
            fallback_cases=sum(v.get('fallback_used',v.get('source')=='timed_original_default') for v in metrics))
    if plan['step']=='R3':
        def blocks(meta):
            found=[]
            if isinstance(meta,dict):
                for value in meta.get('blocks',[]):
                    if 'length' in value and value.get('k',0)>0:found.append(value['length']/value['k'])
                for value in meta.values():found.extend(blocks(value))
            elif isinstance(meta,list):
                for value in meta:found.extend(blocks(value))
            return found
        matched=[]
        for caseid in ids:
            values=blocks(ref[caseid]['metric'] or {})
            arms=(own[caseid]['metric'] or {}).get('arms',[])
            events=[event for arm in arms if arm['arm']=='periodic' for event in arm['metric'].get('periodic_events',[]) if event.get('kept')]
            if values and events:matched.append(dict(case_id=caseid,control_mm_per_kit=min(values),periodic_mm_per_kit=min(e['mm_per_kit'] for e in events)))
        diagnostics['mm_per_kit']=dict(pairs=matched,caveat='Samecase/seed; differentk and CPUallocation, descriptive only')
        metrics=[r['metric'] or {} for r in own.values()]
        periodic_arms=[arm for metric in metrics for arm in metric.get('arms',[]) if arm['arm']=='periodic']
        diagnostics['periodic_usage']=dict(arm_safe_cases=sum(arm['safe'] for arm in periodic_arms),
            arm_process_failures=sum(arm['execution']['status']!='OK' for arm in periodic_arms),
            kept_strip_cases=sum(any(event.get('kept') for event in arm['metric'].get('periodic_events',[])) for arm in periodic_arms),
            final_selected_cases=sum(metric.get('source')=='periodic' for metric in metrics))
    return dict(comparison=comp,sources=sources,max_wall=maxwall,accepted=sum(r['accepted'] for r in own.values()),
                cases=len(ids),gates=gates,passed=all(gates.values()),diagnostics=diagnostics,default_comparison=default_comp)


def analyze():
    plan=m.read(m.PROTO/'PLAN.json');epoch=plan['epoch'];state=m.read(m.R/'STATE.json')
    rows=[json.loads(s) for s in (m.R/(epoch+'_ROWS.jsonl')).read_text().splitlines()]
    results={name:summarize(plan,rows,name) for name in plan['methods'] if name not in ['control','default']}
    eligible=[(v['comparison']['mean_WA_delta'],name) for name,v in results.items() if v['passed']]
    selected=min(eligible)[1] if eligible else None
    # The small-gap arm is not retained if it needs repairs on more cases than1.01.
    if plan['step']=='R2' and selected=='gap1006' and 'gap101' in [name for _,name in eligible]:
        repairs=lambda name:sum((r['metric'] or {}).get('jitter_repaired',False) for r in rows if r['method']==name)
        if repairs('gap1006')>repairs('gap101'):selected='gap101'
    summary=dict(epoch=epoch,results=results,selected=selected,bootstrap_cases=10000,bootstrap_seed=20261213,
                 seed=42,locked_read=False,default_changed=False)
    m.write(m.R/(epoch+'_SUMMARY.json'),summary)
    state['epochs'][epoch]['completed']=True;state['epochs'][epoch]['selected']=selected
    m.write(m.R/'STATE.json',state)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':analyze()
