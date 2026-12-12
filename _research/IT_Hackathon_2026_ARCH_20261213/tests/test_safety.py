"""Small contracts; no native binary is launched by these tests."""
import copy
import importlib
import math
from types import SimpleNamespace
import pytest

def api():return importlib.import_module('safety')

def fixture(gap=1.01):
    data={'L':20,'W':10,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[2,0],[2,2],[0,2]]}]}
    output={'placements':[{'set_id':i,'piece_id':'p','vertices':[[x,0],[x+2,0],[x+2,2],[x,2]]} for i,x in enumerate([0,2+gap])]}
    return data,output

def test_construction_spacing_keeps_checker_and_restores_hooks():
    s=api();calls=[]
    core=SimpleNamespace(GAP=1.,SAFE_GAP=1.001)
    def baseline(data):calls.append(core.GAP);return {'placements':[]},{'n':0}
    core.baseline=baseline
    def build(*args):return {'parameters':{'item_item_minimum_spacing':1.,'item_bin_minimum_spacing':0},'item_types':[{'allowed_rotations':[{'start':180,'end':180,'mirror':False}]}]}
    native=SimpleNamespace(build_instance=build)
    with s.construction_gap(1.01,native,core) as trace:
        instance=native.build_instance({},1,'feasibility')
        assert instance['parameters']=={'item_item_minimum_spacing':1.01,'item_bin_minimum_spacing':0}
        assert instance['item_types'][0]['allowed_rotations'][0]['start']==180
        assert core.GAP==1. and core.SAFE_GAP==1.01
        core.baseline({});assert core.GAP==1.
        assert trace['build_gaps']==[1.01]
    assert calls==[1.01] and native.build_instance is build and core.baseline is baseline
    assert core.GAP==1. and core.SAFE_GAP==1.001
    with pytest.raises(RuntimeError):
        with s.construction_gap(1.02,native,core):raise RuntimeError('fixture')
    assert native.build_instance is build and core.baseline is baseline and core.SAFE_GAP==1.001
    for bad in [.9,float('nan'),float('inf')]:
        with pytest.raises(ValueError):
            with s.construction_gap(bad,native,core):pass

def test_margin_measures_above_one_mm_and_rejects_threshold_failure():
    s=api();data,out=fixture()
    report=s.margin_audit(data,out)
    assert report['checker_valid'] and report['margin_ok']
    assert report['minimum_gap_lower_bound_mm']==pytest.approx(1.01,abs=1e-9)
    data,out=fixture(1.00001);report=s.margin_audit(data,out)
    assert report['checker_valid'] and not report['margin_ok']
    data,out=fixture(.99);report=s.margin_audit(data,out)
    assert not report['checker_valid'] and not report['margin_ok']

def test_circle_gap_is_analytic_and_sparse_report_is_lower_bound():
    s=api();data={'L':20,'W':10,'pieces':[{'id':'c','quantity':1,'radius':1.}]}
    output={'placements':[{'set_id':i,'piece_id':'c','center':[x,1.]} for i,x in enumerate([1.,4.01])]}
    r=s.margin_audit(data,output);assert r['margin_ok'] and r['minimum_gap_lower_bound_mm']==pytest.approx(1.01)
    output['placements'][1]['center'][0]=10.
    r=s.margin_audit(data,output);assert r['margin_ok'] and r['minimum_gap_lower_bound_mm']==1.05

def test_micro_rotation_is_rigid_bounded_deterministic_and_nonmutating():
    s=api();data,out=fixture();before=copy.deepcopy(out)
    candidate,info=s.micro_jitter(data,out,seed=42)
    repeated,_=s.micro_jitter(data,out,seed=42)
    assert candidate==repeated and out==before and candidate!=out
    assert info['applied'] and info['changed_polygons']==2 and 0<info['max_abs_angle_rad']<=1e-6
    assert s.margin_audit(data,candidate)['margin_ok']
    assert [q['set_id'] for q in candidate['placements']]==[0,1]
    assert s.check(data,candidate)['n']==2

def test_micro_rotation_preserves_valid_incumbent_on_boundary_failure():
    s=api();data={'L':2,'W':2,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[2,0],[2,2],[0,2]]}]}
    out={'placements':[{'set_id':0,'piece_id':'p','vertices':data['pieces'][0]['vertices']}]}
    result,info=s.micro_jitter(data,out,seed=42)
    assert result==out and not info['applied'] and s.check(data,result)['valid']
    data,out=fixture(.99)
    with pytest.raises(ValueError):s.micro_jitter(data,out,seed=42)

def test_empty_and_circle_only_jitter_are_safe():
    s=api();data,out=fixture();out={'placements':[]}
    result,info=s.micro_jitter(data,out,seed=42)
    assert result==out and not info['applied'] and s.margin_audit(data,result)['margin_ok']
    data={'L':10,'W':10,'pieces':[{'id':'c','quantity':1,'radius':1.}]}
    out={'placements':[{'set_id':0,'piece_id':'c','center':[1.,1.]}]}
    result,info=s.micro_jitter(data,out,seed=42);assert result==out and not info['applied']

def test_odd_polygon_count_reports_only_nonzero_pose_changes():
    s=api();data,out=fixture()
    out['placements'].append({'set_id':2,'piece_id':'p','vertices':[[6.02,0],[8.02,0],[8.02,2],[6.02,2]]})
    result,info=s.micro_jitter(data,out,seed=42)
    assert info['applied'] and info['changed_polygons']==2
    assert s.check(data,result)['n']==3

def test_expired_jitter_deadline_keeps_checked_incumbent():
    s=api();data,out=fixture();result,info=s.micro_jitter(data,out,seed=42,deadline=0.)
    assert result==out and not info['applied']
    with pytest.raises(ValueError):s.margin_audit(data,out,required=.999)
