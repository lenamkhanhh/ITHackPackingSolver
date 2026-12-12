"""Local IO mocks only; no remote calls or solvers."""
import hashlib
import importlib
import json
from pathlib import Path
import pytest

def test_state_save_survives_transient_windows_replace_error(tmp_path,monkeypatch):
    o=importlib.import_module('orchestrate');monkeypatch.setattr(o,'ORCH',tmp_path);monkeypatch.setattr(o,'STATE',{'jobs':{'x':{'status':'pending'}}})
    original=Path.replace;calls=[]
    def replace(path,target):
        if Path(target).name=='state.json' and len(calls)<2:
            calls.append(True);raise PermissionError('fixture Windows file scanner transient lock')
        return original(path,target)
    monkeypatch.setattr(Path,'replace',replace)
    o.save()
    assert len(calls)==2 and json.loads((tmp_path/'state.json').read_text())==o.STATE

def test_source_freeze_rejects_drift_without_rebuilding(tmp_path):
    o=importlib.import_module('orchestrate');source=tmp_path/'source.py';source.write_text('original')
    frozen={'source.py':hashlib.sha256(source.read_bytes()).hexdigest()}
    o.verify_frozen(tmp_path,frozen)
    source.write_text('modified')
    with pytest.raises(ValueError):o.verify_frozen(tmp_path,frozen)

def test_case_block_manifest_keeps_failure_rows_but_rejects_changed_bytes(tmp_path):
    o=importlib.import_module('orchestrate')
    data=tmp_path/'payload.json';data.write_text('{}')
    manifest={'payload.json':{'bytes':2,'sha256':hashlib.sha256(data.read_bytes()).hexdigest()}}
    path=tmp_path/'block_manifest.json';path.write_text(json.dumps(manifest))
    row={'job_id':'case42','profiles':['reference105','gap101'],'rows':[
        {'method':'reference105','budget_seconds':120,'cpus':[0,1,2],'accepted':True,'n':1},
        {'method':'gap101','budget_seconds':120,'cpus':[0,1,2],'accepted':False,'n':0}],
        'block_manifest_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    o.verify_block(tmp_path,row)
    data.write_text('{"changed":true}')
    with pytest.raises(ValueError):o.verify_block(tmp_path,row)
