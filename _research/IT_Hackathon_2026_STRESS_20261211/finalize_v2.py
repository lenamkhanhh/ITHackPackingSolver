"""Verify provenance, discard affected v1 runs, rejudge and seal final v2 tables."""
import argparse
import json
from pathlib import Path
import shutil
import corpus
import run_v2
import stress_run as legacy

def verify_shard(folder,plan_sha):
    seal=json.loads((folder/'VERIFIED.json').read_text());manifest=json.loads((folder/'artifact_manifest.json').read_text())
    assert seal['status']=='PASS' and seal['plan_sha256']==plan_sha and seal['manifest_sha256']==corpus.sha(folder/'artifact_manifest.json')
    assert {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}==set(manifest)|{'VERIFIED.json','artifact_manifest.json'}
    for name,want in manifest.items():assert (folder/name).stat().st_size==want['bytes'] and corpus.sha(folder/name)==want['sha256'],name
    rows=json.loads((folder/'results.json').read_text());assert len(rows)==seal['runs']
    schedule=json.loads((folder/'schedule.json').read_text())
    expected=json.loads((run_v2.ROOT/'SOURCE_FREEZE.json').read_text())
    # All old algorithm/binary/checker/harness identities must remain exact.
    for key,want in expected.items():
        if any('/'+stage+'/' in key for stage in ['IT_Hackathon_2026_PS_GEOM_20261210','IT_Hackathon_2026_PS_WARM_20261210','IT_Hackathon_2026_PS_DEEP_20261210','IT_Hackathon_2026_FIT_FIX_20261210','IT_Hackathon_2026_CHECKER_20261210']):
            assert schedule['source_freeze'][key]==want,key
    return rows,seal

def main():
    p=argparse.ArgumentParser();p.add_argument('artifacts',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    run_v2.gate();plan=json.loads((run_v2.ROOT/'DATA_PLAN.json').read_text());cases={c['id']:c for c in plan['cases']};changed=set(plan['corrected_cases'])
    origins={};excluded=[];proofs=[]
    for folder in sorted(a.artifacts.glob('stress120_shard*')):
        rows,seal=verify_shard(folder,corpus.sha(legacy.ROOT/'DATA_PLAN.json'));proofs.append(dict(folder=folder.name,seal=seal))
        for row in rows:
            if row['case_id'] in changed:excluded.append(dict(case_id=row['case_id'],seed=row['seed'],method=row['method'],origin=folder.name,reason='v1 input precision exceeds statement limit'));continue
            key=(row['case_id'],row['seed'],row['method']);assert key not in origins;origins[key]=(row,folder,seal,1)
    assert len(origins)==36 and len(excluded)==12
    for folder in sorted(a.artifacts.glob('stress_v2_*')):
        rows,seal=verify_shard(folder,corpus.sha(run_v2.ROOT/'DATA_PLAN.json'));proofs.append(dict(folder=folder.name,seal=seal))
        for row in rows:
            assert row['case_id'] in changed
            key=(row['case_id'],row['seed'],row['method']);assert key not in origins;origins[key]=(row,folder,seal,2)
    expected={(c['id'],s,m) for c in plan['cases'] for s in plan['seeds'] for m in plan['methods']}
    assert set(origins)==expected and len(origins)==48
    a.output.mkdir(parents=True,exist_ok=False);h=legacy.harness;h.ROOT=run_v2.ROOT;lineage=[]
    for shard in range(4):
        folder=a.output/f'stress120_shard{shard}';folder.mkdir();rows=[];tasks=legacy.make_schedule(plan['cases'],shard,4)
        h.write(folder/'schedule.json',dict(tasks=tasks,budget_seconds=120,source_freeze=json.loads((run_v2.ROOT/'SOURCE_FREEZE.json').read_text()),
            note='Canonical rejudged collection: 36 byte-identical original input runs plus 12 corrective runs; no new solver execution'))
        for i,t in enumerate(tasks):
            source_row,origin,seal,version=origins[t['case_id'],t['seed'],t['method']];case=cases[t['case_id']]
            assert source_row['input_sha256']==case['sha256'] and source_row['budget']==120 and source_row['cpus']==[0,1,2]
            source=origin/source_row['artifact_dir'];dest=folder/f"{i:02d}_{t['case_id']}_{t['seed']}_{t['method']}";shutil.copytree(source,dest)
            output=dest/'output.json';assert corpus.sha(output)==source_row['output_sha256']
            inp=run_v2.ROOT/case['path'];indexed=h.check_files(inp,output);full=h.check_files(inp,output,exhaustive=True)
            assert indexed['valid']==full['valid'] and indexed['n']==full['n'] and indexed['WA']==full['WA']
            score=h.scored_verdict(h.parse_instance(h.load_json_text(inp.read_text())),full,json.loads((dest/'execution.json').read_text()))
            assert score['accepted']==source_row['accepted'] and score['n']==source_row['n']
            if case['optimal_n'] is not None:assert score['n']<=case['optimal_n'],'QUARANTINE: exceeds proved optimum'
            row=dict(source_row);row.update(score,artifact_dir=dest.name,origin_version=version,origin_shard=origin.name,origin_run=source_row['artifact_dir'],origin_manifest_sha256=seal['manifest_sha256'])
            h.write(dest/'origin_row.json',source_row);h.write(dest/'row.json',row);h.write(dest/'exhaustive_final_judge.json',full)
            rows.append(row);lineage.append(dict(case_id=row['case_id'],seed=row['seed'],method=row['method'],origin_version=version,origin_shard=origin.name,origin_run=source_row['artifact_dir'],input_sha256=row['input_sha256'],output_sha256=row['output_sha256']))
        h.save_rows(folder,rows);h.seal(folder,rows,plan,120,shard)
    h.write(a.output/'LINEAGE.json',dict(status='PASS',final_runs=48,retained_byte_identical_v1=36,fresh_corrective_v2=12,excluded_v1=excluded,origins=lineage,source_seals=proofs,checker_sha256=h.EXPECTED_CHECKER,
        review='Final input format gate and indexed/exhaustive output rejudge; original deadlines and execution statuses preserved; no output salvage'))
    print(json.dumps(dict(status='PASS',final_runs=48,retained_v1=36,fresh_v2=12,excluded_v1=12)),flush=True)

if __name__=='__main__':main()
