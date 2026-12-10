"""Exercise hard-budget dispatch, complete-block resume and failure scoring."""
import json
from pathlib import Path
import pytest
import experiment as exp

@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(exp,'ROOT',tmp_path)
    d={'L':30,'W':20,'pieces':[{'id':'p','quantity':1,'vertices':[[2,3],[6,3],[6,5],[2,5]]}]}
    inp=tmp_path/'input.json';exp.write(inp,d)
    case=dict(id='case',group=0,phase='evaluation',path=str(inp),sha256=exp.sha(inp))
    exp.write(tmp_path/'PLAN.json',dict(cases=[case],hashes={}))
    exp.write(tmp_path/'SELECTED.json',dict(methods=['current','ladder_warm']))
    calls=[]
    def fake(command,budget,cpus,log):
        calls.append((command,budget,cpus))
        out=Path(command[command.index('--output')+1])
        exp.write(out,{'placements':[{'piece_id':'p','set_id':0,'vertices':d['pieces'][0]['vertices']}]})
        return dict(status='OK',wall_seconds=1,budget_seconds=budget,returncode=0,effective_affinity=cpus)
    monkeypatch.setattr(exp,'run_process',fake)
    monkeypatch.setattr(exp.psutil,'Process',lambda:type('P',(),{'cpu_affinity':lambda self:[0,1,2,3]})())
    return tmp_path,case,calls,fake

def test_hard120_dispatch_and_idempotent_complete_blocks(setup):
    root,case,calls,_=setup
    exp.run('main',0,1)
    assert len(calls)==6 and all(budget==120 and cpus==[0,1,2] for _,budget,cpus in calls)
    exp.run('main',0,1)
    assert len(calls)==6
    rows=json.loads((root/'artifacts/main/shard_0/results.json').read_text())
    assert len(rows)==6 and all(r['accepted'] and r['n']==1 for r in rows)

def test_interrupted_block_is_archived_and_rerun_whole(setup,monkeypatch):
    root,case,calls,fake=setup
    counter=[0]
    def interrupted(*args):
        counter[0]+=1
        if counter[0]==4:raise RuntimeError('intentional coordinator interruption')
        return fake(*args)
    monkeypatch.setattr(exp,'run_process',interrupted)
    with pytest.raises(RuntimeError,match='interruption'):exp.run('main',0,1)
    first=root/'artifacts/main/shard_0/case/seed_42/rows.json';before=exp.sha(first)
    monkeypatch.setattr(exp,'run_process',fake);exp.run('main',0,1)
    assert exp.sha(first)==before
    assert len(list((root/'artifacts/main/shard_0/interrupted').iterdir()))==1
    assert len(json.loads((root/'artifacts/main/shard_0/results.json').read_text()))==6

def test_resume_keeps_timeout_scoring_even_when_late_output_is_valid(setup,monkeypatch):
    root,case,calls,fake=setup
    def late(*args):
        result=fake(*args);result['status']='TIMEOUT';return result
    monkeypatch.setattr(exp,'run_process',late);exp.run('main',0,1)
    exp.run('main',0,1)
    assert len(calls)==6
    rows=json.loads((root/'artifacts/main/shard_0/results.json').read_text())
    assert all(not r['accepted'] and r['n']==0 and r['WA']==600 for r in rows)

def test_resume_rejects_changed_output(setup):
    root,case,calls,_=setup;exp.run('main',0,1)
    p=root/'artifacts/main/shard_0/case/seed_42/current/output.json'
    p.write_text('{}')
    with pytest.raises(ValueError,match='drift'):exp.run('main',0,1)

def test_selection_requires_complete_paired_development(tmp_path,monkeypatch):
    monkeypatch.setattr(exp,'ROOT',tmp_path)
    exp.write(tmp_path/'PLAN.json',dict(cases=[dict(id='a',phase='development')]))
    with pytest.raises(ValueError,match='Incomplete'):exp.select()
    folder=tmp_path/'artifacts/development/shard_0';folder.mkdir(parents=True)
    rows=[dict(case_id='a',seed=s,method=m,WA=10 if m=='continuous_upper' else 20,wall_seconds=100) for s in exp.SEEDS for m in exp.DEV_METHODS]
    exp.write(folder/'results.json',rows);exp.select()
    assert json.loads((tmp_path/'SELECTED.json').read_text())['baseline']=='continuous_upper'
    with pytest.raises(FileExistsError):exp.select()

def test_frozen_source_hash_is_enforced(tmp_path):
    p=tmp_path/'source';p.write_text('one');plan={'hashes':{str(p):exp.sha(p)}}
    exp.verify(plan);p.write_text('two')
    with pytest.raises(ValueError,match='Frozen'):exp.verify(plan)
