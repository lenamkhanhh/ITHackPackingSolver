import json
import subprocess
import pytest
import solver
from native import core,judge


def concave():
    shape=[[0,0],[4,0],[4,1],[1,1],[1,4],[0,4]]
    data={'L':6,'W':6,'pieces':[{'id':'p','quantity':1,'vertices':shape}]}
    output={'placements':[{'set_id':1,'piece_id':'p','vertices':shape},
                          {'set_id':2,'piece_id':'p','vertices':[[6-x,6-y] for x,y in shape]}]}
    return data,output


@pytest.mark.parametrize('mode',['research_search','reference_tail'])
def test_native_error_preserves_legal_incumbent(tmp_path,monkeypatch,mode):
    data,_=concave();baseline,meta=core.baseline(data)
    monkeypatch.setattr(solver,'run_native',lambda *a,**kw:(_ for _ in ()).throw(subprocess.TimeoutExpired('test',1)))
    monkeypatch.setattr(core,'solve',lambda *a,**kw:(baseline,dict(meta,baseline_n=meta['n'],attempts=[])))
    output,result=solver.solve(data,mode,'auto_feasible',budget=20,workdir=tmp_path)
    assert judge(data,output)['valid'] and result['n']==1 and result['attempts']


def test_tail_keeps_reference_and_uses_new_seeds(tmp_path,monkeypatch):
    data,improved=concave();baseline,meta=core.baseline(data)
    monkeypatch.setattr(core,'solve',lambda *a,**kw:(improved,dict(meta,baseline_n=meta['n'],attempts=[])))
    monkeypatch.setattr(solver,'run_native',lambda *a,**kw:dict(output=baseline,status='certificate'))
    output,result=solver.solve(data,'reference_tail','tree_feasible_fine',budget=20,seed=100,workdir=tmp_path)
    assert judge(data,output)['n']==2
    assert [a['seed'] for a in result['attempts']]==[104,105]


def test_search_accepts_gain_and_rejects_invalid_later(tmp_path,monkeypatch):
    data,improved=concave();calls=[]
    def worker(*args,**kw):
        calls.append(args)
        return dict(output=improved if len(calls)==1 else {'placements':[{'set_id':1,'piece_id':'p','vertices':[[100,100]]}]})
    monkeypatch.setattr(solver,'run_native',worker)
    output,result=solver.solve(data,'research_search','auto_feasible',budget=20,workdir=tmp_path)
    assert judge(data,output)['n']==2 and result['baseline_n']==1
    assert len(calls)==8 and [a['seed'] for a in result['attempts']]==list(range(42,50))
    assert result['area_upper_bound']==5


def test_short_budget_skips_search(tmp_path):
    data,_=concave()
    output,result=solver.solve(data,'research_search','auto_feasible',budget=2,workdir=tmp_path)
    assert judge(data,output)['valid'] and result['attempts']==[]


@pytest.mark.parametrize('mode',['research_search','reference_tail'])
def test_known_exact_fit_bound_skips_native(tmp_path,mode):
    data={'L':10,'W':10,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[10,0],[10,10],[0,10]]}]}
    output,result=solver.solve(data,mode,'tree_feasible_fine',budget=120,workdir=tmp_path)
    assert judge(data,output)['n']==1 and result['attempts']==[]


def test_reject_unknown_mode(tmp_path):
    with pytest.raises(ValueError):solver.solve(concave()[0],'unknown','auto_feasible',workdir=tmp_path)


def test_deadline_reserve_stops_native_calls(tmp_path,monkeypatch):
    clock=iter([100,119,119]);monkeypatch.setattr(solver.time,'perf_counter',lambda:next(clock,119))
    monkeypatch.setattr(solver,'run_native',lambda *a,**kw:pytest.fail('search started after reserve'))
    output,result=solver.solve(concave()[0],'research_search','auto_feasible',budget=20,workdir=tmp_path)
    assert judge(concave()[0],output)['valid'] and result['attempts']==[]


def test_cli_writes_legal_output_and_metrics(tmp_path,monkeypatch):
    import sys
    input_path=tmp_path/'input.json';output=tmp_path/'output.json';input_path.write_text(json.dumps(concave()[0]))
    monkeypatch.setattr(sys,'argv',['solver','--input',str(input_path),'--output',str(output),
                                   '--mode','research_search','--profile','auto_feasible','--budget','2'])
    solver.main()
    assert judge(concave()[0],json.loads(output.read_text()))['valid']
    assert json.loads(output.with_suffix('.metrics.json').read_text())['budget_seconds']==2
