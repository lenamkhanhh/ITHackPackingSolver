import copy
import importlib
import pytest

def fixture():
    plan={'primary_case':'x','control_cases':['z'],'primary_seeds':[42,7,19,73],
          'control_seeds':[42],'methods':['warm','random','matched_random','geometry'],
          'analysis':{'bootstrap_seed':20261211,'bootstrap_draws':10000,
          'primary_contrasts':[['geometry','matched_random'],['matched_random','random'],['matched_random','warm'],['geometry','warm']]}}
    rows=[]
    for case,seeds in [('x',plan['primary_seeds']),('z',plan['control_seeds'])]:
        for seed in seeds:
            for i,m in enumerate(plan['methods']):
                rows.append(dict(case_id=case,seed=seed,method=m,n=10+i,WA=100.-i,accepted=True,execution_status='OK',wall_seconds=100.))
    return rows,plan

def test_paired_bootstrap_constant_delta_and_joint_telescoping():
    a=importlib.import_module('analysis');rows,plan=fixture();s=a.summarize(rows,plan)
    assert s['runs']==s['accepted']==20
    contrast=s['primary_contrasts']['geometry_minus_matched_random']
    assert contrast['mean_kit_delta']==1 and contrast['seed_bootstrap_95_ci']==[1.,1.]
    assert (contrast['wins'],contrast['ties'],contrast['losses'])==(4,0,0)
    assert s['primary_methods']['matched_random']['counts']==[12]*4
    assert s['controls']['counts']['z']['geometry']==[13]
    assert a.summarize(list(reversed(rows)),plan)==s

def test_missing_duplicate_failure_scores_and_zero_wa_denominator():
    a=importlib.import_module('analysis');rows,plan=fixture()
    for bad in [rows[:-1],rows+[rows[0]],rows[:-1]+[rows[0]]]:
        with pytest.raises(ValueError):a.summarize(bad,plan)
    rows=copy.deepcopy(rows)
    for r in rows:
        r['WA']=0.
        if r['case_id']=='x' and r['seed']==42 and r['method']=='matched_random':
            r.update(n=0,accepted=False,execution_status='TIMEOUT',WA=100.)
    s=a.summarize(rows,plan)
    assert s['accepted']==19 and s['execution_statuses']['TIMEOUT']==1
    assert s['primary_methods']['matched_random']['counts']==[0,12,12,12]
    assert s['primary_contrasts']['geometry_minus_warm']['WA_change_percent'] is None
