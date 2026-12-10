import copy
import json
from pathlib import Path
import pytest
import corpus
import stress_run as run

def test_suite_spans_limits_and_has_explicit_ground_truth(tmp_path):
    plan=corpus.build_suite(tmp_path)
    assert len(plan['cases'])==12
    assert {c['id'] for c in plan['cases']} >= {'gap_exact','gap_impossible','circle_boundary','circle_oversize','mixed_curves','star128','star256','concave','rotated_chiral','needles','demand_skew','max30_40'}
    assert sum(c['optimal_n'] is not None for c in plan['cases'])==5
    assert all(c['witness_n']>=0 and c['proof'] for c in plan['cases'])
    inputs=[json.loads((tmp_path/c['path']).read_text()) for c in plan['cases']]
    assert all(d['L']==6000 and d['W']==1500 for d in inputs)
    assert max(len(p.get('vertices',[])) for d in inputs for p in d['pieces'])==256
    assert max(len(d['pieces']) for d in inputs)==30
    assert max(sum(p['quantity'] for p in d['pieces']) for d in inputs)==40
    with pytest.raises(FileExistsError):corpus.build_suite(tmp_path)

def test_review_all_valid_witnesses_and_bad_outputs(tmp_path):
    corpus.build_suite(tmp_path);qa=corpus.review_suite(tmp_path)
    assert qa['status']=='PASS' and qa['valid_witnesses']==12
    assert qa['invalid_outputs']>=10 and qa['invalid_inputs']>=5
    assert qa['all_pairs_and_index_agree']
    assert qa['independent_witness_review'] and qa['checker_sha256']=='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b'
    run.check_gate(tmp_path)

def test_independent_witness_review_does_not_accept_bad_transform_or_gap():
    data={'L':6000,'W':1500,'pieces':[{'id':'p','quantity':2,'vertices':[[0,0],[10,0],[10,10],[0,10]]}]}
    transforms=[dict(set_id=0,piece_id='p',angle=0,x=0,y=0),dict(set_id=0,piece_id='p',angle=0,x=11,y=0)]
    out={'placements':[dict(set_id=0,piece_id='p',vertices=[[x+t['x'],y] for x,y in data['pieces'][0]['vertices']]) for t in transforms]}
    assert corpus.review_witness(data,out,transforms)['valid']
    bad=copy.deepcopy(out);bad['placements'][1]['vertices'][0][0]+=.1
    assert not corpus.review_witness(data,bad,transforms)['valid']
    overlapping=copy.deepcopy(transforms);overlapping[1]['x']=10.5
    out['placements'][1]['vertices']=[[x+10.5,y] for x,y in data['pieces'][0]['vertices']]
    assert not corpus.review_witness(data,out,overlapping)['valid']

def test_benchmark_refuses_missing_or_stale_review(tmp_path):
    corpus.build_suite(tmp_path)
    with pytest.raises((ValueError,FileNotFoundError)):run.check_gate(tmp_path)
    corpus.review_suite(tmp_path);run.check_gate(tmp_path)
    plan=json.loads((tmp_path/'DATA_PLAN.json').read_text());source=tmp_path/plan['cases'][0]['path'];source.write_text(source.read_text()+' ')
    with pytest.raises(ValueError):run.check_gate(tmp_path)

def test_pairs_and_seeds_stay_on_same_worker():
    cases=[{'id':str(i)} for i in range(12)];all_tasks=run.make_schedule(cases,0,1)
    assert len(all_tasks)==48
    seen=set()
    for shard in range(4):
        tasks=run.make_schedule(cases,shard,4)
        for cid in {t['case_id'] for t in tasks}:
            assert cid not in seen;seen.add(cid)
            assert {(t['method'],t['seed']) for t in tasks if t['case_id']==cid}=={(m,s) for m in ['current','geometry'] for s in [42,314159]}
    assert len(seen)==12
    with pytest.raises(ValueError):run.make_schedule(cases,4,4)

def test_actual_solver_cli_uses_frozen_wrapper_and_independent_seal(tmp_path,monkeypatch):
    import sys
    root=run.ROOT
    if not (root/'DATA_PLAN.json').exists():corpus.build_suite(root);corpus.review_suite(root)
    corpus.write(root/'SOURCE_FREEZE.json',run.freeze())
    monkeypatch.setattr(run,'make_schedule',lambda cases,shard,shards:[dict(case_id='gap_exact',seed=42,method=m) for m in ['current','geometry']])
    dest=tmp_path/'native_smoke';monkeypatch.setattr(sys,'argv',['stress_run.py','--shard','0','--output',str(dest)])
    run.main()
    rows=json.loads((dest/'results.json').read_text());seal=json.loads((dest/'VERIFIED.json').read_text())
    assert seal['runs']==seal['accepted']==2 and all(r['n']==1 and r['accepted'] for r in rows)
    assert all(r['budget']==120 and r['wall_seconds']<120 for r in rows)
    assert all((dest/r['artifact_dir']/'rejudge.json').exists() for r in rows)
    with pytest.raises(FileExistsError):run.main()
