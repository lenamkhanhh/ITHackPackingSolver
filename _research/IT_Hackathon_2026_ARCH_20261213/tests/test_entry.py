import copy
import importlib
from pathlib import Path
import pytest
import subprocess
import sys
from test_safety import fixture

def test_fresh_process_can_resolve_current_controller_after_entry_import():
    root=Path(__file__).resolve().parents[1]
    result=subprocess.run([sys.executable,'-c',
        "import solver_v2; import solver; assert 'PS_DEEP' in solver.__file__"],
        cwd=root,capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr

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

def test_margin_failure_uses_captured_safe_baseline(tmp_path,monkeypatch):
    v=importlib.import_module('solver_v2');data,safe=fixture();_,unsafe=fixture(1.)
    monkeypatch.setattr(v.warm.native.core,'baseline',lambda data:(copy.deepcopy(safe),{'n':2}))
    def engine(data,*args):
        v.warm.native.core.baseline(data)
        return copy.deepcopy(unsafe),{'n':2,'attempts':[]}
    monkeypatch.setattr(v.warm,'solve',engine)
    output,meta=v.solve(data,'gap101',workdir=tmp_path)
    assert meta['margin_fallback_used'] and meta['margin']['margin_ok'] and meta['n']==2
    assert v.warm.native.judge(data,output)['valid']

def test_cli_serializes_checked_result_and_forwards_arguments(tmp_path,monkeypatch):
    import json,sys
    v=importlib.import_module('solver_v2');data,out=fixture();calls=[]
    source=tmp_path/'input.json';dest=tmp_path/'output.json';source.write_text(json.dumps(data),encoding='utf-8-sig')
    def fake(*args):calls.append(args);return out,{'n':2,'attempts':[]}
    monkeypatch.setattr(v,'solve',fake)
    monkeypatch.setattr(sys,'argv',['solver_v2.py','--input',str(source),'--output',str(dest),'--profile','gap101','--budget','105','--seed','7','--threads','3'])
    v.main()
    assert json.loads(dest.read_text())==out and json.loads(dest.with_suffix('.metrics.json').read_text())['n']==2
    assert calls[0][1:4]==('gap101',105.,7)
