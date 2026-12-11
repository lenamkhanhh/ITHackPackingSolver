"""Verify six sealed collections, exhaustively rejudge and summarize on Kaggle."""
import argparse
import json
from pathlib import Path
import analysis
import bench

def main():
    p=argparse.ArgumentParser();p.add_argument('artifacts',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    h=bench.h;bench.gate();plan=json.loads((bench.ROOT/'DATA_PLAN.json').read_text());cases={c['id']:c for c in plan['cases']}
    for n,want in json.loads((bench.ROOT/'ANALYSIS_FREEZE.json').read_text()).items():assert h.sha(bench.ROOT/n)==want,n
    a.output.mkdir(parents=True,exist_ok=False);rows=[];diagnostics=[];seals=[]
    for shard in range(plan['shards']):
        folder=a.artifacts/f'ablation120_shard{shard}';v=json.loads((folder/'VERIFIED.json').read_text())
        manifest=json.loads((folder/'artifact_manifest.json').read_text());schedule=json.loads((folder/'schedule.json').read_text())
        assert v['status']=='PASS' and v['plan_sha256']==h.sha(bench.ROOT/'DATA_PLAN.json') and v['checker_sha256']==h.EXPECTED_CHECKER
        assert v['manifest_sha256']==h.sha(folder/'artifact_manifest.json')
        assert schedule['tasks']==bench.make_schedule(plan,shard,plan['shards']) and schedule['budget_seconds']==120 and schedule['cpus']==[0,1,2]
        assert schedule['source_freeze']==json.loads((bench.ROOT/'SOURCE_FREEZE.json').read_text())
        assert {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}==set(manifest)|{'VERIFIED.json','artifact_manifest.json'}
        for n,want in manifest.items():assert (folder/n).stat().st_size==want['bytes'] and h.sha(folder/n)==want['sha256'],n
        batch=json.loads((folder/'results.json').read_text());assert len(batch)==v['runs']==18
        for row in batch:
            case=cases[row['case_id']];source=bench.ROOT/case['path'];run=folder/row['artifact_dir'];output=run/'output.json'
            assert row['budget']==120 and row['cpus']==[0,1,2] and row['input_sha256']==case['sha256']==h.sha(source)
            assert row['output_sha256']==(h.sha(output) if output.exists() else None)
            indexed=h.check_files(source,output);full=h.check_files(source,output,exhaustive=True)
            assert indexed['valid']==full['valid'] and indexed['n']==full['n'] and indexed['WA']==full['WA']
            instance=h.parse_instance(h.load_json_text(source.read_text()));execution=json.loads((run/'execution.json').read_text())
            score=h.scored_verdict(instance,full,execution);assert all(row[k]==value for k,value in score.items())
            dest=a.output/'judges'/folder.name;dest.mkdir(parents=True,exist_ok=True)
            h.write(dest/(row['artifact_dir']+'.json'),dict(indexed=indexed,exhaustive=full,execution_status=execution['status'],scored=score))
            metrics_path=run/'output.metrics.json';m=json.loads(metrics_path.read_text()) if metrics_path.exists() else {};attempts=m.get('attempts',[])
            first=attempts[0] if attempts else {};native0=run/'work/native_0'
            command=json.loads((native0/'command.json').read_text()) if (native0/'command.json').exists() else None
            composition=[];data=h.load_json_text(source.read_text())
            for i,event in enumerate(attempts):
                initial=run/'work'/f'initial_{i}.json'
                if initial.exists():
                    removed=analysis.removed_types(data,event['initial_n'],json.loads(initial.read_text()))
                    if row['method'] in ['random','geometry']:assert sum(removed.values())==len(m['destruction'][i]['removed'])
                    composition.append(dict(attempt=i,removed_by_type=removed,total_removed=sum(removed.values())))
            diagnostics.append(dict(case_id=row['case_id'],seed=row['seed'],method=row['method'],baseline_n=m.get('baseline_n'),n=row['n'],
                native_calls=len(attempts),requested_native_seconds=sum(t['seconds'] for t in attempts),native_invocation_wall_seconds=sum(t.get('worker_seconds',0) for t in attempts),
                first_target=first.get('target_n'),first_cap=first.get('seconds'),first_seed=first.get('seed'),first_n=first.get('validation',{}).get('n'),first_worker_seconds=first.get('worker_seconds'),
                first_initial_items=first.get('diagnostics',{}).get('initial_items'),first_initial_supplied=first.get('diagnostics',{}).get('initial_supplied'),
                first_native_instance_sha256=h.sha(native0/'instance.json') if (native0/'instance.json').exists() else None,
                native_executable=Path(command[0]).name if command else None,incumbent_sequence=[t['incumbent_n'] for t in attempts],
                destruction_events=len(m.get('destruction',[])),removed_counts=[len(d['removed']) for d in m.get('destruction',[])],
                poses_tested=[d.get('poses_tested',0) for d in m.get('destruction',[])],reported_hook_seconds=sum(d.get('seconds',0) for d in m.get('destruction',[])),
                removal_composition=composition,
                native_errors=[t['error'] for t in attempts if 'error' in t],origin_shard=folder.name,origin_run=run.name))
            rows.append(dict(row,origin_shard=folder.name));
        seals.append(dict(shard=shard,seal=v,cpu_model=schedule['cpu_model']))
    # First native target, cap, seed and instance must match inside every completed four-method block.
    first_blocks=[]
    for case in plan['cases']:
        seeds=plan['primary_seeds'] if case['id']==plan['primary_case'] else plan['control_seeds']
        for seed in seeds:
            block=[d for d in diagnostics if d['case_id']==case['id'] and d['seed']==seed and d['method'] in plan['methods']]
            keys=['baseline_n','first_target','first_cap','first_seed','first_native_instance_sha256','native_executable']
            ok=all(len({d[k] for d in block})==1 for k in keys) and all(d['native_executable']=='warm_runner' for d in block)
            first_blocks.append(dict(case_id=case['id'],seed=seed,matched=ok,details={d['method']:dict({k:d[k] for k in keys+['first_n','first_worker_seconds','first_initial_items','first_initial_supplied']},first_removed_types=d['removal_composition'][0]['removed_by_type'] if d['removal_composition'] else {}) for d in block}))
    summary=analysis.summarize(rows,plan)
    summary.update(first_call_blocks_matched=sum(b['matched'] for b in first_blocks),first_call_blocks=len(first_blocks),native_attempt_errors=sum(len(d['native_errors']) for d in diagnostics))
    for name,obj in [('SUMMARY.json',summary),('ROWS.json',rows),('DIAGNOSTICS.json',diagnostics),('FIRST_CALL_CONTROLS.json',first_blocks),('SOURCE_SEALS.json',seals)]:h.write(a.output/name,obj)
    files={p.relative_to(a.output).as_posix():dict(bytes=p.stat().st_size,sha256=h.sha(p)) for p in a.output.rglob('*') if p.is_file()}
    h.write(a.output/'COLLECTION_MANIFEST.json',files)
    print(json.dumps(dict(runs=summary['runs'],accepted=summary['accepted'],primary_methods=summary['primary_methods'],contrasts=summary['primary_contrasts'],first_call_blocks_matched=summary['first_call_blocks_matched'])),flush=True)

if __name__=='__main__':main()
