"""Case-clustered continuous block comparison; never starts an engine."""
import numpy as np


def paired_block_stats(rows,candidate,reference):
    by_method={name:{} for name in [candidate,reference]};source={};diagnostics={}
    for row in rows:
        if row['method'] not in by_method:continue
        method=row['method'];source[row['case_id']]=row['source']
        observations=row.get('block_observations',[])
        for block in observations:
            if not all(block.get(k) for k in ['retained','valid','margin_ok']):continue
            key=(row['case_id'],block['k'],block['seed'])
            if key in by_method[method]:raise ValueError('Duplicate matched block key')
            value=block['mm_per_kit']
            if not np.isfinite(value) or value<=0:raise ValueError('Invalid certified length')
            by_method[method][key]=value
    keys=set(by_method[candidate]) & set(by_method[reference]);deltas={};percents={}
    for key in sorted(keys):
        current=by_method[candidate][key];old=by_method[reference][key]
        deltas.setdefault(key[0],[]).append(current-old)
        percents.setdefault(key[0],[]).append(100*(current-old)/old)
    def summary(cases):
        cases=[c for c in cases if c in deltas]
        if not cases:return dict(cases=0,pairs=0,mean_mm_per_kit_delta=None,ci95=None,mean_percent_delta=None)
        values=np.array([np.mean(deltas[c]) for c in cases]);rng=np.random.default_rng(20261213)
        boot=rng.choice(values,(10000,len(cases)),replace=True).mean(axis=1)
        return dict(cases=len(cases),pairs=sum(len(deltas[c]) for c in cases),
            mean_mm_per_kit_delta=float(values.mean()),ci95=np.quantile(boot,[.025,.975]).tolist(),
            mean_percent_delta=float(np.mean([np.mean(percents[c]) for c in cases])))
    for method in by_method:
        obs=[b for r in rows if r['method']==method for b in r.get('block_observations',[])]
        diagnostics[method]=dict(observations=len(obs),retained_certified=len(by_method[method]),
            unpaired_certified=len(set(by_method[method])-keys),not_retained_or_certified=len(obs)-len(by_method[method]))
    return dict(overall=summary(sorted(source)),sources={s:summary([c for c in sorted(source) if source[c]==s]) for s in sorted(set(source.values()))},
        diagnostics=diagnostics,case_deltas={c:float(np.mean(v)) for c,v in deltas.items()},
        pairing='same case,k,seed; case means then10000case bootstrap; unmatched blocks excluded and counted')
