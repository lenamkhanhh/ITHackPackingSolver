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

def test_invoke_records_certificate_and_command(tmp_path,monkeypatch):
    w=module();data=fixture();cert=w.encode(data,{'placements':[{'piece_id':'p','set_id':0,'vertices':data['pieces'][0]['vertices']}]})
    def fake(command,**kwargs):
        Path(command[2]).write_text(json.dumps(cert))
        return type('Result',(),dict(returncode=0,stdout='not json\n{"initial_items":1}\n',stderr=''))()
    monkeypatch.setattr(w.subprocess,'run',fake)
    result=w.invoke(data,1,2,7,tmp_path/'native','local',tmp_path/'initial.json')
    assert result['diagnostics']['initial_items']==1 and w.native.judge(data,result['output'])['n']==1

def test_invoke_release_and_nonzero_error_are_preserved(tmp_path,monkeypatch):
    w=module();commands=[]
    def fake(command,**kwargs):
        commands.append(command)
        return type('Result',(),dict(returncode=9,stdout='',stderr='synthetic error'))()
    monkeypatch.setattr(w.subprocess,'run',fake)
    with pytest.raises(RuntimeError,match='exit 9'):
        w.invoke(fixture(),2,2,7,tmp_path/'native','release')
    assert '--time-limit' in commands[0]

def test_timeout_without_certificate_keeps_empty_candidate(tmp_path,monkeypatch):
    w=module()
    def fake(command,**kwargs):raise w.subprocess.TimeoutExpired(command,2,output=b'partial log',stderr=b'')
    monkeypatch.setattr(w.subprocess,'run',fake)
    result=w.invoke(fixture(),2,2,7,tmp_path/'native','local')
    assert result['native_timeout'] and result['output']=={'placements':[]}

def test_circle_initial_layout():
    w=module();data={'L':20,'W':20,'pieces':[{'id':'c','quantity':1,'radius':2}]}
    cert=w.encode(data,{'placements':[{'piece_id':'c','set_id':0,'center':[3,3]}]})
    assert cert['bins'][0]['items'][0]['x']==3

def test_successful_candidate_replaces_incumbent(tmp_path,monkeypatch):
    w=module();data=fixture();best,base=w.native.core.baseline(data)
    original=w.native.core.baseline
    def smaller(data):return {'placements':[]},dict(base,n=0)
    monkeypatch.setattr(w.native.core,'baseline',smaller)
    monkeypatch.setattr(w,'invoke',lambda *a,**k:dict(output=best))
    out,meta=w.solve(data,'ladder_cold',15,17,tmp_path)
    assert meta['n']==w.native.judge(data,best)['n']>0

def test_plan_is_paired_and_three_seeds():
    bench=importlib.import_module('experiment')
    cases=[dict(id='a',group=0),dict(id='b',group=1)]
    plan=bench.schedule(cases,['current','warm','cold'],[42,314159,271828])
    assert len(plan)==18
    assert len({(x['case_id'],x['seed'],x['method']) for x in plan})==18
    for case in cases:
        positions={m:[] for m in ['current','warm','cold']}
        for seed in [42,314159,271828]:
            block=[x for x in plan if x['case_id']==case['id'] and x['seed']==seed]
            assert len(block)==3 and all(x['group']==case['group'] for x in block)
            for i,item in enumerate(block):positions[item['method']].append(i)
        assert all(sorted(v)==[0,1,2] for v in positions.values())
