"""Postprocess sealed Kaggle pilot shards; no solver execution or parameter tuning."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
from statistics import mean

def main():
    p=argparse.ArgumentParser();p.add_argument('artifacts',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    rows=[];diagnostics=[];seals=[]
    for folder in sorted(a.artifacts.glob('geom*_shard*')):
        seal=json.loads((folder/'VERIFIED.json').read_text());manifest=json.loads((folder/'artifact_manifest.json').read_text())
        assert seal['manifest_sha256']==hashlib.sha256((folder/'artifact_manifest.json').read_bytes()).hexdigest()
        for name,want in manifest.items():assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==want['sha256'],name
        batch=json.loads((folder/'results.json').read_text());assert len(batch)==seal['runs'];rows.extend(batch);seals.append(seal)
        for row in batch:
            metrics=json.loads((folder/row['artifact_dir']/'output.metrics.json').read_text())
            events=metrics.get('destruction',[])
            diagnostics.append(dict(budget=row['budget'],case_id=row['case_id'],seed=row['seed'],method=row['method'],
                native_calls=len(metrics.get('attempts',[])),destruction_calls=len(events),
                destruction_seconds=sum(e.get('seconds',0) for e in events),
                poses_tested=sum(e.get('poses_tested',0) for e in events),
                removed_items=sum(len(e.get('removed',[])) for e in events),
                native_errors=[v['error'] for v in metrics.get('attempts',[]) if 'error' in v]))
    keys=[(r['budget'],r['case_id'],r['seed'],r['method']) for r in rows];assert len(keys)==len(set(keys))
    table=[]
    for budget in sorted({r['budget'] for r in rows}):
        tier=[r for r in rows if r['budget']==budget];base={(r['case_id'],r['seed']):r for r in tier if r['method']=='current'}
        for method in ['current','warm','random','geometry']:
            sample=[r for r in tier if r['method']==method]
            if not sample:continue
            assert {(r['case_id'],r['seed']) for r in sample}==set(base)
            pairs=[(r,base[r['case_id'],r['seed']]) for r in sample]
            table.append(dict(budget=budget,method=method,runs=len(sample),accepted=sum(r['accepted'] for r in sample),
                mean_n=mean(r['n'] for r in sample),mean_WA=mean(r['WA'] for r in sample),
                WA_change_percent=100*(sum(r['WA'] for r in sample)/sum(b['WA'] for r,b in pairs)-1),
                wins=sum(r['n']>b['n'] for r,b in pairs),ties=sum(r['n']==b['n'] for r,b in pairs),losses=sum(r['n']<b['n'] for r,b in pairs),
                mean_wall_seconds=mean(r['wall_seconds'] for r in sample),max_wall_seconds=max(r['wall_seconds'] for r in sample)))
    a.output.mkdir(parents=True,exist_ok=False)
    summary=dict(runs=len(rows),accepted=sum(r['accepted'] for r in rows),table=table,diagnostics=diagnostics,seals=seals,
        scope='Four development and four separate confirmation inputs; 120s confirmation has two seeds. Pilot, not a stable distribution-wide win claim.')
    (a.output/'SUMMARY.json').write_text(json.dumps(summary,indent=2))
    (a.output/'ROWS.json').write_text(json.dumps(rows,indent=2))
    print(json.dumps(dict(runs=len(rows),accepted=summary['accepted'],table=table)),flush=True)

if __name__=='__main__':main()
