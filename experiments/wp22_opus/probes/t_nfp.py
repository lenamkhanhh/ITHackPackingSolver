from common import *
import time, numpy as np, pyclipper
from shapely import affinity
fid,data,L,W,pieces=load(dev_files()[0])
ps=sorted(pieces.values(), key=lambda p:-p.area)[:3]
for tol in (0,0.3,1.0):
    A=Polygon(ps[0].vertices); B=Polygon(ps[1].vertices)
    if tol: A=A.simplify(tol); B=B.simplify(tol)
    print(tol,len(A.exterior.coords),len(B.exterior.coords))
    S=100
    a=[(int(x*S),int(y*S)) for x,y in A.exterior.coords[:-1]]
    t0=time.time()
    for d in range(20):
        Bd=affinity.rotate(B,d*3,origin=(0,0))
        b=[(int(-x*S),int(-y*S)) for x,y in Bd.exterior.coords[:-1]]
        r=pyclipper.MinkowskiSum(a,b,True)
        pc=pyclipper.Pyclipper(); pc.AddPaths(r,pyclipper.PT_SUBJECT,True)
        u=pc.Execute(pyclipper.CT_UNION,pyclipper.PFT_NONZERO,pyclipper.PFT_NONZERO)
    print((time.time()-t0)/20*1000,"ms", len(r), len(u), [len(x) for x in u][:4])
