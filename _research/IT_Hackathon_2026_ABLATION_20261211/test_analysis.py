import copy
import json
from pathlib import Path
import pytest
import bench
import analysis as a

def fixture():
    plan=json.loads((Path(__file__).parent/'DATA_PLAN.json').read_text());rows=[]
    for t in bench.make_schedule(plan,0,1):
        n=({'current':63,'cold':63,'warm':68,'random':67,'geometry':68}[t['method']] if t['case_id']=='needles' else 7)
        rows.append(dict(t,n=n,WA=9000000-n*115800,accepted=True,execution_status='OK',wall_seconds=110))
    return rows,plan

def test_telescoping_paired_contrasts_and_seed_intervals():
    rows,plan=fixture();s=a.summarize(rows,plan)
    assert s['runs']==108 and s['accepted']==108 and s['primary_seed_count']==12
    c=s['primary_contrasts']
    assert c['warm_minus_cold']['mean_kit_delta']==5
    assert c['random_minus_warm']['mean_kit_delta']==-1
    assert c['geometry_minus_random']['mean_kit_delta']==1
    assert c['cold_minus_current']['mean_kit_delta']==0
    assert c['geometry_minus_current']['mean_kit_delta']==5
    assert c['warm_minus_cold']['seed_bootstrap_95_ci']==[5,5]
    assert s['telescoping_sum']==5 and s['controls']['pairs_per_contrast']==12

def test_failed_runs_remain_zero_and_missing_duplicate_blocks_rejected():
    rows,plan=fixture();bad=copy.deepcopy(rows)
    chosen=next(r for r in bad if r['case_id']=='needles' and r['method']=='geometry')
    chosen.update(n=0,WA=9000000,accepted=False,execution_status='TIMEOUT')
    s=a.summarize(bad,plan)
    assert s['accepted']==107 and s['primary_contrasts']['geometry_minus_random']['losses']==1
    assert s['primary_contrasts']['geometry_minus_random']['wins']==11
    with pytest.raises(ValueError):a.summarize(rows[:-1],plan)
    with pytest.raises(ValueError):a.summarize(rows+[rows[0]],plan)

def test_equal_removal_counts_can_have_different_type_composition():
    data={'pieces':[{'id':'needle','quantity':2},{'id':'cross','quantity':1}]}
    def cert(n,c):return {'bins':[{'copies':1,'items':[{'id':0}]*n+[{'id':1}]*c}]}
    spatial=a.removed_types(data,3,cert(4,3));uniform=a.removed_types(data,3,cert(5,2))
    assert spatial=={'needle':2,'cross':0} and uniform=={'needle':1,'cross':1}
    assert sum(spatial.values())==sum(uniform.values())==2
    assert a.removed_types(data,3,cert(6,3))=={'needle':0,'cross':0}
    assert a.removed_types(data,0,{'bins':[]})=={'needle':0,'cross':0}
    for bad in [cert(7,3),{'bins':[{'copies':1,'items':[{'id':99}]}]}, {'bins':[{'copies':2,'items':[]}]}]:
        with pytest.raises(ValueError):a.removed_types(data,3,bad)
    for n in [-1,1.5]:
        with pytest.raises(ValueError):a.removed_types(data,n,cert(0,0))
