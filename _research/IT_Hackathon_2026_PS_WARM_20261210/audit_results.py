"""Independently rejudge immutable completed shards and seal collection manifests."""
import argparse
import json
from pathlib import Path
import time
import experiment as exp
from checker import check_files,parse_instance,load_json_text
from benchmark_fair import scored_verdict

ROOT=Path(__file__).resolve().parent

def audit(phase,shard):
    plan=json.loads((ROOT/'PLAN.json').read_text());exp.verify(plan)
    folder=ROOT/'artifacts'/phase/f'shard_{shard}'
    complete=json.loads((folder/'COMPLETED.json').read_text())
    assert complete['results_sha256']==exp.sha(folder/'results.json')
    rows=json.loads((folder/'results.json').read_text());schedule=json.loads((folder/'schedule.json').read_text())
    assert len(rows)==complete['runs']==len(schedule['schedule'])
    key=lambda r:(r['case_id'],r['seed'],r['method'])
    assert len({key(r) for r in rows})==len(rows)
    assert {key(r) for r in rows}=={key(r) for r in schedule['schedule']}
    cases={c['id']:c for c in plan['cases']};start=time.perf_counter()
    for r in rows:
        case=cases[r['case_id']];assert exp.sha(case['path'])==case['sha256']==r['input_sha256']
        target=folder/r['case_id']/f"seed_{r['seed']}"/r['method']
        output=target/'output.json';digest=exp.sha(output) if output.exists() else None
        assert digest==r['output_sha256']
        execution=json.loads((target/'execution.json').read_text())
        assert execution['budget_seconds']==r['budget_seconds']==120
        assert len(execution['effective_affinity'])==3 and execution['effective_affinity']==r['cpus']
        verdict=check_files(case['path'],output)
        instance=parse_instance(load_json_text(Path(case['path']).read_text()))
        score=scored_verdict(instance,verdict,execution)
        for k,v in score.items():assert abs(v-r[k])<1e-6 if isinstance(v,float) else v==r[k],(key(r),k)
        if execution['status']=='OK':assert execution['wall_seconds']<=120
    excluded={'artifact_manifest.json','VERIFIED.json'}
    manifest={str(p.relative_to(folder)):dict(bytes=p.stat().st_size,sha256=exp.sha(p)) for p in sorted(folder.rglob('*'))
              if p.is_file() and p.name not in excluded}
    exp.write(folder/'artifact_manifest.json',manifest)
    report=dict(status='PASS',phase=phase,shard=shard,runs=len(rows),accepted=sum(r['accepted'] for r in rows),
                results_sha256=exp.sha(folder/'results.json'),manifest_sha256=exp.sha(folder/'artifact_manifest.json'),
                files=len(manifest),bytes=sum(v['bytes'] for v in manifest.values()),max_wall=max(r['wall_seconds'] for r in rows),
                plan_sha256=exp.sha(ROOT/'PLAN.json'),checker_sha256=exp.sha(exp.warm.native.JUDGE/'checker.py'),
                rejudge_seconds=time.perf_counter()-start)
    exp.write(folder/'VERIFIED.json',report);print(json.dumps(report),flush=True)

