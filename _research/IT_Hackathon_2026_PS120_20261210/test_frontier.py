from pathlib import Path
import json
import sys

import pytest

ROOT=Path(__file__).parent.resolve()
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_CHECKER_20261210'))
from checker import check
from solver_frontier import solve


def test_six_attempts_and_declared_seeds(tmp_path,monkeypatch):
    import solver_frontier
    data={'L':30,'W':20,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[8,0],[7,5],[0,4]]},{'id':'c','quantity':1,'radius':2}]}
    def fail(*args,**kwargs):raise RuntimeError('no certificate')
    monkeypatch.setattr(solver_frontier,'run_target',fail)
    out,meta=solve(data,budget=120,workdir=tmp_path)
    assert check(data,out)['valid']
    assert len(meta['attempts'])==6
    assert [a['seed'] for a in meta['attempts']]==[42,43,44,45,46,47]
    assert all(a['seconds']<=12 for a in meta['attempts'][:5])


@pytest.mark.parametrize('name',['opt_one_square','opt_two_squares','opt_one_circle','opt_zero_oversize_circle'])
def test_preserves_proved_optima(tmp_path,name):
    cases=json.loads((ROOT.parent/'IT_Hackathon_2026_CHECKER_20261210/corpus/reviewed_cases.json').read_text())
    c=next(c for c in cases if c['id']==name)
    out,meta=solve(c['input'],workdir=tmp_path)
    v=check(c['input'],out)
    assert v['valid'] and v['n']==c['review']['optimal_n'] and not meta['attempts']


def test_short_budget_stops_without_native(tmp_path):
    data={'L':10,'W':10,'pieces':[{'id':'c','quantity':1,'radius':1}]}
    out,meta=solve(data,budget=2,workdir=tmp_path)
    assert check(data,out)['valid'] and not meta['attempts']


def test_success_then_partial_keeps_incumbent(tmp_path,monkeypatch):
    import solver_frontier
    shape=[[0,0],[4,0],[4,1],[1,1],[1,4],[0,4]]
    data={'L':6,'W':6,'pieces':[{'id':'p','quantity':1,'vertices':shape}]}
    output={'placements':[{'set_id':1,'piece_id':'p','vertices':shape},
        {'set_id':2,'piece_id':'p','vertices':[[6-x,6-y] for x,y in shape]}]}
    monkeypatch.setattr(solver_frontier,'run_target',lambda *a,**k:{'output':output,'strip_width':6})
    out,meta=solve(data,workdir=tmp_path)
    assert check(data,out)['valid'] and meta['n']==2 and len(meta['attempts'])==6


def test_cli_uses_packingsolver_and_writes_valid_output(tmp_path,monkeypatch,capsys):
    import solver_frontier
    data={'L':4,'W':4,'pieces':[{'id':'c','quantity':1,'radius':1}]}
    inp,out=tmp_path/'input.json',tmp_path/'output.json';inp.write_text(json.dumps(data))
    monkeypatch.setattr(sys,'argv',['solver_frontier.py','--input',str(inp),'--output',str(out),'--budget','2'])
    solver_frontier.main()
    assert check(data,json.loads(out.read_text()))['valid']
    assert json.loads(out.with_suffix('.metrics.json').read_text())['backend']=='packingsolver_frontier'
