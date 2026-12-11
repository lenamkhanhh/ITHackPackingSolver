"""Contract tests executed on Kaggle before implementation."""
import copy
import importlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
import pytest

def api():
    return importlib.import_module('matched')

def fixture():
    data={'L':50,'W':20,'pieces':[
        {'id':'needle','quantity':1,'vertices':[[0,0],[4,0],[4,4],[0,4]]},
        {'id':'strip','quantity':1,'vertices':[[0,0],[6,0],[6,2],[0,2]]}]}
    items=[{'id':i%2,'x':float(i),'y':0.,'angle':0.,'mirror':False} for i in range(20)]
    return data,{'placements':[]},{'bins':[{'id':0,'copies':1,'items':items}]}

def test_uniform_within_types_preserves_every_type_count_and_input():
    m=api();data,out,full=fixture();before=copy.deepcopy(full)
    reference=[0,2,4,7,9]
    selected=m.sample_matched(full,reference,123)
    assert len(selected)==len(set(selected))==len(reference)
    counts=lambda indices:Counter(full['bins'][0]['items'][i]['id'] for i in indices)
    assert counts(selected)==counts(reference)=={0:3,1:2}
    assert selected==m.sample_matched(full,reference,123)
    assert full==before and selected==sorted(selected)
    # This is a sampling distribution check, not one prescribed RNG ordering.
    draws=[m.sample_matched(full,reference,s) for s in range(300)]
    assert len({tuple(v) for v in draws})>100
    freq=Counter(i for v in draws for i in v)
    assert all(20<freq[i]<160 for i in range(20))
    assert m.sample_matched(full,[],123)==[]

def test_bad_reference_indices_or_multiple_bins_rejected():
    m=api();_,_,full=fixture()
    for bad in [[0,0],[-1],[20],[True]]:
        with pytest.raises(ValueError):m.sample_matched(full,bad,1)
    for bad in [{'bins':[]},{'bins':full['bins']*2}]:
        with pytest.raises(ValueError):m.sample_matched(bad,[0],1)

def test_same_geometry_reference_and_exact_retained_rigid_transforms(monkeypatch):
    m=api();data,out,full=fixture();calls=[];original=m.g.ORIGINAL_ENCODE
    monkeypatch.setattr(m.g,'ORIGINAL_ENCODE',lambda d,o:copy.deepcopy(full))
    def geometry(d,o,policy,seed):
        calls.append((policy,seed));cert=copy.deepcopy(m.g.ORIGINAL_ENCODE(d,o))
        removed=[0,2,4,7,9]
        cert['bins'][0]['items']=[v for i,v in enumerate(cert['bins'][0]['items']) if i not in removed]
        return cert,{'removed':removed,'seconds':.1,'pose':[0.,0.,90.],'poses_tested':4}
    monkeypatch.setattr(m.g,'partial_initial',geometry)
    cert,info=m.partial_initial(data,out,100)
    assert calls==[('geometry',100)]
    assert info['reference_removed']==[0,2,4,7,9]
    assert info['removed_by_type']==info['reference_removed_by_type']=={'needle':3,'strip':2}
    assert info['count_match'] and info['policy']=='matched_random'
    assert cert['bins'][0]['items']==[v for i,v in enumerate(full['bins'][0]['items']) if i not in info['removed']]
    assert len(cert['bins'][0]['items'])==15

def test_hook_restored_after_selector_or_solver_exception(tmp_path,monkeypatch):
    m=api();data,out,full=fixture();old=m.warm.encode;enc=m.g.ORIGINAL_ENCODE
    monkeypatch.setattr(m.g,'ORIGINAL_ENCODE',lambda d,o:copy.deepcopy(full))
    capture=m.g.ORIGINAL_ENCODE
    def broken(*args):raise RuntimeError('intentional geometry failure')
    monkeypatch.setattr(m.g,'partial_initial',broken)
    with pytest.raises(RuntimeError):m.partial_initial(data,out,5)
    assert m.g.ORIGINAL_ENCODE is capture
    monkeypatch.setattr(m.warm,'solve',broken)
    with pytest.raises(RuntimeError):m.solve(data,'matched_random',120,42,tmp_path)
    assert m.warm.encode is old

def test_unchanged_methods_delegate_and_matched_hook_uses_event_seeds(tmp_path,monkeypatch):
    m=api();data,out,full=fixture();old=m.warm.encode;seen=[]
    monkeypatch.setattr(m.g,'solve',lambda d,mode,budget,seed,workdir:(out,{'delegated':mode}))
    for mode in ['warm','random','geometry']:
        assert m.solve(data,mode,120,42,tmp_path)[1]['delegated']==mode
    with pytest.raises(ValueError):m.solve(data,'bad',120,42,tmp_path)
    def initial(d,o,seed):seen.append(seed);return copy.deepcopy(full),{'removed':[]}
    monkeypatch.setattr(m,'partial_initial',initial)
    def engine(d,mode,budget,seed,workdir):
        assert mode=='ladder_warm' and budget==120 and seed==42
        m.warm.encode(d,out);m.warm.encode(d,out)
        return out,{'attempts':[]}
    monkeypatch.setattr(m.warm,'solve',engine)
    result,metrics=m.solve(data,'matched_random',120,42,tmp_path)
    assert seen==[1000042,1000043] and len(metrics['destruction'])==2
    assert m.warm.encode is old and metrics['all_retained_items_movable']

