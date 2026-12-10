import copy
import json
import math
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_PS_WARM_20261210'))
import warm
import destroy as d

def instance():
    return {'L':50,'W':20,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[4,0],[4,4],[0,4]]}]}

def layout():
    return {'placements':[{'piece_id':'p','set_id':i,'vertices':[[5*i,0],[5*i+4,0],[5*i+4,4],[5*i,4]]} for i in range(8)]}

def test_warm_is_exact_certificate_and_does_not_mutate_input():
    data=instance();out=layout();saved=copy.deepcopy(out)
    cert,info=d.partial_initial(data,out,'warm',42)
    assert cert==warm.encode(data,out) and info['removed']==[] and out==saved

def test_random_is_reproducible_and_only_removes_same_run_items():
    data=instance();out=layout();original=warm.encode(data,out)['bins'][0]['items']
    cert,a=d.partial_initial(data,out,'random',42)
    again,b=d.partial_initial(data,out,'random',42)
    assert cert==again and a['removed']==b['removed']
    assert 0<len(a['removed'])<len(original)
    assert cert['bins'][0]['items']==[v for i,v in enumerate(original) if i not in a['removed']]

def test_geometry_selects_bounded_subset_and_reports_real_search():
    data=instance();out=layout()
    cert,info=d.partial_initial(data,out,'geometry',42)
    assert len(info['removed'])==len(d.partial_initial(data,out,'random',42)[1]['removed'])
    assert info['poses_tested']>0 and info['target_piece_id']=='p'
    assert len(cert['bins'][0]['items'])+len(info['removed'])==8
    assert all(math.isfinite(v) for v in info['pose'])
    assert warm.native.judge(data,out)['n']==8

def test_empty_and_invalid_outputs():
    cert,_=d.partial_initial(instance(),{'placements':[]},'geometry',42)
    assert cert=={'bins':[]}
    bad=layout();bad['placements'][0]['vertices'][0][0]=100
    with pytest.raises(ValueError):d.partial_initial(instance(),bad,'geometry',42)
    with pytest.raises(ValueError):d.partial_initial(instance(),layout(),'bogus',42)

def test_circles_and_nonaxis_rotations_are_preserved():
    data={'L':50,'W':50,'pieces':[{'id':'c','quantity':1,'radius':2}]}
    out={'placements':[{'set_id':i,'piece_id':'c','center':[3+5*i,3]} for i in range(5)]}
    cert,info=d.partial_initial(data,out,'geometry',42)
    assert info['poses_tested']>0 and all(v['mirror'] is False for v in cert['bins'][0]['items'])
    data=instance();out={'placements':[{'piece_id':'p','set_id':0,'vertices':warm.native.core.transform(data['pieces'][0]['vertices'],37.5,[10,5]).tolist()}]}
    cert,_=d.partial_initial(data,out,'warm',42)
    assert cert['bins'][0]['items'][0]['angle']==pytest.approx(37.5)

def test_native_failure_keeps_valid_incumbent_and_restores_callback(tmp_path,monkeypatch):
    original=warm.encode
    def broken(*args,**kwargs):raise RuntimeError('synthetic native failure')
    monkeypatch.setattr(warm,'invoke',broken)
    for mode in ['random','geometry']:
        out,metrics=d.solve(instance(),mode,20,42,tmp_path/mode)
        assert warm.native.judge(instance(),out)['valid']
        assert metrics['n']==metrics['baseline_n'] and warm.encode is original

def test_real_native_partial_layout_reaches_pinned_engine(tmp_path):
    data=instance();out=layout();cert,info=d.partial_initial(data,out,'geometry',42)
    initial=tmp_path/'initial.json';initial.write_text(json.dumps(cert))
    result=warm.invoke(data,9,3,123,tmp_path/'native','local',initial)
    assert result['diagnostics']['initial_items']==8-len(info['removed'])
    assert warm.native.judge(data,result['output'])['n']==9

def test_reference_delegation_and_unknown_mode(tmp_path,monkeypatch):
    seen=[]
    def fake(data,mode,budget,seed,workdir):
        seen.append((mode,budget,seed));return {'placements':[]},{'valid':True,'n':0}
    monkeypatch.setattr(warm,'solve',fake)
    for mode in ['current','warm']:d.solve(instance(),mode,60,42,tmp_path/mode)
    assert seen==[('current',60,42),('ladder_warm',60,42)]
    with pytest.raises(ValueError):d.solve(instance(),'bogus',20,42,tmp_path/'bad')

def test_successful_repair_is_checked_by_original_controller(tmp_path,monkeypatch):
    data=instance();out,_=warm.native.core.baseline(data)
    def fake(*args,**kwargs):return {'output':out,'native_timeout':False}
    monkeypatch.setattr(warm,'invoke',fake)
    result,metrics=d.solve(data,'geometry',15,42,tmp_path)
    assert metrics['destruction'] and warm.native.judge(data,result)['valid']
