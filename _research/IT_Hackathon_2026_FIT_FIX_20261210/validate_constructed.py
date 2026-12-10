"""Supplementary geometry-derived layouts, not added to the frozen benchmark."""
import importlib.util
import itertools
import json
from pathlib import Path
import sys

import psutil

ROOT=Path(__file__).parent.resolve()
JUDGE=ROOT.parent/"IT_Hackathon_2026_CHECKER_20261210"
sys.path.insert(0,str(JUDGE))
from checker import check
from pipeline import baseline


def main():
    cpus=psutil.Process().cpu_affinity()
    if len(cpus)>3:psutil.Process().cpu_affinity(cpus[3:])
    spec=importlib.util.spec_from_file_location("reference_pipeline",ROOT.parent/"IT_Hackathon_2026_E2E_20261210/pipeline.py")
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    rows=[]
    for kind, dimensions in [("circle",[1,2,3]),("rectangle",[(2,3),(3,5),(4,4)])]:
        for dims,cols,nrows in itertools.product(dimensions,[1,2,4],[1,2,3]):
            if kind=="circle":
                w=h=2*dims;piece={"id":"p","quantity":1,"radius":dims}
            else:
                w,h=dims;piece={"id":"p","quantity":1,"vertices":[[0,0],[w,0],[w,h],[0,h]]}
            data={"L":cols*w+(cols-1),"W":nrows*h+(nrows-1),"pieces":[piece]}
            witness=[]
            for k,(x,y) in enumerate(itertools.product(range(cols),range(nrows))):
                placement={"set_id":k+1,"piece_id":"p"}
                if kind=="circle":placement["center"]=[x*(w+1)+dims,y*(h+1)+dims]
                else:placement["vertices"]=[[a+x*(w+1),b+y*(h+1)] for a,b in piece["vertices"]]
                witness.append(placement)
            assert check(data,{"placements":witness})["valid"]
            newout,_=baseline(data);oldout,_=old.baseline(data)
            newverdict,oldverdict=check(data,newout),check(data,oldout)
            target=cols*nrows
            assert newverdict["valid"] and newverdict["n"]>=target
            rows.append({"kind":kind,"dimensions":dims,"columns":cols,"rows":nrows,"sheet":[data["L"],data["W"]],
                "constructive_lower_bound":target,"before":oldverdict["n"],"after":newverdict["n"],
                "after_valid":newverdict["valid"],"before_meets_lower_bound":oldverdict["n"]>=target})
    result={"status":"PASS","cases":len(rows),"before_meets_constructed_lower_bound":sum(r['before_meets_lower_bound'] for r in rows),
        "after_meets_constructed_lower_bound":len(rows),"note":"Feasible lower bounds from explicit grids, not general optimum certificates; outside frozen benchmark", "results":rows}
    (ROOT/"artifacts/constructed_layouts.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print({k:v for k,v in result.items() if k!='results'})


if __name__=="__main__":main()
