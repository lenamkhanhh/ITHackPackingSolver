import copy
import math
import pytest
import screen_selector as s

METHODS=['current','continuous_prior','ladder_cold','ladder_warm']

def rows():
    return [dict(case_id=f'case_{i}',seed=seed,method=method,accepted=True,n=2,
                 WA=float(100+i+(method!='current')*10),wall_seconds=110,
                 budget_seconds=120,execution_status='OK',input_sha256=str(i))
            for i in range(2) for seed in [42,314159,271828] for method in METHODS]

def data():
    return dict(L=100,W=50,pieces=[dict(id='a',quantity=2,vertices=[[0,0],[4,0],[4,2],[0,2]]),
                                  dict(id='b',quantity=1,radius=1)])

def test_case_is_the_unit_not_seed():
    ids,y=s.labels(rows())
    assert ids==['case_0','case_1'] and y.shape==(2,4)
    assert y[0].tolist()==[100.,110.,110.,110.]

def test_reject_duplicate_missing_and_input_drift():
    good=rows()
    for bad in [good+[good[0]],good[:-1]]:
        with pytest.raises(ValueError):s.labels(bad)
    bad=copy.deepcopy(good);bad[1]['input_sha256']='changed'
    with pytest.raises(ValueError):s.labels(bad)

def test_timeout_must_not_be_salvaged():
    bad=rows();bad[0]['wall_seconds']=121
    with pytest.raises(ValueError):s.labels(bad)
    bad=rows();bad[0].update(accepted=False,execution_status='TIMEOUT',n=0,WA=9_000_000.)
    _,y=s.labels(bad);assert y[0,0]>3_000_000
    bad[0]['WA']=100
    with pytest.raises(ValueError):s.labels(bad)

def test_choose_uses_predictions_only_and_prefers_current_on_ties():
    assert s.choose([0,0,1,2],0)==0
    assert s.choose([0,-.005,1,2],.01)==0
    assert s.choose([0,-.02,1,2],.01)==1
    with pytest.raises(ValueError):s.choose([0,float('nan'),1,2],0)

def test_features_ignore_piece_order_and_ids_and_use_quantities():
    a=data();b=copy.deepcopy(a);b['pieces'].reverse()
    for p in b['pieces']:p['id']='renamed'
    x=s.features(a);assert len(x)>=8 and all(math.isfinite(z) for z in x)
    assert x==pytest.approx(s.features(b))
    b['pieces'][0]['quantity']+=1
    assert x!=s.features(b)

def test_feature_rejects_bad_geometry_and_sheet():
    a=data();a['L']=0
    with pytest.raises(ValueError):s.features(a)
    a=data();a['pieces'][0]['vertices']=[[0,0],[1,1],[2,2]]
    with pytest.raises(ValueError):s.features(a)
