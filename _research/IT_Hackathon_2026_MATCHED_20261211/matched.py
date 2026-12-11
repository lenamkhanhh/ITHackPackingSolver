"""Uniform deletion matched to frozen geometry type counts on own incumbent."""
import argparse
import copy
import json
from collections import Counter
from pathlib import Path
import sys
import time
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_PS_GEOM_20261210'))
import destroy as g
warm=g.warm
METHODS=('warm','random','matched_random','geometry')

def sample_matched(certificate,reference_removed,seed):
    bins=certificate['bins']
    if len(bins)!=1 or bins[0].get('copies',1)!=1:
        if not bins and not reference_removed:return []
        raise ValueError('Expected one physical bin')
    items=bins[0]['items'];reference=list(reference_removed)
    if any(type(i) is not int or not 0<=i<len(items) for i in reference) or len(reference)!=len(set(reference)):
        raise ValueError('Invalid reference indices')
    counts=Counter(items[i]['id'] for i in reference)
    rng=np.random.default_rng(np.random.SeedSequence([seed,20261211,1]))
    removed=[]
    for item_type,k in sorted(counts.items()):
        population=[i for i,item in enumerate(items) if item['id']==item_type]
        removed.extend(int(i) for i in rng.choice(population,size=k,replace=False))
    return sorted(removed)

def partial_initial(data,output,seed):
    start=time.perf_counter();saved=[];original=g.ORIGINAL_ENCODE
    def capture(instance,incumbent):
        certificate=original(instance,incumbent)
        saved.append(certificate)
        return certificate
    # Frozen geometry encodes once and deep-copies before deleting. Capture the
    # unchanged full certificate without a second encode/validation pass.
    g.ORIGINAL_ENCODE=capture
    try:
        _,reference=g.partial_initial(data,output,'geometry',seed)
    finally:
        g.ORIGINAL_ENCODE=original
    if len(saved)!=1:raise RuntimeError('Expected one geometry encoding')
    full=saved[0];removed=sample_matched(full,reference['removed'],seed)
    items=full['bins'][0]['items'] if full['bins'] else []
    def composition(indices):
        counts=Counter(items[i]['id'] for i in indices)
        return {piece['id']:counts[idx] for idx,piece in enumerate(data['pieces'])}
    actual=composition(removed);expected=composition(reference['removed'])
    if actual!=expected:raise RuntimeError('Type count mismatch')
    certificate=copy.deepcopy(full);indices=set(removed)
    if certificate['bins']:
        certificate['bins'][0]['items']=[item for i,item in enumerate(items) if i not in indices]
    info=dict(policy='matched_random',removed=removed,reference_removed=reference['removed'],
        removed_by_type=actual,reference_removed_by_type=expected,count_match=True,
        retained=len(items)-len(removed),overlap_with_reference=len(indices&set(reference['removed'])),
        geometry_reference=reference,reference_seconds=reference['seconds'],
        poses_tested=reference.get('poses_tested',0),seconds=time.perf_counter()-start,
        matching_scope='Frozen selector on own incumbent; later trajectories may diverge')
    return certificate,info

def solve(data,mode,budget=120,seed=42,workdir=None):
    if mode not in METHODS:raise ValueError('Unknown mode')
    if mode!='matched_random':return g.solve(data,mode,budget,seed,workdir)
    events=[];original=warm.encode
    def selected_initial(instance,incumbent):
        certificate,info=partial_initial(instance,incumbent,seed+1000000+len(events))
        events.append(info)
        return certificate
    warm.encode=selected_initial
    try:
        output,metrics=warm.solve(data,'ladder_warm',budget,seed,workdir)
    finally:
        warm.encode=original
    metrics.update(mode=mode,destruction=events,all_retained_items_movable=True)
    return output,metrics

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p.add_argument('--mode',choices=METHODS,required=True);p.add_argument('--budget',type=float,default=120);p.add_argument('--seed',type=int,default=42)
    a=p.parse_args();dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    output,metrics=solve(json.loads(Path(a.input).read_text()),a.mode,a.budget,a.seed,dest.parent/'work')
    dest.write_text(json.dumps(output,allow_nan=False),encoding='utf8')
    dest.with_suffix('.metrics.json').write_text(json.dumps(metrics,indent=2,allow_nan=False),encoding='utf8')
    print(json.dumps({k:v for k,v in metrics.items() if k not in ['attempts','destruction']}),flush=True)

if __name__=='__main__':main()
