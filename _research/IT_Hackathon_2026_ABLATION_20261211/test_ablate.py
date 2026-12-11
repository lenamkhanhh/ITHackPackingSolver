import copy
import json
from pathlib import Path
import subprocess
import sys
import pytest
import ablate as a

def instance():
    return {'L':50,'W':20,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[4,0],[4,4],[0,4]]}]}

def test_all_four_share_local_engine_seeds_and_schedule(tmp_path,monkeypatch):
    data=instance();baseline,_=a.warm.native.core.baseline(data);all_calls={};original=a.warm.encode
    monkeypatch.setattr(a.warm.time,'perf_counter',lambda:0.)
    for mode in a.METHODS:
        calls=[]
        def invoke(data,n,seconds,seed,folder,engine,initial=None):
            certificate=json.loads(initial.read_text()) if initial else None
            calls.append((n,seconds,seed,engine,certificate))
            return {'output':baseline,'native_timeout':False}
        monkeypatch.setattr(a.warm,'invoke',invoke)
        out,metrics=a.solve(data,mode,120,123,tmp_path/mode)
        assert a.warm.encode is original and a.warm.native.judge(data,out)['valid']
        assert len(calls)==8 and [c[1] for c in calls]==[24,24,48,48,48,48,48,48]
        assert [c[2] for c in calls]==list(range(123,131)) and all(c[3]=='local' for c in calls)
        assert all((c[4] is None)==(mode=='cold') for c in calls)
        if mode=='warm':assert all(c[4]==original(data,baseline) for c in calls)
        if mode in ['random','geometry']:
            assert metrics['destruction'] and all(d['removed'] for d in metrics['destruction'])
        all_calls[mode]=[c[:4] for c in calls]
    assert all(v==all_calls['cold'] for v in all_calls.values())

def test_same_initial_kit_target_and_retained_count_controls(tmp_path,monkeypatch):
    data=instance();baseline,_=a.warm.native.core.baseline(data);saved=copy.deepcopy(baseline);counts={}
    def fail(data,n,seconds,seed,folder,engine,initial=None):
        if not counts.get(mode):counts[mode]=(n,seconds,len(json.loads(initial.read_text())['bins'][0]['items']) if initial else 0)
        raise RuntimeError('intentional native error')
    monkeypatch.setattr(a.warm,'invoke',fail)
    for mode in a.METHODS:
        out,metrics=a.solve(data,mode,120,42,tmp_path/mode)
        assert out==saved and all('error' in e for e in metrics['attempts'])
    assert len({v[:2] for v in counts.values()})==1
    assert counts['cold'][2]==0 and counts['warm'][2]>counts['random'][2]==counts['geometry'][2]>0

def test_bad_mode_and_reference_delegate(tmp_path,monkeypatch):
    with pytest.raises(ValueError):a.solve(instance(),'invalid',120,42,tmp_path/'invalid')
    seen=[]
    def fake(data,mode,budget,seed,workdir):
        seen.append((mode,budget,seed));return {'placements':[]},{'valid':True,'n':0}
    monkeypatch.setattr(a.warm,'solve',fake)
    a.solve(instance(),'current',120,42,tmp_path/'reference')
    assert seen==[('current',120,42)]

def test_cli_round_trip_without_native_budget(tmp_path):
    src=tmp_path/'input.json';dest=tmp_path/'output.json';src.write_text(json.dumps(instance()))
    result=subprocess.run([sys.executable,str(Path(a.__file__)),'--input',str(src),'--output',str(dest),'--mode','cold','--budget','1','--seed','42'],capture_output=True,text=True,timeout=15)
    assert result.returncode==0,result.stderr
    metrics=json.loads(dest.with_suffix('.metrics.json').read_text())
    assert a.warm.native.judge(instance(),json.loads(dest.read_text()))['valid'] and metrics['mode']=='cold'
