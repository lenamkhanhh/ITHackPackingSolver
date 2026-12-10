import json
from decimal import Decimal
import pytest
import corpus
import format_v2 as v2

def test_precision_rejects_input_that_unchanged_checker_parser_accepts():
    data=dict(L=6000,W=1500,pieces=[corpus.rect('r',100,100)])
    data['pieces'][0]['vertices'][0][0]=.1234567
    corpus.parse_instance(data)
    with pytest.raises(ValueError):v2.validate_precision(data)

def test_v2_corrects_exactly_three_inputs_and_preserves_other_bytes(tmp_path):
    old=tmp_path/'old';new=tmp_path/'new';original=corpus.build_suite(old);plan=v2.build_v2(new)
    changed=[]
    for a,b in zip(original['cases'],plan['cases']):
        if (old/a['path']).read_bytes()!=(new/b['path']).read_bytes():changed.append(a['id'])
        data=json.loads((new/b['path']).read_text());v2.validate_precision(data)
        assert all(Decimal(str(z)).as_tuple().exponent>=-6 for p in data['pieces'] for xy in p.get('vertices',[]) for z in xy)
    assert set(changed)=={'star128','star256','rotated_chiral'}
    qa=json.loads((new/'CORPUS_QA.json').read_text());assert qa['status']=='PASS' and qa['precision_gate']=='PASS'
    assert qa['valid_witnesses']==12 and qa['precision_negative']['checker_parser_accepts'] and qa['precision_negative']['precision_rejected']
    assert sum(c['optimal_n'] is not None for c in plan['cases'])==5
    with pytest.raises(FileExistsError):v2.build_v2(new)

def test_correction_runner_keeps_complete_fixed_seed_method_blocks():
    import run_v2 as run
    ids=['gap_exact','star128','star256','rotated_chiral']
    plan=dict(cases=[dict(id=i) for i in ids],corrected_cases=ids[1:])
    for cid in ids[1:]:
        tasks=run.tasks_for(plan,cid)
        assert len(tasks)==4 and {t['case_id'] for t in tasks}=={cid}
        assert {(t['seed'],t['method']) for t in tasks}=={(s,m) for s in [42,314159] for m in ['current','geometry']}
    with pytest.raises(ValueError):run.tasks_for(plan,'gap_exact')

def test_v2_actual_cli_uses_new_plan_and_old_solver(tmp_path,monkeypatch):
    import sys
    import run_v2 as run
    if not (run.ROOT/'DATA_PLAN.json').exists():v2.build_v2(run.ROOT)
    corpus.write(run.ROOT/'SOURCE_FREEZE.json',run.freeze())
    dest=tmp_path/'corrective_smoke';monkeypatch.setattr(sys,'argv',['run_v2.py','--case','rotated_chiral','--output',str(dest)])
    run.main()
    rows=json.loads((dest/'results.json').read_text());seal=json.loads((dest/'VERIFIED.json').read_text())
    assert seal['runs']==seal['accepted']==4 and all(r['n']==1 and r['accepted'] for r in rows)
    assert seal['plan_sha256']==corpus.sha(run.ROOT/'DATA_PLAN.json')
    with pytest.raises(FileExistsError):run.main()
