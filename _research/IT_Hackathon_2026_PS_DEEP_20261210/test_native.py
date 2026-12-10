import json
from pathlib import Path
import pytest

from native import build_instance, decode, run_native, core, PROFILES


def sample():
    return {'L':10,'W':4,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[2,0],[2,2],[0,2]]}]}


def test_build_preserves_original_geometry_and_spacing():
    data=sample();before=json.dumps(data,sort_keys=True)
    instance=build_instance(data,2,'feasibility')
    assert instance['objective']=='feasibility'
    assert instance['parameters']=={'item_item_minimum_spacing':1.0,'item_bin_minimum_spacing':0}
    assert instance['bin_types'][0]['width']==10 and instance['bin_types'][0]['height']==4
    assert instance['item_types'][0]['copies']==2
    assert instance['item_types'][0]['allowed_rotations']==[{'start':0,'end':360,'mirror':False}]
    assert json.dumps(data,sort_keys=True)==before


def test_circle_is_analytic():
    d={'L':10,'W':10,'pieces':[{'id':'c','quantity':2,'radius':1}]}
    i=build_instance(d,3,'feasibility')
    assert i['item_types'][0]['type']=='circle' and i['item_types'][0]['copies']==6
    out=decode(d,{'bins':[{'items':[{'id':0,'x':1,'y':1},{'id':0,'x':4,'y':1}]}]})
    assert core.check(d,out)['valid'] and core.check(d,out)['n']==1


def test_mirrors_and_bad_ids_rejected():
    with pytest.raises(ValueError):decode(sample(),{'bins':[{'items':[{'id':0,'mirror':True}]}]})
    with pytest.raises(ValueError):decode(sample(),{'bins':[{'items':[{'id':-1}]}]})
    with pytest.raises(ValueError):decode(sample(),{'bins':[{},{}]})


def test_null_certificate_is_empty():
    assert decode(sample(),None)=={'placements':[]}


@pytest.mark.parametrize('profile',['auto_open','auto_feasible','tree_feasible_fine','tree_open_exact'])
def test_native_actual_engine_validated_by_frozen_checker(tmp_path,profile):
    from native import judge
    result=run_native(sample(),2,2,42,tmp_path/profile,profile)
    verdict=judge(sample(),result['output'])
    assert verdict['valid'] and verdict['n']==2
    assert result['seconds_requested']==2


def test_profiles_are_explicit_and_do_not_change_safety():
    assert len(PROFILES)>=8
    for p in PROFILES.values():
        assert p['objective'] in ['open-dimension-x','feasibility']
        assert not any('spacing' in x or 'initial-solution' in x for x in p['flags'])


def test_timeout_can_retain_certificate_written_before_deadline(tmp_path,monkeypatch):
    import native
    import subprocess
    def fake(command,**kwargs):
        path=Path(command[command.index('--certificate')+1])
        path.write_text(json.dumps({'bins':[{'items':[{'id':0,'x':0,'y':0,'angle':0},
                                                     {'id':0,'x':3,'y':0,'angle':0}]}]}))
        raise subprocess.TimeoutExpired(command,3,output=b'partial log')
    monkeypatch.setattr(native.subprocess,'run',fake)
    result=run_native(sample(),2,1,42,tmp_path/'timeout','auto_feasible')
    assert result['native_timeout'] and native.judge(sample(),result['output'])['n']==2
    assert (tmp_path/'timeout/solver.log').read_text()=='partial log'


def test_nonzero_engine_exit_is_logged_and_rejected(tmp_path,monkeypatch):
    import native
    import subprocess
    monkeypatch.setattr(native.subprocess,'run',lambda *a,**kw:subprocess.CompletedProcess(a[0],2,'engine failure','bad'))
    with pytest.raises(RuntimeError):run_native(sample(),2,1,42,tmp_path/'failed','auto_feasible')
    assert 'engine failure' in (tmp_path/'failed/solver.log').read_text()
