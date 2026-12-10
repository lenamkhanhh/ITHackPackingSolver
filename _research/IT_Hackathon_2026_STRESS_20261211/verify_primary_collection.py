from pathlib import Path
import json,hashlib
root=Path('_research/IT_Hackathon_2026_STRESS_20261211');thin=root/'remote_reports/final_analysis'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((thin/'COLLECTION_MANIFEST.json').read_text())
assert {p.relative_to(thin).as_posix() for p in thin.rglob('*') if p.is_file()}==set(manifest)|{'COLLECTION_MANIFEST.json'}
for n,v in manifest.items():assert (thin/n).stat().st_size==v['bytes'] and sha(thin/n)==v['sha256'],n
rows=json.loads((thin/'ROWS.json').read_text());lineage=json.loads((thin/'LINEAGE.json').read_text())
assert len(rows)==48 and lineage['final_runs']==48 and len(lineage['excluded_v1'])==12
for r in rows:
 raw=root/'artifacts'/r['origin_shard']/r['origin_run'];assert sha(raw/'output.json')==r['output_sha256']
 original=json.loads((raw/'row.json').read_text())
 assert original['input_sha256']==r['input_sha256'] and original['n']==r['n'] and original['accepted']==r['accepted']
 judge=next(thin.glob('stress120_shard*/'+r['artifact_dir']+'/exhaustive_final_judge.json'))
 assert sha(judge)==json.loads((judge.parents[1]/'artifact_manifest.json').read_text())[r['artifact_dir']+'/exhaustive_final_judge.json']['sha256']
checker=Path('_research/IT_Hackathon_2026_CHECKER_20261210/checker.py');assert sha(checker)=='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b'
names=['collection0.json','collection1.json','collection2.json','collection3.json']+[f'collection_v2_{c}.json' for c in ['rotated_chiral','star128','star256']]
cs=[json.loads((root/'remote_reports'/n).read_text()) for n in names];assert all(c['status']=='PASS' for c in cs)
out=dict(status='PASS',raw_collections=7,raw_executions=60,primary_runs=48,retained_v1=36,corrective_v2=12,quarantined_v1=12,accepted=48,
 checker_sha256=sha(checker),v2_plan_sha256=sha(root/'v2/DATA_PLAN.json'),final_analysis_manifest_sha256=sha(thin/'COLLECTION_MANIFEST.json'),
 thin_collection_files=len(manifest)+1,raw_files=sum(c['files'] for c in cs),raw_bytes=sum(c['bytes'] for c in cs),
 local_verification='File IO, byte counts, SHA256 and origin membership only. Geometric rejudge/statistics ran on Kaggle.',
 remote_rejudge='48 outputs indexed/exhaustive against v2; original execution status/deadline preserved.',collections=cs)
(root/'FINAL_VERIFICATION.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='collections'}))
