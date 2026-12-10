"""Analyze complete sealed stress shards on Kaggle; no solver calls or tuning."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import mean

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('artifacts',type=Path);p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    plan=json.loads(a.plan.read_text());by_case={c['id']:c for c in plan['cases']};rows=[];seals=[];diagnostics=[]
    for folder in sorted(a.artifacts.glob('stress120_shard*')):
        verified=json.loads((folder/'VERIFIED.json').read_text());manifest=json.loads((folder/'artifact_manifest.json').read_text())
        assert verified['status']=='PASS' and verified['plan_sha256']==sha(a.plan) and verified['manifest_sha256']==sha(folder/'artifact_manifest.json')
        actual={f.relative_to(folder).as_posix() for f in folder.rglob('*') if f.is_file()}
        assert actual==set(manifest)|{'VERIFIED.json','artifact_manifest.json'}
        for name,want in manifest.items():assert (folder/name).stat().st_size==want['bytes'] and sha(folder/name)==want['sha256'],name
        batch=json.loads((folder/'results.json').read_text());assert len(batch)==verified['runs'];rows.extend(batch);seals.append(verified)
        for r in batch:
            metrics_path=folder/r['artifact_dir']/'output.metrics.json';metrics=json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
            diagnostics.append(dict(case_id=r['case_id'],seed=r['seed'],method=r['method'],native_calls=len(metrics.get('attempts',[])),
                native_errors=[v['error'] for v in metrics.get('attempts',[]) if 'error' in v],destruction_calls=len(metrics.get('destruction',[])),
                baseline_n=metrics.get('baseline_n'),target_sequence=[v.get('target_n') for v in metrics.get('attempts',[])]))
    assert len(seals)==4 and len(rows)==48
    expected={(c['id'],s,m) for c in plan['cases'] for s in plan['seeds'] for m in plan['methods']}
    actual={(r['case_id'],r['seed'],r['method']) for r in rows};assert actual==expected and len(actual)==len(rows)
    for r in rows:
        c=by_case[r['case_id']];assert r['budget']==120 and r['cpus']==[0,1,2] and r['input_sha256']==c['sha256']
        if c['optimal_n'] is not None:assert r['n']<=c['optimal_n'],'QUARANTINE: solver/checker exceeds analytic upper bound'
    index={(r['case_id'],r['seed'],r['method']):r for r in rows}
    def compare(case_ids):
        pairs=[(index[c,s,'geometry'],index[c,s,'current']) for c in sorted(case_ids) for s in plan['seeds']]
        return dict(pairs=len(pairs),WA_change_percent=100*(sum(g['WA'] for g,b in pairs)/sum(b['WA'] for g,b in pairs)-1),
            wins=sum(g['n']>b['n'] for g,b in pairs),ties=sum(g['n']==b['n'] for g,b in pairs),losses=sum(g['n']<b['n'] for g,b in pairs))
    methods={}
    for m in plan['methods']:
        subset=[r for r in rows if r['method']==m];known=[r for r in subset if by_case[r['case_id']]['optimal_n'] is not None]
        methods[m]=dict(runs=len(subset),accepted=sum(r['accepted'] for r in subset),mean_WA=mean(r['WA'] for r in subset),
            mean_wall_seconds=mean(r['wall_seconds'] for r in subset),max_wall_seconds=max(r['wall_seconds'] for r in subset),
            analytic_runs=len(known),analytic_optimum_attained=sum(r['accepted'] and r['n']==by_case[r['case_id']]['optimal_n'] for r in known),
            below_known_witness=[dict(case_id=r['case_id'],seed=r['seed'],n=r['n'],witness_n=by_case[r['case_id']]['witness_n']) for r in subset if r['n']<by_case[r['case_id']]['witness_n']],
            execution_statuses=dict(Counter(r['execution_status'] for r in subset)))
    per_case=[]
    for c in plan['cases']:
        per_case.append(dict(id=c['id'],optimal_n=c['optimal_n'],witness_n=c['witness_n'],comparison=compare([c['id']]),
            counts={m:[index[c['id'],s,m]['n'] for s in plan['seeds']] for m in plan['methods']}))
    summary=dict(runs=len(rows),accepted=sum(r['accepted'] for r in rows),all_cases=compare(by_case),
        unknown_optimum=compare([c['id'] for c in plan['cases'] if c['optimal_n'] is None]),methods=methods,per_case=per_case,diagnostics=diagnostics,seals=seals,
        limitations='Constructed stress cases, two seeds; no distribution-wide/SOTA claim; strict unchanged internal checker, not BTC certification.')
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/'SUMMARY.json').write_text(json.dumps(summary,indent=2));(a.output/'ROWS.json').write_text(json.dumps(rows,indent=2))
    print(json.dumps({k:v for k,v in summary.items() if k not in ['diagnostics','seals','per_case']}),flush=True)

if __name__=='__main__':main()
