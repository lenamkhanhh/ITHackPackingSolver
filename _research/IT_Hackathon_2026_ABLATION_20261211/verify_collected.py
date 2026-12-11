"""Local file-IO verification only; geometric judging/statistics ran on Kaggle."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[2]
STAGE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 final=STAGE/'remote_reports/ablation_final';manifest=json.loads((final/'COLLECTION_MANIFEST.json').read_text())
 assert {p.relative_to(final).as_posix() for p in final.rglob('*') if p.is_file()}==set(manifest)|{'COLLECTION_MANIFEST.json'}
 for n,w in manifest.items():assert (final/n).stat().st_size==w['bytes'] and sha(final/n)==w['sha256'],n
 plan=json.loads((STAGE/'DATA_PLAN.json').read_text());rows=json.loads((final/'ROWS.json').read_text());summary=json.loads((final/'SUMMARY.json').read_text())
 expected={(c,s,m) for c in [plan['primary_case']]+plan['control_cases'] for s in (plan['primary_seeds'] if c==plan['primary_case'] else plan['control_seeds']) for m in (plan['methods']+(['current'] if c==plan['primary_case'] else []))}
 assert len(rows)==108 and {(r['case_id'],r['seed'],r['method']) for r in rows}==expected
 for row in rows:
  raw=STAGE/'artifacts'/row['origin_shard']/row['artifact_dir']
  assert row['budget']==120 and row['cpus']==[0,1,2] and sha(raw/'output.json')==row['output_sha256']
  original=json.loads((raw/'row.json').read_text());assert set(row)==set(original)|{'block','origin_shard'}
  assert all(row[k]==v for k,v in original.items())
  schedule=json.loads((raw.parent/'schedule.json').read_text())['tasks']
  task=next(t for t in schedule if (t['case_id'],t['seed'],t['method'])==(row['case_id'],row['seed'],row['method']))
  assert row['block']==task['block']
  judge=json.loads((final/'judges'/row['origin_shard']/(row['artifact_dir']+'.json')).read_text())
  assert all(row[k]==v for k,v in judge['scored'].items()) and judge['indexed']['valid']==judge['exhaustive']['valid']
 for n,w in json.loads((STAGE/'SOURCE_FREEZE.json').read_text()).items():assert sha(ROOT/n)==w,n
 for n,w in json.loads((STAGE/'ANALYSIS_FREEZE.json').read_text()).items():assert sha(STAGE/n)==w,n
 checker=ROOT/'_research/IT_Hackathon_2026_CHECKER_20261210/checker.py'
 assert sha(checker)=='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b'
 collections=[json.loads((STAGE/'remote_reports'/f'collection{i}.json').read_text()) for i in range(6)]
 assert all(c['status']=='PASS' and c['runs']==18 and c['plan_sha256']==sha(STAGE/'DATA_PLAN.json') for c in collections)
 result=dict(status='PASS',runs=108,accepted=summary['accepted'],primary_runs=60,controls=48,raw_collections=6,
  raw_files=sum(c['files'] for c in collections),raw_bytes=sum(c['bytes'] for c in collections),
  final_report_files=len(manifest)+1,final_manifest_sha256=sha(final/'COLLECTION_MANIFEST.json'),checker_sha256=sha(checker),
  plan_sha256=sha(STAGE/'DATA_PLAN.json'),first_call_blocks_matched=summary['first_call_blocks_matched'],first_call_blocks=summary['first_call_blocks'],
  native_attempt_errors=summary['native_attempt_errors'],local_scope='File inventory, bytes, SHA256, key/source membership only. All tests/native execution/geometric rejudge/statistics ran on Kaggle.',collections=collections)
 (STAGE/'FINAL_VERIFICATION.json').write_text(json.dumps(result,indent=2),encoding='utf8')
 print(json.dumps({k:v for k,v in result.items() if k!='collections'}))
if __name__=='__main__':main()
