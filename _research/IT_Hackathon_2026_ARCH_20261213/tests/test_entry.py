import copy
import importlib
from pathlib import Path
import pytest
from test_safety import fixture

def test_gap_profiles_keep_reference_controller_angle_set_and_budget(tmp_path,monkeypatch):
    v=importlib.import_module('solver_v2');data,out=fixture();calls=[];original=v.warm.native.build_instance
    def engine(data,mode,budget,seed,workdir):
        instance=v.warm.native.build_instance(data,3,'feasibility')
        calls.append((mode,budget,seed,instance['parameters']['item_item_minimum_spacing']))
        assert [x['start'] for x in instance['item_types'][0]['allowed_rotations']]==[0.,180.]
        return copy.deepcopy(out),{'n':2,'attempts':[]}
    monkeypatch.setattr(v.warm,'solve',engine)
    for profile,gap,seconds in [('reference120',1.,120),('reference105',1.,100),('gap1005',1.005,100),('gap101',1.01,100),('gap102',1.02,100)]:
        result,meta=v.solve(data,profile,seed=42,workdir=tmp_path/profile)
        assert v.warm.native.judge(data,result)['valid']
        assert calls[-1]==('current',seconds,42,gap)
        assert v.warm.native.build_instance is original
        assert meta['architecture_stage']=='G_ONLY' and not meta['default_promoted']

def test_entry_restores_rotation_and_spacing_after_engine_failure(tmp_path,monkeypatch):
    v=importlib.import_module('solver_v2');data,_=fixture();original=v.warm.native.build_instance;baseline=v.warm.native.core.baseline
    def broken(*args,**kwargs):raise RuntimeError('fixture engine failure')
    monkeypatch.setattr(v.warm,'solve',broken)
    with pytest.raises(RuntimeError):v.solve(data,'gap101',seed=42,workdir=tmp_path)
    assert v.warm.native.build_instance is original and v.warm.native.core.baseline is baseline
    assert v.warm.native.core.GAP==1.