def summarize(phase,shards):
    rows=[];verification=[]
    for i in range(shards):
        folder=ROOT/'artifacts'/phase/f'shard_{i}'
        verified=json.loads((folder/'VERIFIED.json').read_text())
        assert verified['status']=='PASS' and verified['results_sha256']==exp.sha(folder/'results.json')
        assert verified['plan_sha256']==exp.sha(ROOT/'PLAN.json')
        verification.append(verified);rows.extend(json.loads((folder/'results.json').read_text()))
    key=lambda r:(r['case_id'],r['seed'],r['method']);assert len({key(r) for r in rows})==len(rows)
    methods=sorted({r['method'] for r in rows});stats={};comparisons={}
    plan=json.loads((ROOT/'PLAN.json').read_text())
    cases=[c for c in plan['cases'] if (c['phase']=='development')==(phase=='development')]
    expected_methods=exp.DEV_METHODS if phase=='development' else json.loads((ROOT/'SELECTED.json').read_text())['methods']
    assert {key(r) for r in rows}=={(c['id'],s,m) for c in cases for s in exp.SEEDS for m in expected_methods}
    for seed in exp.SEEDS+[None]:
        seed_key='pooled' if seed is None else str(seed)
        selected=[r for r in rows if seed is None or r['seed']==seed]
        stats[seed_key]={}
        for m in methods:
            group=[r for r in selected if r['method']==m]
            stats[seed_key][m]=dict(runs=len(group),accepted=sum(r['accepted'] for r in group),
                                   sum_WA=sum(r['WA'] for r in group),mean_utilization=sum(r['utilization'] for r in group)/len(group),
                                   mean_wall=sum(r['wall_seconds'] for r in group)/len(group),max_wall=max(r['wall_seconds'] for r in group))
        comparisons[seed_key]={}
        for reference in ['current','ladder_cold']:
            if reference not in methods:continue
            ref={(r['case_id'],r['seed']):r for r in selected if r['method']==reference}
            for m in methods:
                if m==reference:continue
                other={(r['case_id'],r['seed']):r for r in selected if r['method']==m};assert set(ref)==set(other)
                deltas=[other[k]['n']-ref[k]['n'] for k in ref]
                base=sum(r['WA'] for r in ref.values());candidate=sum(r['WA'] for r in other.values())
                comparisons[seed_key][m+'_vs_'+reference]=dict(wins=sum(d>0 for d in deltas),ties=sum(d==0 for d in deltas),losses=sum(d<0 for d in deltas),
                    waste_reduction_percent=100*(base-candidate)/base if base else 0,
                    accepted=all(r['accepted'] for r in other.values()),delta_total_kits=sum(deltas))
    passing=[]
    if phase=='main':
        for m in methods:
            if m=='current':continue
            by_seed=[comparisons[str(s)][m+'_vs_current'] for s in exp.SEEDS]
            accepted=all(r['accepted'] for r in rows if r['method'] in [m,'current'])
            if accepted and all(c['accepted'] and c['waste_reduction_percent']>0 and c['wins']>c['losses'] and c['losses']<=3 for c in by_seed):passing.append(m)
    recommended=min(passing,key=lambda m:stats['pooled'][m]['sum_WA']) if passing else 'current'
    result=dict(status='PASS',phase=phase,runs=len(rows),unique_inputs=len({r['case_id'] for r in rows}),seeds=exp.SEEDS,
                stats=stats,comparisons=comparisons,passing_candidates=passing,recommended=recommended,verification=verification,
                limitation='Historical tuning/replication cohort; three seeds are repeated inputs. Compatible pinned-source Linux build, not the previous Windows binary. No claim of global optimum or unseen generalization.')
    exp.write(ROOT/'artifacts'/f'{phase}_summary.json',result)
    lines=[f'# {phase}: paired native baseline and warm-start results','',f"{len(rows)} runs; {result['unique_inputs']} unique historical inputs; seeds {exp.SEEDS}. Checker unchanged, external hard120, three logical CPUs.",'',
           '| Method | Accepted | Summed WA | Mean use | Mean/max wall |','|---|---:|---:|---:|---:|']
    for m,s in stats['pooled'].items():lines.append(f"| {m} | {s['accepted']}/{s['runs']} | {s['sum_WA']:.3f} | {s['mean_utilization']:.2%} | {s['mean_wall']:.2f}/{s['max_wall']:.2f}s |")
    lines += ['','| Root seed | Method vs current | W/T/L | Waste reduction |','|---|---|---:|---:|']
    for seed in exp.SEEDS:
        for m in methods:
            if m=='current':continue
            c=comparisons[str(seed)][m+'_vs_current'];lines.append(f"| {seed} | {m} | {c['wins']}/{c['ties']}/{c['losses']} | {c['waste_reduction_percent']:.3f}% |")
    c=comparisons['pooled'].get('ladder_warm_vs_ladder_cold')
    if c:lines += ['',f"Matched warm vs cold, pooled: {c['wins']}/{c['ties']}/{c['losses']}; waste reduction {c['waste_reduction_percent']:.3f}%."]
    if phase=='main':lines += ['',f'Recommended on this benchmark: **{recommended}**. Passing predeclared gates: {passing}.']
    lines += ['',result['limitation'],'','Infrastructure-only initial release-startup pilot is retained separately and excluded.']
    (ROOT/f'{phase.upper()}_RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(json.dumps({k:result[k] for k in ['status','phase','runs','unique_inputs','passing_candidates','recommended']}),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','summarize']);p.add_argument('--phase',choices=['development','main'],required=True)
    p.add_argument('--shard',type=int,default=0);p.add_argument('--shards',type=int,default=1);args=p.parse_args()
    if args.action=='audit':audit(args.phase,args.shard)
    else:summarize(args.phase,args.shards)

if __name__=='__main__':main()
