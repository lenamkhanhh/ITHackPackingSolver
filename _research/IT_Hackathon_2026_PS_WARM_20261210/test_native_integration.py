"""Actual C++ cold/warm tests: verify initial items reach upstream local_search."""
import json
from pathlib import Path
import warm
import pytest

def data():
    return {'L':30,'W':20,'pieces':[{'id':'p','quantity':1,'vertices':[[2,3],[6,3],[6,5],[2,5]]}]}

def test_partial_initial_layout_reaches_native_and_missing_items_are_inserted(tmp_path):
    d=data();initial=tmp_path/'initial.json'
    initial.write_text(json.dumps(warm.encode(d,{'placements':[{'piece_id':'p','set_id':0,'vertices':d['pieces'][0]['vertices']}]})))
    result=warm.invoke(d,2,3,123,tmp_path/'warm','local',initial)
    assert result['diagnostics']==dict(initial_items=1,initial_supplied=True,target_items=2,full=True)
    assert warm.native.judge(d,result['output'])['n']==2

def test_matched_cold_control_has_no_initial_items(tmp_path):
    result=warm.invoke(data(),2,3,123,tmp_path/'cold','local')
    assert result['diagnostics']==dict(initial_items=0,initial_supplied=False,target_items=2,full=True)
    assert warm.native.judge(data(),result['output'])['n']==2

def test_full_initial_layout_is_reused(tmp_path):
    d=data();result=warm.invoke(d,2,3,123,tmp_path/'cold','local')
    initial=tmp_path/'full.json';initial.write_text(json.dumps(warm.encode(d,result['output'])))
    reused=warm.invoke(d,2,3,123,tmp_path/'warm','local',initial)
    assert reused['diagnostics']['initial_items']==2
    assert warm.native.judge(d,reused['output'])['n']==2

@pytest.mark.parametrize('profile',['auto_open','local_feasible'])
def test_baseline_native_executable_really_runs(profile,tmp_path):
    result=warm.native.run_native(data(),2,3,123,tmp_path/profile,profile)
    assert warm.native.judge(data(),result['output'])['n']==2
