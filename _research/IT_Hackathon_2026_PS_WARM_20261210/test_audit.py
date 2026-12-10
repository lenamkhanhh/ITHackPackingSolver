"""Golden paired metrics, tamper rejection and timeout-scoring checks."""
import json
from pathlib import Path
import pytest
import audit_results as audit
import experiment as exp
from checker import check,parse_instance
from benchmark_fair import save_rows,scored_verdict

@pytest.fixture
def completed(tmp_path,monkeypatch):
    monkeypatch.setattr(audit,'ROOT',tmp_path);monkeypatch.setattr(exp,'ROOT',tmp_path)
    data={'L':20,'W':10,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[5,0],[5,2],[0,2]]}]}
    inp=tmp_path/'input.json';exp.write(inp,data)
    case=dict(id='case',group=0,phase='evaluation',path=str(inp),sha256=exp.sha(inp))
    exp.write(tmp_path/'PLAN.json',dict(cases=[case],hashes={}))
    methods=['current','continuous_prior','ladder_cold','ladder_warm']
    exp.write(tmp_path/'SELECTED.json',dict(methods=methods))
    folder=tmp_path/'artifacts/main/shard_0';folder.mkdir(parents=True)
    tasks=exp.schedule([case],methods,exp.SEEDS);exp.write(folder/'schedule.json',dict(schedule=tasks));rows=[]
    for task in tasks:
        n=2 if task['method']=='ladder_warm' else 1
        output={'placements':[dict(piece_id='p',set_id=i,vertices=[[x+6*i,y] for x,y in data['pieces'][0]['vertices']]) for i in range(n)]}
        target=folder/'case'/f"seed_{task['seed']}"/task['method'];target.mkdir(parents=True)
        exp.write(target/'output.json',output)
        execution=dict(status='OK',wall_seconds=110,budget_seconds=120,effective_affinity=[0,1,2])
        exp.write(target/'execution.json',execution);verdict=check(data,output)
        rows.append(dict(task,**scored_verdict(parse_instance(data),verdict,execution),cpus=[0,1,2],
                         input_sha256=case['sha256'],output_sha256=exp.sha(target/'output.json'),budget_seconds=120,wall_seconds=110))
    save_rows(folder,rows);exp.write(folder/'COMPLETED.json',dict(runs=len(rows),results_sha256=exp.sha(folder/'results.json')))
    return tmp_path,folder,rows,data

def test_rejudge_and_golden_warm_improvement(completed):
    root,folder,rows,data=completed;audit.audit('main',0);audit.summarize('main',1)
    result=json.loads((root/'artifacts/main_summary.json').read_text())
    assert result['recommended']=='ladder_warm' and result['runs']==12
    c=result['comparisons']['pooled']['ladder_warm_vs_current']
    assert (c['wins'],c['ties'],c['losses'])==(3,0,0)
    assert c['waste_reduction_percent']==pytest.approx(100*30/570)
    manifest=json.loads((folder/'artifact_manifest.json').read_text())
    assert 'results.json' in manifest and 'VERIFIED.json' not in manifest

def test_tampered_output_is_rejected(completed):
    root,folder,rows,data=completed
    (folder/'case/seed_42/current/output.json').write_text('{}')
    with pytest.raises(AssertionError):audit.audit('main',0)

def test_incomplete_primary_schedule_is_rejected(completed):
    root,folder,rows,data=completed
    save_rows(folder,rows[:-1]);exp.write(folder/'COMPLETED.json',dict(runs=len(rows)-1,results_sha256=exp.sha(folder/'results.json')))
    with pytest.raises(AssertionError):audit.audit('main',0)

def test_timeout_is_not_salvaged_and_cannot_pass_gate(completed):
    root,folder,rows,data=completed
    row=next(r for r in rows if r['method']=='ladder_warm' and r['seed']==271828)
    target=folder/'case/seed_271828/ladder_warm';execution=json.loads((target/'execution.json').read_text())
    execution['status']='TIMEOUT';execution['wall_seconds']=120.01;exp.write(target/'execution.json',execution)
    row.update(accepted=False,n=0,WA=200,utilization=0.,wall_seconds=120.01)
    save_rows(folder,rows);exp.write(folder/'COMPLETED.json',dict(runs=len(rows),results_sha256=exp.sha(folder/'results.json')))
    audit.audit('main',0);audit.summarize('main',1)
    result=json.loads((root/'artifacts/main_summary.json').read_text())
    assert result['recommended']=='current' and result['passing_candidates']==[]
