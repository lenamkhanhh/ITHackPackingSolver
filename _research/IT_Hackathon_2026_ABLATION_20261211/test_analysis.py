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
