from collections import Counter,defaultdict
import json
from pathlib import Path
import pytest
import bench as b

def plan():return json.loads((Path(__file__).parent/'DATA_PLAN.json').read_text())

def test_exact_predeclared_runs_and_complete_paired_blocks():
    p=plan();shards=[b.make_schedule(p,s,6) for s in range(6)];tasks=sum(shards,[])
    assert len(tasks)==108 and len({(t['case_id'],t['seed'],t['method']) for t in tasks})==108
    locations=defaultdict(set);groups=defaultdict(list)
    for s,batch in enumerate(shards):
        assert len(batch)==18
        for t in batch:locations[t['case_id'],t['seed']].add(s);groups[t['case_id'],t['seed']].append(t['method'])
    assert len(groups)==24 and all(len(v)==1 for v in locations.values())
    assert all(set(v)==set(p['methods'])|({'current'} if k[0]=='needles' else set()) for k,v in groups.items())
    for position in range(4):
        count=Counter([m for m in groups['needles',seed] if m!='current'][position] for seed in p['primary_seeds'])
        assert set(count.values())=={3}
    with pytest.raises(ValueError):b.make_schedule(p,6,6)

def test_hard120_driver_source_gate_and_fresh_output(tmp_path,monkeypatch):
    # Exercise real main/serialization while substituting only timed solver and seal.
    calls=[];gates=[]
    monkeypatch.setattr(b,'gate',lambda:gates.append(True))
    monkeypatch.setattr(b.h,'execute',lambda case,budget,method,seed,folder,cpus:(calls.append((budget,case['id'],method,seed,cpus)) or dict(case_id=case['id'],method=method,seed=seed,accepted=True,n=0,WA=9000000,artifact_dir=folder.name)))
    monkeypatch.setattr(b.h,'seal',lambda folder,rows,plan,budget,shard:b.h.write(folder/'VERIFIED.json',dict(status='PASS',runs=len(rows))))
    out=tmp_path/'new';b.main(['--shard','0','--shards','6','--output',str(out)])
    assert len(calls)==18 and all(c[0]==120 and len(c[4])==3 for c in calls)
    assert len(gates)>=20 and json.loads((out/'VERIFIED.json').read_text())['runs']==18
    with pytest.raises(FileExistsError):b.main(['--shard','0','--shards','6','--output',str(out)])

def test_actual_gate_rejects_modified_source_manifest(tmp_path,monkeypatch):
    frozen=b.freeze();assert frozen and any(n.endswith('/warm.py') for n in frozen)
    monkeypatch.setattr(b,'ROOT',tmp_path)
    (tmp_path/'SOURCE_FREEZE.json').write_text(json.dumps(frozen));b.gate()
    key=next(iter(frozen));frozen[key]='0'*64
    (tmp_path/'SOURCE_FREEZE.json').write_text(json.dumps(frozen))
    with pytest.raises(ValueError):b.gate()
