"""Exploratory solvers. Every accepted result has exact inventory and independent margin."""
import copy
from collections import Counter
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import sys
import time

sys.path[:0]=[str(Path.cwd()/"vinh"),str(Path.cwd()/"checker"),str(Path.cwd()/"solver")]
import numpy as np
import spyrrow
from shapely import Polygon, STRtree
from shapely.affinity import rotate, translate
from scipy.optimize import milp, Bounds, LinearConstraint
from algorithms.sparrow_layout import _strip_instance, export_sparrow, right_edge
from algorithms import tile_layout as tl
from validate_layout import read_problem
from checker import parse_instance, check
from safety import margin_audit
from events import Events

GAP=1.022

class Search:
    def __init__(self,data,output,events,seconds,seed):
        self.data=data
        self.output=Path(output)
        self.ev=Events(events)
        self.start=time.monotonic()
        self.end=self.start+seconds-15
        self.L,self.W,self.pieces=read_problem(data)
        self.inst=parse_instance(data)
        self.seed=seed
        self.best=0
        self.ev.emit("run","start",seed=seed,budget=seconds,cpus=sorted(os.sched_getaffinity(0)))
        self.output.write_text('{"placements":[]}')

    def keep(self,doc,stage):
        if time.monotonic()>self.end:
            return
        report=check(self.inst,doc)
        if not report["valid"] or report["n"]<=self.best:
            return
        margin=margin_audit(self.data,doc)
        # safety.py returns its own full verdict.
        ok=margin["margin_ok"]
        if not ok:
            self.ev.emit(stage,"margin_reject",audit=margin)
            return
        self.best=report["n"]
        tmp=self.output.with_suffix(".new")
        tmp.write_text(json.dumps(doc,allow_nan=False))
        tmp.replace(self.output)
        self.ev.emit(stage,"incumbent",n=self.best,utilization=report["utilization"],audit=margin)

    def strip(self,inventory,seconds,tag):
        remaining=self.end-time.monotonic()
        if remaining<3:return None
        inst=_strip_instance(inventory,1,self.W-.03+2*GAP,{i:None for i in inventory})
        self.seed+=1
        self.ev.emit(tag,"start",pieces=sum(p.quantity for p in inventory.values()),seed=self.seed,
                     seconds=min(seconds,remaining-1),rotations="continuous")
        result=inst.solve(spyrrow.StripPackingConfig(
            total_computation_time=max(1,int(min(seconds,remaining-1))),
            min_items_separation=GAP,num_workers=3,seed=self.seed,early_termination=False))
        doc=export_sparrow(result.placed_items,self.pieces)
        extent=max((right_edge(p,self.pieces) for p in doc["placements"]),default=0)
        self.ev.emit(tag,"finish",extent=extent,items=len(doc["placements"]))
        return doc,extent

    def baseline(self):
        # Cheap complete-set shelf, all pieces use exact input orientation.
        x=y=row=0.
        placements=[]
        for n in range(1,10000):
            trial=copy.deepcopy(placements)
            xx,yy,rr=x,y,row
            for pid,p in self.pieces.items():
                if time.monotonic()>self.end:return
                shape=Polygon(p.vertices)
                a,b,c,d=shape.bounds
                for _ in range(p.quantity):
                    if xx+c-a>self.L:xx=0;yy+=rr+GAP;rr=0
                    if c-a>self.L or yy+d-b>self.W:return
                    trial.append(dict(piece_id=pid,set_id=n,vertices=[[u+xx-a,v+yy-b] for u,v in p.vertices]))
                    xx+=c-a+GAP;rr=max(rr,d-b)
            placements=trial;x,y,row=xx,yy,rr
            self.keep({"placements":placements},"shelf")

    def guest_fill(self,doc,small,target):
        placed=copy.deepcopy(doc["placements"])
        objects=[Polygon(p["vertices"]) for p in placed]
        for pid,p in sorted(small.items(),key=lambda kv:-kv[1].area):
            for _ in range(target*p.quantity):
                found=None
                tree=STRtree(objects) if objects else None
                # Contact candidates combined with a coarse-to-fine lattice.
                anchors=[(0.,0.)]
                for g in objects:
                    a,b,c,d=g.bounds
                    anchors.extend([(c+GAP,b),(a,d+GAP)])
                anchors+= [(float(x),float(y)) for y in np.arange(0,self.W,35)
                           for x in np.arange(0,self.L,35)]
                for angle in (0,180,90,270,45,135,225,315):
                    raw=rotate(Polygon(p.vertices),angle,origin=(0,0))
                    a,b,c,d=raw.bounds
                    for x,y in anchors:
                        if time.monotonic()>self.end-2:return None
                        if x+c-a>self.L or y+d-b>self.W:continue
                        g=translate(raw,x-a,y-b)
                        indices=tree.query(g.buffer(GAP)) if tree is not None else []
                        if all(g.distance(objects[int(i)])>=GAP for i in indices):
                            found=g;break
                    if found is not None:break
                if found is None:
                    self.ev.emit("guests","blocked",piece_id=pid,target=target,placed=len(placed))
                    return None
                objects.append(found)
                placed.append(dict(piece_id=pid,set_id=1,vertices=list(map(list,found.exterior.coords[:-1]))))
        return self.relabel({"placements":placed})

    def relabel(self,doc):
        counts=Counter()
        for p in doc["placements"]:
            pid=p["piece_id"]
            p["set_id"]=counts[pid]//self.pieces[pid].quantity+1
            counts[pid]+=1
        return doc

    def coarse(self):
        kit=sum(p.area*p.quantity for p in self.pieces.values())
        small={i:p for i,p in self.pieces.items() if p.area<.025*kit and
               max(Polygon(p.vertices).bounds[2]-Polygon(p.vertices).bounds[0],
                   Polygon(p.vertices).bounds[3]-Polygon(p.vertices).bounds[1])<self.W*.35}
        large={i:p for i,p in self.pieces.items() if i not in small}
        self.ev.emit("split","inventory",large=list(large),small=list(small))
        while time.monotonic()<self.end-5:
            n=self.best+1
            inventory={i:replace(p,quantity=p.quantity*n) for i,p in large.items()}
            result=self.strip(inventory,90,"skeleton")
            if not result:break
            doc,extent=result
            if extent<=self.L:
                filled=self.guest_fill(doc,small,n)
                if filled:self.keep(filled,"coarse")

    def continuous(self):
        original=tl.aligned_orientations
        tl.aligned_orientations=lambda pieces:{i:None for i in pieces}
        original_solve=tl._solve_one
        def traced(problem,pieces,sets,seconds,seed,workers,tiles,slot):
            self.ev.emit("tile","start",sets=sets,seconds=seconds,seed=seed,workers=workers)
            original_solve(problem,pieces,sets,seconds,seed,workers,tiles,slot)
            tile=tiles[slot]
            if tile:self.ev.emit("tile","finish",sets=sets,extent=tile.extent)
        tl._solve_one=traced
        try:
            tl.search_tiles(self.data,time.perf_counter()+max(0,self.end-time.monotonic()),
                            lambda pair:self.keep(pair[0],"tile"),workers=3)
        finally:
            tl.aligned_orientations=original

    def columns(self):
        ids=list(self.pieces)
        columns=[]
        turns=0
        while time.monotonic()<self.end-8:
            pid=ids[turns%len(ids)]
            p=self.pieces[pid]
            qty=p.quantity*(1+turns//len(ids)%4)
            result=self.strip({pid:replace(p,quantity=qty)},12,"column")
            turns+=1
            if not result:break
            doc,length=result
            counts=[qty if i==pid else 0 for i in ids]
            columns.append((doc,length+GAP,counts))
            n=self.best+1
            matrix=np.asarray([c[2] for c in columns],float).T
            target=np.asarray([self.pieces[i].quantity*n for i in ids],float)
            t=time.monotonic()
            r=milp(np.asarray([c[1] for c in columns]),integrality=np.ones(len(columns)),
                   bounds=Bounds(0,np.inf),constraints=LinearConstraint(matrix,target,target),
                   options={"time_limit":min(2,max(.01,self.end-t))})
            self.ev.emit("milp","finish",status=r.status,columns=len(columns),target=n,
                         elapsed=time.monotonic()-t)
            if r.x is None:continue
            counts=np.rint(r.x).astype(int)
            if not np.array_equal(matrix@counts,target):continue
            if sum(c[1]*k for c,k in zip(columns,counts))-GAP>self.L:continue
            output=[];offset=0.
            for (doc,length,_),qty in zip(columns,counts):
                for _ in range(qty):
                    for placement in copy.deepcopy(doc["placements"]):
                        placement["vertices"]=[[x+offset,y] for x,y in placement["vertices"]]
                        output.append(placement)
                    offset+=length
            self.keep(self.relabel({"placements":output}),"columns")

    def periodic(self):
        # True replicated-cell XY-angle optimization, using the archived native kernel.
        import types
        import gf_free
        import analytic
        from algorithms.tile_layout import _placed_in_layout
        host=types.SimpleNamespace(sb=types.SimpleNamespace(core=types.SimpleNamespace(
            shape_polygon=lambda p:p["vertices"])))
        sys.modules["pj_host"]=host
        ids=list(self.pieces)
        while time.monotonic()<self.end-5:
            n=self.best+1
            inventory={i:replace(p,quantity=p.quantity*n) for i,p in self.pieces.items()}
            result=self.strip(inventory,min(30,max(1,(self.end-time.monotonic())*.3)),"periodic_seed")
            if not result:break
            doc,extent=result
            if extent<=self.L:self.keep(self.relabel(doc),"periodic_seed")
            # Fit a proper rigid transform against exact input vertices.
            from scipy.linalg import orthogonal_procrustes
            placed=[]
            for v in doc["placements"]:
                i=ids.index(v["piece_id"]);p=self.data["pieces"][i]
                a=np.asarray(p["vertices"]);b=np.asarray(v["vertices"])
                rotation,_=orthogonal_procrustes(a-a.mean(0),b-b.mean(0))
                angle=math.degrees(math.atan2(rotation[0,1],rotation[0,0]))
                translation=(b.mean(0)-a.mean(0)@rotation).tolist()
                placed.append(dict(item_id=i,transformation=dict(rotation=angle,translation=translation)))
            diag={}
            candidate=gf_free.improve(self.data,placed,n,[],time.perf_counter()+
                                      min(90,self.end-time.monotonic()-2),self.seed,diag)
            def finite(value):
                if isinstance(value,float) and not math.isfinite(value):return None
                if isinstance(value,dict):return {k:finite(v) for k,v in value.items()}
                if isinstance(value,list):return [finite(v) for v in value]
                return value
            self.ev.emit("periodic","finish",detail=finite(diag))
            if candidate:
                output=[]
                for v in candidate:
                    i=v["item_id"];p=self.data["pieces"][i]
                    g=translate(rotate(Polygon(p["vertices"]),v["transformation"]["rotation"],
                                       origin=(0,0)),*v["transformation"]["translation"])
                    output.append(dict(piece_id=ids[i],set_id=1,
                                       vertices=list(map(list,g.exterior.coords[:-1]))))
                self.keep(self.relabel({"placements":output}),"periodic")

if __name__=="__main__":
    method,inp,out,events,budget,seed=sys.argv[1:]
    search=Search(json.loads(Path(inp).read_bytes()),out,events,float(budget),int(seed))
    search.baseline()
    getattr(search,method)()
    search.ev.emit("run","finish",n=search.best)
    search.ev.close()
