"""Read-only progress for complete evaluation pairs; never launch or tune a solver."""
import argparse
import json
from pathlib import Path
from summarize import stats

ROOT=Path(__file__).parent.resolve()

def main():
    p=argparse.ArgumentParser();p.add_argument('--phase',choices=['main','stability'],default='main');a=p.parse_args()
    path=ROOT/'artifacts'/a.phase/'results.json'
    if not path.exists():print(json.dumps(dict(phase=a.phase,runs=0)));return
    rows=json.loads(path.read_text());pairs={}
    for row in rows:
        if a.phase=='main' and row['dataset_phase']=='development':continue
        pairs.setdefault(row['case_id'],[]).append(row)
    completed=[r for pair in pairs.values() if len(pair)==2 for r in pair]
    report=dict(phase=a.phase,runs=len(rows),accepted=sum(r['accepted'] for r in rows),
                completed_evaluation_pairs=len(completed)//2)
    if completed:report['paired_so_far']=stats(completed)
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
