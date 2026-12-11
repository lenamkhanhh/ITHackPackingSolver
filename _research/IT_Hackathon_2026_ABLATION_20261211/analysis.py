"""Predeclared paired contrasts; analysis only, never solver tuning."""
from collections import Counter
import numpy as np
import bench

def removed_types(data,initial_n,certificate):
    if type(initial_n) is not int or initial_n<0:raise ValueError('Invalid initial kit count')
    counts=Counter();pieces=data['pieces']
    for bin_ in certificate['bins']:
        if bin_.get('copies',1)!=1:raise ValueError('Only one physical bin permitted')
        for item in bin_['items']:
            idx=item['id']
            if type(idx) is not int or not 0<=idx<len(pieces):raise ValueError('Unknown retained type')
            counts[idx]+=1
    removed={p['id']:initial_n*p['quantity']-counts[i] for i,p in enumerate(pieces)}
    if any(n<0 for n in removed.values()):raise ValueError('Retained count exceeds incumbent')
    return removed

def summarize(rows,plan):
    expected={(t['case_id'],t['seed'],t['method']) for t in bench.make_schedule(plan,0,1)}
    index={(r['case_id'],r['seed'],r['method']):r for r in rows}
    if len(rows)!=len(index) or set(index)!=expected:raise ValueError('Incomplete or duplicate paired blocks')
    primary=plan['primary_case'];seeds=plan['primary_seeds']
    contrasts=[('cold','current'),('warm','cold'),('random','warm'),('geometry','random'),('geometry','warm'),('geometry','cold'),('geometry','current')]
    # Resample root seeds jointly across contrasts, never individual methods.
    draws=np.random.default_rng(20261211).integers(0,len(seeds),size=(10000,len(seeds)))
    def compare(keys,new,old,bootstrap=False):
        pairs=[(index[c,s,new],index[c,s,old]) for c,s in keys]
        delta=np.array([x['n']-y['n'] for x,y in pairs],dtype=float)
        result=dict(pairs=len(pairs),mean_kit_delta=float(delta.mean()),kit_deltas=delta.tolist(),
            wins=int((delta>0).sum()),ties=int((delta==0).sum()),losses=int((delta<0).sum()),
            WA_change_percent=100*(sum(x['WA'] for x,y in pairs)/sum(y['WA'] for x,y in pairs)-1))
        if bootstrap:result['seed_bootstrap_95_ci']=np.quantile(delta[draws].mean(axis=1),[.025,.975]).tolist()
        return result
    primary_contrasts={f'{new}_minus_{old}':compare([(primary,s) for s in seeds],new,old,True) for new,old in contrasts}
    path=['cold_minus_current','warm_minus_cold','random_minus_warm','geometry_minus_random']
    telescoping=sum(primary_contrasts[k]['mean_kit_delta'] for k in path)
    assert abs(telescoping-primary_contrasts['geometry_minus_current']['mean_kit_delta'])<1e-9
    methods={}
    for method in ['current']+plan['methods']:
        subset=[index[primary,s,method] for s in seeds];ns=[r['n'] for r in subset]
        methods[method]=dict(counts=ns,mean_n=float(np.mean(ns)),min_n=min(ns),max_n=max(ns),
            accepted=sum(r['accepted'] for r in subset),at_least_68=sum(n>=68 for n in ns),mean_wall_seconds=float(np.mean([r['wall_seconds'] for r in subset])))
    keys=[(c,s) for c in plan['control_cases'] for s in plan['control_seeds']]
    control_contrasts={f'{new}_minus_{old}':compare(keys,new,old) for new,old in contrasts if old!='current'}
    per_case={c:{m:[index[c,s,m]['n'] for s in plan['control_seeds']] for m in plan['methods']} for c in plan['control_cases']}
    return dict(runs=len(rows),accepted=sum(r['accepted'] for r in rows),execution_statuses=dict(Counter(r['execution_status'] for r in rows)),
        primary_seed_count=len(seeds),primary_methods=methods,primary_contrasts=primary_contrasts,telescoping_sum=telescoping,
        controls=dict(pairs_per_contrast=len(keys),contrasts=control_contrasts,counts=per_case),
        interval_scope='10000 joint paired root-seed bootstrap draws, analysis seed 20261211; stochasticity on one already observed needles input only, not a dataset-population interval.',
        attribution_scope='Telescoping conditional comparisons along current->matched cold->full warm->random removal->geometry removal. Adaptive trajectories/interactions mean this is not a unique additive causal allocation.')
