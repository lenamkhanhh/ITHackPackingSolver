"""Safety contracts for warm-start geometry, incumbent retention and paired plans."""
import importlib
import json
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))

def module():
    return importlib.import_module('warm')

def fixture():
    return {'L':30,'W':20,'pieces':[{'id':'p','quantity':1,'vertices':[[2,3],[6,3],[6,5],[2,5]]}]}

def test_certificate_roundtrip_preserves_rotation_translation_and_kit():
    w=module();data=fixture()
    points=w.native.core.transform(data['pieces'][0]['vertices'],37.5,[10,1]).tolist()
    out={'placements':[{'piece_id':'p','set_id':0,'vertices':points}]}
    assert w.native.judge(data,out)['valid']
    cert=w.encode(data,out)
    assert cert['bins'][0]['items'][0]['angle']==pytest.approx(37.5)
    restored=w.native.decode(data,cert)
    assert w.native.judge(data,restored)['n']==1

def test_invalid_initial_solution_is_rejected():
    w=module();data=fixture()
    out={'placements':[{'piece_id':'p','set_id':0,'vertices':[[0,0],[40,0],[40,1],[0,1]]}]}
    with pytest.raises(ValueError,match='invalid'):
        w.encode(data,out)

def test_empty_certificate_is_allowed():
    assert module().encode(fixture(),{'placements':[]})=={'bins':[]}

def test_continuous_and_warm_keep_incumbent_on_native_error(tmp_path,monkeypatch):
    w=module();data=fixture()
    def broken(*args,**kwargs):raise RuntimeError('synthetic native failure')
    monkeypatch.setattr(w,'invoke',broken)
    for mode in ('continuous_prior','continuous_upper','ladder_cold','ladder_warm'):
        out,meta=w.solve(data,mode,120,42,tmp_path/mode)
        assert w.native.judge(data,out)['valid']
        assert meta['n']==meta['baseline_n']

def test_warm_certificate_only_from_same_run(tmp_path,monkeypatch):
    w=module();seen=[];data=fixture()
    def fake(data,n,seconds,seed,folder,engine,initial=None):
        if initial is not None:
            seen.append(json.loads(Path(initial).read_text()))
        return {'output':{'placements':[]},'native_timeout':False}
    monkeypatch.setattr(w,'invoke',fake)
    result,meta=w.solve(data,'ladder_warm',15,17,tmp_path)
    assert seen and all('bins' in item for item in seen)
    assert meta['n']==w.native.judge(data,result)['n']

def test_cold_control_never_passes_initial_layout(tmp_path,monkeypatch):
    w=module();seen=[]
    def fake(data,n,seconds,seed,folder,engine,initial=None):
        seen.append(initial);return {'output':{'placements':[]}}
    monkeypatch.setattr(w,'invoke',fake)
    w.solve(fixture(),'ladder_cold',15,17,tmp_path)
    assert seen and all(s is None for s in seen)

def test_unknown_mode_is_rejected(tmp_path):
    with pytest.raises(ValueError,match='mode'):
        module().solve(fixture(),'unknown',120,42,tmp_path)
