"""Cloud-only complete collection, exhaustive rejudge and certificate audit."""
import argparse
from collections import Counter
import json
from pathlib import Path
import analysis
import bench

def audit_run(data,run,metrics,method):
    m=bench.matched;incumbent,_=m.warm.native.core.baseline(data)
    incumbent_n=m.warm.native.judge(data,incumbent)['n'];audit=[]
    for index,event in enumerate(metrics.get('attempts',[])):
        full=m.g.ORIGINAL_ENCODE(data,incumbent)
        items=full['bins'][0]['items'] if full['bins'] else []
        initial=json.loads((run/'work'/f'initial_{index}.json').read_text())
        assert event['initial_n']==incumbent_n
        def types(indices):
            assert len(indices)==len(set(indices)) and all(type(i) is int and 0<=i<len(items) for i in indices)
            count=Counter(items[i]['id'] for i in indices)
            return {p['id']:count[i] for i,p in enumerate(data['pieces'])}
        record=dict(attempt=index,incumbent_n=incumbent_n)
        if method=='warm':
            assert initial==full
        else:
            info=metrics['destruction'][index];removed=info['removed'];actual=types(removed)
            expected=json.loads(json.dumps(full))
            if expected['bins']:expected['bins'][0]['items']=[v for i,v in enumerate(items) if i not in set(removed)]
            assert initial==expected
            record.update(removed_by_type=actual,total_removed=len(removed))
            if method=='matched_random':
                ref=types(info['reference_removed'])
                assert actual==ref==info['removed_by_type']==info['reference_removed_by_type'] and info['count_match']
                assert removed==m.sample_matched(full,info['reference_removed'],metrics['seed']+1000000+index)
                record.update(reference_removed_by_type=ref,count_match=True,overlap=info['overlap_with_reference'])
        native=run/'work'/f'native_{index}'/'certificate.json'
        if native.exists():
            candidate=m.warm.native.decode(data,json.loads(native.read_text()));v=m.warm.native.judge(data,candidate)
            if v['valid'] and v['n']>incumbent_n:incumbent,incumbent_n=candidate,v['n']
        assert event['incumbent_n']==incumbent_n
        audit.append(record)
    return audit

