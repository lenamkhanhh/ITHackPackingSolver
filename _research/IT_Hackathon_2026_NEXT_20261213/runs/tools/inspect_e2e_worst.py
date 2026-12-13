"""Read one immutable audit artifact; no solver run and no retuning."""
import json,os,subprocess,sys,tarfile
from pathlib import Path
P=Path(__file__).resolve().parent;B=P/'benchpub';N=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
deltas=json.loads((R/'STEP7_BTC_CASE_DELTAS.json').read_text());case=deltas[0]
plan=json.loads((B/'e2e26/large/btc.json').read_text());shard=plan['repositories'].index(case['repository'])
assigned=[c for i,c in enumerate(plan['cases']) if i%len(plan['repositories'])==shard]
batch=next(i for i,c in enumerate(assigned) if c['id']==case['case_id'])//2
dest=N/'remote_reports/WORST_AUDIT'/case['case_id'];dest.mkdir(parents=True,exist_ok=True)
if not (dest/'evidence.tar.enc').exists():
    subprocess.run(['gh','run','download',case['run_id'],'-R',case['repository'],'-n',f'large-btc-{batch}','-D',str(dest)],check=True)
env=dict(os.environ,MVP_ARTIFACT_KEY=(P/'packingsolver/.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'evidence.tar.enc'),
    '-out',str(dest/'raw.tar.gz'),'-pass','env:MVP_ARTIFACT_KEY'],check=True,env=env,capture_output=True)
with tarfile.open(dest/'raw.tar.gz') as tar:tar.extractall(dest,filter='data')
sys.path.insert(0,str(B/'budget31'));from analyze import verify_manifest
verify_manifest(dest/'large_out',expected_rows=2)
rows=[json.loads(s) for s in (dest/'large_out/rows.jsonl').read_text().splitlines()]
row=next(r for r in rows if r['case_id']==case['case_id']);assert row['n']==case['candidate'] and row['run_id']==case['run_id']
meta=json.loads((dest/f"large_out/{case['case_id']}_next/output.metrics.json").read_text())
result=dict(case=case,artifact_manifest_verified=True,read_only=True,no_solver_rerun=True,
    audit_outcomes_not_used_for_tuning=True,metrics=meta)
(R/'STEP7_WORST_CASE_DIAGNOSTIC.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(case=case,source=meta.get('source'),engine_error=meta.get('engine_error'),
    engine_meta=meta.get('engine_meta'),fallback_meta=meta.get('fallback_meta')),indent=2))
