"""One acceptance cohort, metadata frozen before any validation solver output."""
import hashlib,json,os,re,subprocess,tarfile
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P/'benchpub';PRIVATE=P/'packingsolver'
N=PRIVATE/'_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
assert json.loads((R/'STEP3_DEV2_REPAIR1_SUMMARY.json').read_text())['acceptance']['dev_pass']
DATA=PRIVATE/'_research/IT_Hackathon_2026_DATASET_20261213/artifacts/mvp-ready/rebuilt'
records=[json.loads(s) for s in (DATA/'manifest_certified.jsonl').read_text(encoding='utf8').splitlines()]
records=[r for r in records if r['kind']=='canonical' and r['split']=='val' and not(r['source']=='BTC' and int(r['id'][4:])%25==0)]
records.sort(key=lambda r:hashlib.sha256(('CODEX_E2E_VAL49:'+r['id']).encode()).hexdigest())
assert len(records)==49 and sum(r['source']=='BTC' for r in records)==29
dev=json.loads((R/'DEV40.json').read_text());assert not({r['family'] for r in records}&{r['family'] for r in dev['cases']})
staging=P/'e2e26_val_staging';(staging/'val49_data').mkdir(parents=True,exist_ok=True);cases=[]
for r in records:
    path=(DATA/r['input_path']).resolve();assert path.is_relative_to((DATA/'data/val').resolve())
    raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==r['input_sha256']
    name=r['id']+'.json';(staging/'val49_data'/name).write_bytes(raw)
    cases.append({k:r[k] for k in ['id','family','source','group','input_sha256','features']}|dict(file=name,split='val'))
roster=dict(cases=cases,seed=42,reference_set_000075_excluded=True,families_disjoint_from_dev=True)
target=R/'VAL49.json'
if target.exists():assert json.loads(target.read_text())==roster
else:target.write_text(json.dumps(roster,indent=2),encoding='utf8')
plan=json.loads((ROOT/'e2e26/PLAN.json').read_text());plan.pop('infrastructure_revision',None)
plan.update(version='E2E_STEP3_VAL49',cases=cases,data_dir='val49_data',data_archive='e2e26/val49.tar.enc',
            source_counts=dict(BTC=29,Vinh=20),cohort='val',reference40_excluded=True,one_use=True)
(ROOT/'e2e26/PLAN_VAL.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
(R/'STEP3_VAL_PLAN.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
archive=staging/'val49.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=1) as tar:
    for c in cases:tar.add(staging/'val49_data'/c['file'],arcname='val49_data/'+c['file'])
env=dict(os.environ,MVP_ARTIFACT_KEY=(PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-iter','200000','-salt','-in',str(archive),
    '-out',str(ROOT/'e2e26/val49.tar.enc'),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
wf=(ROOT/'.github/workflows/e2e26.yml').read_text(encoding='utf8')
wf=wf.replace('name: e2e26\n','name: e2e26-val\n',1).replace('confirmed parameter pipeline','one-time VAL49 acceptance')
wf=re.sub(r'        case: .*',"""        case: ${{ fromJSON(inputs.shard == '0' && '[0,3,6,9,12,15,18,21,24,27,30,33,36,39,42,45,48]' || inputs.shard == '1' && '[1,4,7,10,13,16,19,22,25,28,31,34,37,40,43,46]' || '[2,5,8,11,14,17,20,23,26,29,32,35,38,41,44,47]') }}""",wf)
wf=wf.replace('max-parallel: 16','max-parallel: 17').replace('dev40.tar','val49.tar')
wf=wf.replace('python e2e26/preflight.py','python e2e26/preflight.py --cohort val')
wf=wf.replace('--seed-index 0','--seed-index 0 --cohort val')
wf=wf.replace('name: e2e26-${{','name: e2e26-val-${{').replace('pattern: e2e26-*','pattern: e2e26-val-*')
wf=wf.replace('python e2e26/analyze_partition.py --artifacts','python e2e26/analyze_partition.py --cohort val --artifacts')
wf=wf.replace('name: verified-${{','name: val-verified-${{')
(ROOT/'.github/workflows/e2e26-val.yml').write_text(wf,encoding='utf8')
print('VAL49 ready:29BTC,20other; no locked inputs, no validation outputs accessed')
