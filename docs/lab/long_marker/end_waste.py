"""Fabric-weighted share of the order's fabric lying outside the pieces' front/back profiles at the marker ends."""
import sys,json,glob,os
sys.path[:0]=['.','docs/lab/long_marker']
import numpy as np
from joint import shadow
d=sys.argv[1];rows=[]
for f in sorted(glob.glob(d+'/*.out.json')):
    _,case,mode,s=os.path.basename(f)[:-9].split('__');doc=json.load(open(f));W=json.load(open(f'finals_data/{case}.json'))['W']
    M={};
    for q in doc['placements']:M.setdefault(q.get('marker_id',q.get('marker')),[]).append(np.array(q['vertices'],float))
    F=E=A=N=0
    for m in doc['markers']:
        P=M[m.get('id',m.get('marker_id'))];h=sum(m.get('spreads') or m.get('plies') or [m.get('ply')]);L=max(p[:,0].max() for p in P)
        a=shadow(P,W,1);b=shadow(P,W,-1);w=((L-a.bounds[0])*W-a.area+b.bounds[2]*W-b.area)/W
        ar=sum(abs(np.dot(p[:,0],np.roll(p[:,1],-1))-np.dot(p[:,1],np.roll(p[:,0],-1)))/2 for p in P)
        F+=h*L;E+=h*w;A+=h*ar/W;N+=h*L*len(P)
    rows.append((case,mode,100*A/F,100*A/(F-E),E/F*100,N/F))
for r in rows:print('%-18s %-15s eta %.2f  without end waste %.2f  gain %.2f  pieces %d'%(r[0],r[1],r[2],r[3],r[3]-r[2],r[5]))
for m in ('one_way','bundle_one_way','free_180',''):
    g=np.array([r[3]-r[2] for r in rows if m in r[1] and (m!='one_way' or r[1]==m)]);print(m or 'all',len(g),'mean %.2f se %.2f max %.2f'%(g.mean(),g.std(ddof=1)/len(g)**.5,g.max()))