def test_real_geometry_and_checker_preserve_type_counts():
    m=api();data,_,_=fixture();out,_=m.warm.native.core.baseline(data)
    assert m.warm.native.judge(data,out)['valid']
    before=copy.deepcopy(out)
    certificate,info=m.partial_initial(data,out,1000042)
    original=m.g.ORIGINAL_ENCODE(data,out)
    removed=Counter(original['bins'][0]['items'][i]['id'] for i in info['removed'])
    reference=Counter(original['bins'][0]['items'][i]['id'] for i in info['reference_removed'])
    assert removed==reference and sum(removed.values())>0
    assert out==before and info['count_match']

def test_schedule_complete_paired_balanced_and_fixed_budget():
    b=importlib.import_module('bench');p=json.loads((Path(__file__).parent/'DATA_PLAN.json').read_text())
    shards=[b.make_schedule(p,i,6) for i in range(6)];tasks=sum(shards,[])
    assert len(tasks)==96 and all(len(v)==16 for v in shards)
    assert len({(t['case_id'],t['seed'],t['method']) for t in tasks})==96
    for case in [p['primary_case']]+p['control_cases']:
        seeds=p['primary_seeds'] if case==p['primary_case'] else p['control_seeds']
        for seed in seeds:
            locations=[i for i,batch in enumerate(shards) if any(t['case_id']==case and t['seed']==seed for t in batch)]
            assert len(locations)==1
        for pos in range(4):
            assert set(Counter([t['method'] for t in tasks if t['case_id']==case and t['seed']==seed][pos] for seed in seeds).values())=={len(seeds)//4}
    assert p['budget_seconds']==120 and p['logical_cpus']==3 and p['excluded_accounts']==['acc4']
    with pytest.raises(ValueError):b.make_schedule(p,6,6)

def test_hard120_driver_and_source_tamper_gate(tmp_path,monkeypatch):
    b=importlib.import_module('bench');calls=[];gates=[]
    frozen=b.freeze();b.gate()
    original_root=b.ROOT
    monkeypatch.setattr(b,'ROOT',tmp_path)
    (tmp_path/'SOURCE_FREEZE.json').write_text(json.dumps(frozen));b.gate()
    first=next(iter(frozen));frozen[first]='0'*64
    (tmp_path/'SOURCE_FREEZE.json').write_text(json.dumps(frozen))
    with pytest.raises(ValueError):b.gate()
    monkeypatch.setattr(b,'ROOT',original_root)
    monkeypatch.setattr(b,'gate',lambda:gates.append(True))
    monkeypatch.setattr(b.h,'execute',lambda case,budget,method,seed,folder,cpus:(calls.append((budget,len(cpus))) or dict(case_id=case['id'],seed=seed,method=method,accepted=True,n=1,WA=1.,artifact_dir=folder.name)))
    monkeypatch.setattr(b.h,'seal',lambda folder,rows,plan,budget,shard:b.h.write(folder/'VERIFIED.json',dict(runs=len(rows))))
    dest=tmp_path/'run';b.main(['--shard','0','--output',str(dest)])
    assert calls==[(120,3)]*16 and len(gates)==18
    assert json.loads((dest/'VERIFIED.json').read_text())['runs']==16
    with pytest.raises(FileExistsError):b.main(['--shard','0','--output',str(dest)])

def test_cli_round_trip_inside_original_checker(tmp_path):
    m=api();data,_,_=fixture();src=tmp_path/'input.json';out=tmp_path/'output.json'
    src.write_text(json.dumps(data))
    proc=subprocess.run([sys.executable,str(Path(m.__file__)),'--input',str(src),'--output',str(out),'--mode','matched_random','--budget','1','--seed','42'],capture_output=True,text=True,timeout=20)
    assert proc.returncode==0,proc.stderr
    assert m.warm.native.judge(data,json.loads(out.read_text()))['valid']
    assert json.loads(out.with_suffix('.metrics.json').read_text())['mode']=='matched_random'

def test_native_consumes_matched_certificate(tmp_path):
    m=api();data,_,_=fixture()
    output,metrics=m.solve(data,'matched_random',14,42,tmp_path)
    assert m.warm.native.judge(data,output)['valid']
    assert metrics['attempts'] and metrics['destruction']
    event=metrics['attempts'][0];info=metrics['destruction'][0]
    assert 'error' not in event and info['count_match']
    assert event['diagnostics']['initial_supplied']
    assert event['diagnostics']['initial_items']==info['retained']
