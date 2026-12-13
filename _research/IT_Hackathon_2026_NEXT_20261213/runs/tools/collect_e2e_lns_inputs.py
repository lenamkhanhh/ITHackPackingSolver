"""Collect certified DEV data only; no local solver or native execution."""
import hashlib,json,os,subprocess,tarfile
from pathlib import Path
P=Path(__file__).resolve().parent;B=P/'benchpub';N=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
runs=[('lenamkhanhh/geo-sweeps',49105459159),('wibulord2k7/geo-sweeps',49105462739),('KenGieth/geo-sweeps',49105466109)]
env=dict(os.environ,MVP_ARTIFACT_KEY=(P/'packingsolver/.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
merged=N/'remote_reports/LNS_INPUTS/merged';merged.mkdir(parents=True,exist_ok=True)
cases=[];skipped=[]
for shard,(repo,run) in enumerate(runs):
    dest=N/f'remote_reports/LNS_INPUTS/{shard}';dest.mkdir(parents=True,exist_ok=True)
    if not (dest/'lns-inputs.tar.enc').exists():
        subprocess.run(['gh','run','download',str(run),'-R',repo,'-n',f'lns-inputs-{shard}','-D',str(dest)],check=True)
    archive=dest/'data.tar.gz'
    subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'lns-inputs.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
    with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
    metadata=json.loads((dest/'lns_inputs/metadata.json').read_text());assert metadata['shard']==shard
    cases+=metadata['cases'];skipped+=metadata['skipped']
    for file in (dest/'lns_inputs/lns_data').glob('*.json'):
        output=merged/'lns_data'/file.name;output.parent.mkdir(exist_ok=True);output.write_bytes(file.read_bytes())
assert len({c['family'] for c in cases})==len(cases)
for c in cases:
    assert c['split']=='dev' and c['source'] in ['BTC','Vinh']
    for key,digest in [('file','input_sha256'),('seed_file','seed_sha256')]:
        assert hashlib.sha256((merged/'lns_data'/c[key]).read_bytes()).hexdigest()==c[digest]
cases.sort(key=lambda c:c['id'])
plan=json.loads((B/'e2e26/PLAN.json').read_text())
plan.update(version='E2E_STEP5_COMPONENT_DEV1',step=5,attempt=1,cases=cases,methods=['global','windows'],
    data_dir='lns_data',data_archive='e2e26/lns.tar.enc',skipped=skipped,internal_seconds=35,hard_seconds=50,
    metric='Paired mm reduction / full child process wall second, family-cluster bootstrap',
    same_seed_strip_for_both=True,source_counts={s:sum(c['source']==s for c in cases) for s in ['BTC','Vinh']})
for path in [R/'STEP5_COMPONENT_PLAN.json',B/'e2e26/PLAN_LNS.json']:
    path.write_text(json.dumps(plan,indent=2),encoding='utf8')
archive=merged/'data.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=1) as tar:tar.add(merged/'lns_data',arcname='lns_data')
subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-iter','200000','-salt','-in',str(archive),'-out',str(B/'e2e26/lns.tar.enc'),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
(R/'STEP5_INPUT_PREP_RUNS.json').write_text(json.dumps([dict(repository=repo,run_id=run,shard=i) for i,(repo,run) in enumerate(runs)],indent=2))
print(json.dumps(dict(cases=len(cases),source_counts=plan['source_counts'],skipped=skipped)))