def main():
    p=argparse.ArgumentParser();p.add_argument('artifacts',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    h=bench.h;bench.gate();plan=json.loads((bench.ROOT/'DATA_PLAN.json').read_text());cases={c['id']:c for c in plan['cases']}
    a.output.mkdir(parents=True,exist_ok=False);rows=[];diagnostics=[];seals=[]
    for shard in range(plan['shards']):
        folder=a.artifacts/f'matched120_shard{shard}'
        v=json.loads((folder/'VERIFIED.json').read_text());manifest=json.loads((folder/'artifact_manifest.json').read_text());schedule=json.loads((folder/'schedule.json').read_text())
        assert v['status']=='PASS' and v['plan_sha256']==h.sha(bench.ROOT/'DATA_PLAN.json') and v['checker_sha256']==h.EXPECTED_CHECKER
        assert v['manifest_sha256']==h.sha(folder/'artifact_manifest.json')
        tasks=bench.make_schedule(plan,shard,plan['shards'])
        assert schedule['tasks']==tasks and schedule['budget_seconds']==120 and len(schedule['cpus'])==3
        assert schedule['source_freeze']==bench.freeze()
        assert {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}==set(manifest)|{'VERIFIED.json','artifact_manifest.json'}
        for name,want in manifest.items():assert (folder/name).stat().st_size==want['bytes'] and h.sha(folder/name)==want['sha256'],name
        batch=json.loads((folder/'results.json').read_text());assert len(batch)==v['runs']==len(tasks)
        for row,task in zip(batch,tasks):
            assert all(row[k]==task[k] for k in ['case_id','seed','method','block'])
            case=cases[row['case_id']];source=bench.ROOT/case['path'];run=folder/row['artifact_dir'];output=run/'output.json'
            assert row['budget']==120 and row['cpus']==schedule['cpus'] and row['input_sha256']==case['sha256']==h.sha(source)
            assert row['output_sha256']==(h.sha(output) if output.exists() else None)
            indexed=h.check_files(source,output);exhaustive=h.check_files(source,output,exhaustive=True)
            assert all(indexed[k]==exhaustive[k] for k in ['valid','n','WA'])
            execution=json.loads((run/'execution.json').read_text());data=h.load_json_text(source.read_text())
            scored=h.scored_verdict(h.parse_instance(data),exhaustive,execution)
            assert all(row[k]==value for k,value in scored.items())
            dest=a.output/'judges'/folder.name;dest.mkdir(parents=True,exist_ok=True)
            h.write(dest/(run.name+'.json'),dict(indexed=indexed,exhaustive=exhaustive,execution_status=execution['status'],scored=scored))
            metrics_path=run/'output.metrics.json';metrics=json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
            audit=audit_run(data,run,metrics,row['method']) if execution['status']=='OK' else []
            first=metrics.get('attempts',[{}])[0];native0=run/'work/native_0';command_path=native0/'command.json'
            diagnostics.append(dict(case_id=row['case_id'],seed=row['seed'],method=row['method'],
                native_calls=len(metrics.get('attempts',[])),native_errors=[event['error'] for event in metrics.get('attempts',[]) if 'error' in event],
                first_target=first.get('target_n'),first_cap=first.get('seconds'),first_seed=first.get('seed'),
                first_native_instance_sha256=h.sha(native0/'instance.json') if (native0/'instance.json').exists() else None,
                native_executable=Path(json.loads(command_path.read_text())[0]).name if command_path.exists() else None,
                certificate_audit=audit,hook_seconds=sum(d.get('seconds',0) for d in metrics.get('destruction',[])),origin_shard=folder.name,origin_run=run.name))
            rows.append(dict(row,origin_shard=folder.name))
        seals.append(dict(shard=shard,seal=v,cpu_model=schedule['cpu_model'],python=schedule['python'],packages=schedule['packages']))
    blocks=[]
    for case in [plan['primary_case']]+plan['control_cases']:
        seeds=plan['primary_seeds'] if case==plan['primary_case'] else plan['control_seeds']
        for seed in seeds:
            group=[d for d in diagnostics if d['case_id']==case and d['seed']==seed]
            by_method={d['method']:d for d in group}
            keys=['first_target','first_cap','first_seed','first_native_instance_sha256','native_executable']
            matched=all(len({d[k] for d in group})==1 for k in keys) and all(d['native_executable']=='warm_runner' for d in group)
            geometry=by_method['geometry']['certificate_audit'];random=by_method['matched_random']['certificate_audit']
            composition_match=bool(geometry and random) and geometry[0]['removed_by_type']==random[0]['reference_removed_by_type']
            blocks.append(dict(case_id=case,seed=seed,first_native_controls_matched=matched,first_cross_run_reference_composition_match=composition_match))
    summary=analysis.summarize(rows,plan)
    summary.update(first_call_blocks_matched=sum(b['first_native_controls_matched'] for b in blocks),first_cross_run_composition_matches=sum(b['first_cross_run_reference_composition_match'] for b in blocks),first_call_blocks=len(blocks),native_attempt_errors=sum(len(d['native_errors']) for d in diagnostics),
        matched_events_audited=sum(len(d['certificate_audit']) for d in diagnostics if d['method']=='matched_random'))
    for name,obj in [('SUMMARY.json',summary),('ROWS.json',rows),('DIAGNOSTICS.json',diagnostics),('FIRST_CALL_CONTROLS.json',blocks),('SOURCE_SEALS.json',seals)]:h.write(a.output/name,obj)
    inventory={p.relative_to(a.output).as_posix():dict(bytes=p.stat().st_size,sha256=h.sha(p)) for p in a.output.rglob('*') if p.is_file()}
    h.write(a.output/'COLLECTION_MANIFEST.json',inventory)
    print(json.dumps(summary),flush=True)

if __name__=='__main__':main()
