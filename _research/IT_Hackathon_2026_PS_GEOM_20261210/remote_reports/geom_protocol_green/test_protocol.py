import copy
import hashlib
import json
from pathlib import Path
import pytest
import pilot
import audit_data as a
import destroy

def test_budget_tiers_are_explicit_and_final_has_multiple_seeds():
    assert pilot.tier_spec(20)==('development',['current','warm','random','geometry'],[42])
    assert pilot.tier_spec(60)==('development',['current','random','geometry'],[42])
    assert pilot.tier_spec(120)==('confirmation',['current','random','geometry'],[42,314159])
    with pytest.raises(ValueError):pilot.tier_spec(90)

def test_shards_keep_entire_case_seed_method_blocks():
    cases=[dict(id=f'case{i}',phase='confirmation') for i in range(4)]
    all_tasks=pilot.schedule(cases,120,0,1)
    seen=set()
    for shard in range(2):
        tasks=pilot.schedule(cases,120,shard,2)
        for c in {t['case_id'] for t in tasks}:
            assert c not in seen;seen.add(c)
            for seed in [42,314159]:assert {t['method'] for t in tasks if t['case_id']==c and t['seed']==seed}=={'current','random','geometry'}
    assert len(all_tasks)==24 and len(seen)==4

def instance():
    return {'L':30,'W':20,'pieces':[{'id':'p','quantity':1,'vertices':[[0,0],[4,0],[4,2],[0,2]]}]}

def test_valid_late_geometry_is_still_scored_failure(tmp_path,monkeypatch):
    inp=tmp_path/'input.json';inp.write_text(json.dumps(instance()))
    case={'id':'case','path':str(inp),'sha256':hashlib.sha256(inp.read_bytes()).hexdigest()}
    output,_=destroy.warm.native.core.baseline(instance())
    def fake(command,budget,cpus,logfile):
        dest=Path(command[command.index('--output')+1]);dest.write_text(json.dumps(output))
        return {'status':'TIMEOUT','wall_seconds':budget+1,'returncode':0,'cpus':cpus}
    monkeypatch.setattr(pilot,'run_process',fake,raising=False)
    row=pilot.execute(case,20,'current',42,tmp_path/'run',[0,1,2])
    assert not row['accepted'] and row['n']==0 and row['WA']==600
    assert row['execution_status']=='TIMEOUT' and row['output_sha256']

def test_input_drift_and_overwrite_fail_closed(tmp_path):
    inp=tmp_path/'input.json';inp.write_text(json.dumps(instance()))
    case={'id':'case','path':str(inp),'sha256':hashlib.sha256(inp.read_bytes()).hexdigest()}
    inp.write_text(inp.read_text()+' ')
    with pytest.raises(ValueError):pilot.execute(case,20,'current',42,tmp_path/'bad',[0,1,2])
    case['sha256']=hashlib.sha256(inp.read_bytes()).hexdigest();out=tmp_path/'existing';out.mkdir()
    with pytest.raises(FileExistsError):pilot.execute(case,20,'current',42,out,[0,1,2])

def piece():
    return {'id':'p','quantity':1,'vertices':[[0,0],[5,0],[5,1],[2,1],[2,4],[0,4]]}

def test_canonical_geometry_preserves_proper_quarter_rotations_not_mirrors():
    p=piece();q=copy.deepcopy(p);q['vertices']=[[-y+17,x-3] for x,y in p['vertices']]
    q['vertices']=q['vertices'][2:]+q['vertices'][:2]
    assert a.shape_key(p)==a.shape_key(q)
    mirror=copy.deepcopy(p);mirror['vertices']=[[-x,y] for x,y in p['vertices']][::-1]
    assert a.shape_key(p)!=a.shape_key(mirror)
    assert a.shape_key({'radius':3})==a.shape_key({'radius':3,'id':'x'})

def test_kit_hash_ignores_ids_but_separates_changed_demand():
    d={'L':30,'W':20,'pieces':[piece()]};e=copy.deepcopy(d);e['pieces'][0]['id']='new'
    assert a.kit_keys(d)==a.kit_keys(e)
    e['pieces'][0]['quantity']=2
    dk,df=a.kit_keys(d);ek,ef=a.kit_keys(e)
    assert dk!=ek and df==ef

def test_full_original_audit_selects_unchanged_disjoint_cohorts(tmp_path,monkeypatch):
    import sys
    monkeypatch.setattr(sys,'argv',['audit_data.py','--output',str(tmp_path)])
    a.main()
    report=json.loads((tmp_path/'DATA_AUDIT.json').read_text());plan=json.loads((tmp_path/'DATA_PLAN.json').read_text())
    assert report['files']==1000 and not report['invalid'] and report['unique_raw']==1000
    assert len(plan['cases'])==8 and len({c['family_key'] for c in plan['cases']})==8
    assert not {c['id'] for c in plan['cases']} & set(plan['excluded_historical_ids'])
    for case in plan['cases']:assert hashlib.sha256((tmp_path/case['path']).read_bytes()).hexdigest()==case['sha256']
    with pytest.raises(FileExistsError):a.main()

def test_pilot_complete_cli_and_rejudge_seal(tmp_path,monkeypatch):
    import sys
    # Real source freeze and checker qualification, then isolated toy IO.
    frozen=pilot.freeze();pilot.verify_frozen(frozen)
    drift=dict(frozen);drift[next(iter(drift))]='bad'
    with pytest.raises(ValueError):pilot.verify_frozen(drift)
    inp=tmp_path/'input.json';inp.write_text(json.dumps(instance()))
    cases=[dict(id='toy',phase='development',path='input.json',sha256=hashlib.sha256(inp.read_bytes()).hexdigest())]
    (tmp_path/'DATA_PLAN.json').write_text(json.dumps({'cases':cases}))
    (tmp_path/'SOURCE_FREEZE.json').write_text(json.dumps(frozen))
    output,_=destroy.warm.native.core.baseline(instance())
    def fake(command,budget,cpus,logfile):
        Path(command[command.index('--output')+1]).write_text(json.dumps(output));Path(logfile).write_text('fixture')
        return {'status':'OK','wall_seconds':.01,'returncode':0,'effective_affinity':cpus}
    monkeypatch.setattr(pilot,'ROOT',tmp_path);monkeypatch.setattr(pilot,'run_process',fake)
    dest=tmp_path/'results';monkeypatch.setattr(sys,'argv',['pilot.py','--budget','20','--shard','0','--output',str(dest)])
    pilot.main()
    seal=json.loads((dest/'VERIFIED.json').read_text());rows=json.loads((dest/'results.json').read_text())
    assert seal['runs']==4 and seal['accepted']==4 and all(r['accepted'] for r in rows)
    assert seal['manifest_sha256']==hashlib.sha256((dest/'artifact_manifest.json').read_bytes()).hexdigest()
    manifest=json.loads((dest/'artifact_manifest.json').read_text())
    assert set(manifest)|{'artifact_manifest.json','VERIFIED.json'}=={p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()}
    for name,want in manifest.items():assert hashlib.sha256((dest/name).read_bytes()).hexdigest()==want['sha256']
    with pytest.raises(FileExistsError):pilot.main()
