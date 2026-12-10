import json
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).parent.resolve()
JUDGE=ROOT.parent/"IT_Hackathon_2026_CHECKER_20261210"
sys.path.insert(0,str(JUDGE))
from checker import check as judge
from solver import Controller, run_target, solve


def data():
    return {"L":30,"W":20,"pieces":[{"id":"p","quantity":1,"vertices":[[0,0],[8,0],[7,5],[0,4]]},
        {"id":"c","quantity":1,"radius":2}]}


def test_controller_secures_gain_before_density_jump():
    c=Controller(best=18,area_bound=29,length=6000)
    assert c.target==19
    c.observe(target=19,found=19,valid=True,width=5200)
    assert c.best==19 and c.target==21


def test_null_certificate_narrows_search_without_claiming_infeasibility():
    c=Controller(best=18,area_bound=29,length=6000)
    c.target=24
    c.observe(target=24,found=0,valid=True,width=None)
    assert c.target==21 and c.best==18
    assert c.area_bound==29  # failed heuristic does not change mathematical bound


def test_failed_neighbor_is_retried():
    c=Controller(best=21,area_bound=29,length=6000)
    c.observe(target=22,found=0,valid=True,width=None)
    assert c.target==22


def test_invalid_candidate_never_changes_incumbent():
    c=Controller(best=18,area_bound=29,length=6000)
    c.observe(target=19,found=27,valid=False,width=4000)
    assert c.best==18


def test_target_bounded_and_complete():
    c=Controller(best=34,area_bound=35,length=6000)
    c.observe(target=35,found=35,valid=True,width=5500)
    assert c.done


@pytest.mark.parametrize("name",["opt_one_square","opt_two_squares","opt_one_circle","opt_zero_oversize_circle"])
def test_known_optima_are_preserved_without_native_search(tmp_path,name):
    cases=json.loads((JUDGE/"corpus/reviewed_cases.json").read_text())
    case=next(c for c in cases if c['id']==name)
    out,meta=solve(case['input'],budget=120,workdir=tmp_path)
    assert judge(case['input'],out)['n']==case['review']['optimal_n']
    assert judge(case['input'],out)['valid'] and not meta['attempts']


def test_success_then_failure_retains_best(tmp_path,monkeypatch):
    import solver
    out,_=solver.core.baseline(data())
    baseline_n=judge(data(),out)['n']
    def bad_worker(*a,**kw):
        raise RuntimeError('native failed')
    monkeypatch.setattr(solver,'run_target',bad_worker)
    result,meta=solve(data(),budget=20,workdir=tmp_path)
    assert judge(data(),result)['valid'] and meta['n']==baseline_n
    assert len(meta['attempts'])==4
    assert [a['seed'] for a in meta['attempts']]==[42,43,44,45]


def test_small_budget_has_no_native_attempt(tmp_path):
    out,meta=solve(data(),budget=2,workdir=tmp_path)
    assert judge(data(),out)['valid'] and meta['attempts']==[]


def test_successful_native_target_reports_used_strip_width(tmp_path):
    case={'L':10,'W':4,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[2,0],[2,2],[0,2]]}]}
    payload=run_target(case,2,1,42,tmp_path)
    result=judge(case,payload['output'])
    assert result['valid'] and result['n']==2
    assert 0<payload['strip_width']<=10


def test_successful_candidate_and_later_partial_keep_best(tmp_path,monkeypatch):
    import solver
    shape=[[0,0],[4,0],[4,1],[1,1],[1,4],[0,4]]
    case={'L':6,'W':6,'pieces':[{'id':'p','quantity':1,'vertices':shape}]}
    output={'placements':[{'set_id':1,'piece_id':'p','vertices':shape},
        {'set_id':2,'piece_id':'p','vertices':[[6-x,6-y] for x,y in shape]}]}
    assert judge(case,output)['valid']
    monkeypatch.setattr(solver,'run_target',lambda *args,**kw:{'output':output,'strip_width':6})
    result,meta=solve(case,budget=20,workdir=tmp_path)
    assert judge(case,result)['valid'] and meta['n']==2 and meta['baseline_n']==1
    assert meta['attempts'][0]['target_n']==2
    assert meta['attempts'][1]['target_n']==3
