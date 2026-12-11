"""Predeclared paired seed comparisons, including failure rows unchanged."""
from collections import Counter
import numpy as np
import bench

def summarize(rows,plan):
    expected={(t['case_id'],t['seed'],t['method']) for t in bench.make_schedule(plan,0,1)}
    index={(r['case_id'],r['seed'],r['method']):r for r in rows}
    if len(rows)!=len(index) or set(index)!=expected:raise ValueError('Incomplete or duplicate paired blocks')
    primary=plan['primary_case'];seeds=plan['primary_seeds'];spec=plan['analysis']
    draws=np.random.default_rng(spec['bootstrap_seed']).integers(0,len(seeds),size=(spec['bootstrap_draws'],len(seeds)))
    def compare(keys,new,old,bootstrap=False):
        pairs=[(index[c,s,new],index[c,s,old]) for c,s in keys]
        delta=np.array([x['n']-y['n'] for x,y in pairs],dtype=float)
        denom=sum(y['WA'] for x,y in pairs)
        result=dict(pairs=len(pairs),mean_kit_delta=float(delta.mean()),kit_deltas=delta.tolist(),
            wins=int((delta>0).sum()),ties=int((delta==0).sum()),losses=int((delta<0).sum()),
            WA_change_percent=100*(sum(x['WA'] for x,y in pairs)/denom-1) if denom else None)
        if bootstrap:result['seed_bootstrap_95_ci']=np.quantile(delta[draws].mean(axis=1),[.025,.975]).tolist()
        return result
    contrasts={f'{new}_minus_{old}':compare([(primary,s) for s in seeds],new,old,True) for new,old in spec['primary_contrasts']}
    methods={}
    for method in plan['methods']:
        subset=[index[primary,s,method] for s in seeds];ns=[r['n'] for r in subset]
        methods[method]=dict(counts=ns,mean_n=float(np.mean(ns)),min_n=min(ns),max_n=max(ns),accepted=sum(r['accepted'] for r in subset),
            at_least_68=sum(n>=68 for n in ns),mean_wall_seconds=float(np.mean([r['wall_seconds'] for r in subset])))
    keys=[(case,seed) for case in plan['control_cases'] for seed in plan['control_seeds']]
    controls={f'{new}_minus_{old}':compare(keys,new,old) for new,old in spec['primary_contrasts']}
    per_case={case:{m:[index[case,s,m]['n'] for s in plan['control_seeds']] for m in plan['methods']} for case in plan['control_cases']}
    return dict(runs=len(rows),accepted=sum(r['accepted'] for r in rows),execution_statuses=dict(Counter(r['execution_status'] for r in rows)),
        primary_seed_count=len(seeds),primary_methods=methods,primary_contrasts=contrasts,controls=dict(contrasts=controls,counts=per_case),
        interval_scope='Joint paired root-seed bootstrap on one already observed synthetic input, not a dataset-population interval.',
        attribution_scope='Matching is exact per own incumbent. Later adaptive trajectories can differ. Reference geometry preparation and sampling overhead are inside wall budget.')
