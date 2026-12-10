"""Geometry-directed partial initializations; strict checker and engine unchanged.

All retained pieces remain movable during native repair. This is a perturbation
of the initial solution, not a fixed-item neighborhood or a new geometry engine.
"""
import argparse
import copy
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from shapely.geometry import Polygon, Point
from shapely import affinity
from shapely.strtree import STRtree

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_PS_WARM_20261210'))
import warm
ORIGINAL_ENCODE=warm.encode
MODES=('current','warm','random','geometry')

def shape(piece):
    return Point(0,0).buffer(piece['radius'],quad_segs=12) if 'radius' in piece else Polygon(piece['vertices'])

def partial_initial(data,output,policy,seed):
    start=time.perf_counter()
    if policy not in ('warm','random','geometry'):
        raise ValueError('unknown destruction policy')
    certificate=ORIGINAL_ENCODE(data,output)
    info=dict(policy=policy,removed=[],poses_tested=0,pose=None,target_piece_id=None)
    if not certificate['bins'] or policy=='warm':
        info['seconds']=time.perf_counter()-start
        return certificate,info
    items=certificate['bins'][0]['items'];count=len(items)
    k=max(1,min(40,math.ceil(.15*count)))
    rng=np.random.default_rng(seed)
    if policy=='random':
        removed=sorted(int(i) for i in rng.choice(count,size=k,replace=False))
    else:
        pieces={p['id']:p for p in data['pieces']}
        placed=[Point(p['center']).buffer(pieces[p['piece_id']]['radius'],quad_segs=12)
                if 'radius' in pieces[p['piece_id']] else Polygon(p['vertices']) for p in output['placements']]
        expanded=[p.buffer(.5,quad_segs=2) for p in placed]
        tree=STRtree(expanded)
        areas=np.array([p.area for p in placed])
        centers=np.array([[p.centroid.x,p.centroid.y] for p in placed])
        # The next complete kit needs every type again. Choose a difficult type
        # by area / convex fill; this is a fixed heuristic, not a learned label.
        hard=max(data['pieces'],key=lambda p:shape(p).convex_hull.area*p['quantity'])
        template=shape(hard);info['target_piece_id']=hard['id']
        best=None
        for angle in (0.,90.,180.,270.):
            rotated=affinity.rotate(template,angle,origin=(0,0))
            lo_x,lo_y,hi_x,hi_y=rotated.bounds;w,h=hi_x-lo_x,hi_y-lo_y
            if w>data['L'] or h>data['W']:
                continue
            rotated=affinity.translate(rotated,-lo_x,-lo_y)
            anchors=[(x,y) for x in (0.,(data['L']-w)/2,data['L']-w)
                     for y in (0.,(data['W']-h)/2,data['W']-h)]
            for index in rng.permutation(count)[:12]:
                a,b,c,d=placed[int(index)].bounds
                anchors += [(min(max(c+1,0),data['L']-w),min(max(b,0),data['W']-h)),
                            (min(max(a-w-1,0),data['L']-w),min(max(d-h,0),data['W']-h))]
            for x,y in anchors:
                candidate=affinity.translate(rotated,x,y);probe=candidate.buffer(.5,quad_segs=2)
                blockers=[int(i) for i in tree.query(probe) if probe.intersects(expanded[int(i)])]
                removed_area=float(areas[blockers].sum()) if blockers else 0.
                key=(max(0,len(blockers)-k),removed_area,len(blockers))
                info['poses_tested']+=1
                if best is None or key<best[0]:
                    best=(key,blockers,[float(x),float(y),angle],np.array([candidate.centroid.x,candidate.centroid.y]))
                # Bound Python geometry cost inside the solver wall budget.
                if time.perf_counter()-start>.75:
                    break
            if time.perf_counter()-start>.75:
                break
        if best is None:
            # No orientation fits the sheet: preserve deterministic same-count
            # control instead of constructing a bogus target geometry.
            removed=sorted(int(i) for i in rng.choice(count,size=k,replace=False))
            info['fallback']='no sampled orientation fits'
        else:
            _,blockers,info['pose'],center=best
            ranked=sorted(blockers,key=lambda i:(float(areas[i]),i))
            selected=ranked[:k]
            neighbors=sorted(range(count),key=lambda i:(float(np.sum((centers[i]-center)**2)),i))
            for i in neighbors:
                if len(selected)==k:break
                if i not in selected:selected.append(i)
            removed=sorted(selected)
            info['blocking_items']=blockers
            info['blocking_area']=best[0][1]
    certificate=copy.deepcopy(certificate)
    certificate['bins'][0]['items']=[v for i,v in enumerate(items) if i not in set(removed)]
    info.update(removed=removed,retained=count-len(removed),seconds=time.perf_counter()-start)
    return certificate,info

def solve(data,mode,budget=120,seed=42,workdir=None):
    if mode not in MODES:
        raise ValueError('unknown mode')
    if mode=='current':
        return warm.solve(data,'current',budget,seed,workdir)
    if mode=='warm':
        return warm.solve(data,'ladder_warm',budget,seed,workdir)
    events=[];old_encode=warm.encode
    def selected_initial(instance,incumbent):
        cert,diagnostic=partial_initial(instance,incumbent,mode,seed+1000000+len(events))
        events.append(diagnostic)
        return cert
    # Each method is a fresh subprocess. Override only the same-run initial
    # certificate hook; controller, native parameters and timing caps stay old.
    warm.encode=selected_initial
    try:
        output,metrics=warm.solve(data,'ladder_warm',budget,seed,workdir)
    finally:
        warm.encode=old_encode
    metrics.update(mode=mode,destruction=events,all_retained_items_movable=True)
    return output,metrics

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p.add_argument('--mode',required=True,choices=MODES);p.add_argument('--budget',type=float,default=120);p.add_argument('--seed',type=int,default=42)
    a=p.parse_args();dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    output,metrics=solve(json.loads(Path(a.input).read_text()),a.mode,a.budget,a.seed,dest.parent/'work')
    dest.write_text(json.dumps(output,allow_nan=False),encoding='utf8')
    dest.with_suffix('.metrics.json').write_text(json.dumps(metrics,indent=2,allow_nan=False),encoding='utf8')
    print(json.dumps({k:v for k,v in metrics.items() if k not in ('attempts','destruction')}),flush=True)

if __name__=='__main__':main()
