"""Freeze DEV40 before experiments. Reads only canonical/dev input bytes."""
import collections,hashlib,json,os,subprocess,tarfile
from pathlib import Path
PUB=Path(__file__).resolve().parent
PRIVATE=PUB/'packingsolver'
NEXT=PRIVATE/'_research/IT_Hackathon_2026_NEXT_20261213'
RUNS=NEXT/'runs';RUNS.mkdir(exist_ok=True)
DATA=PRIVATE/'_research/IT_Hackathon_2026_DATASET_20261213/artifacts/mvp-ready/rebuilt'
PUBLIC=PUB/'benchpub';DEST=PUBLIC/'e2e26';DEST.mkdir(exist_ok=True)
sha=lambda raw:hashlib.sha256(raw).hexdigest()
rank=lambda value:sha(('CODEX_E2E_DEV40_V1:'+value).encode())
rows=[]
for line in (DATA/'manifest_certified.jsonl').open(encoding='utf8'):
    row=json.loads(line)
    if row['kind']=='canonical' and row['split']=='dev':rows.append(row)
btc=[r for r in rows if r['source']=='BTC' and int(r['id'].split('_')[-1])%25!=0]
btc.sort(key=lambda r:(r['features']['kit_area_mm2'],r['id']))
chosen=[]
for i in range(7):
    stratum=btc[i*len(btc)//7:(i+1)*len(btc)//7]
    chosen.extend(sorted(stratum,key=lambda r:rank(r['id']))[:4])
groups={}
for row in rows:
    if row['source']=='Vinh':groups.setdefault(row['group'],[]).append(row)
for group in groups:groups[group].sort(key=lambda r:rank(r['id']))
ordered=sorted(groups,key=rank)
while len(chosen)<40:
    for group in ordered:
        if groups[group] and len(chosen)<40:chosen.append(groups[group].pop(0))
chosen.sort(key=lambda r:rank('schedule:'+r['id']))
assert len(chosen)==40 and len({r['family'] for r in chosen})==40
counts=collections.Counter(r['source'] for r in chosen);assert counts=={'BTC':28,'Vinh':12}
stage=PUB/'e2e26_staging';(stage/'e2e26_data').mkdir(parents=True,exist_ok=True)
cases=[]
for r in chosen:
    source=(DATA/r['input_path']).resolve();assert source.is_relative_to((DATA/'data/dev').resolve())
    raw=source.read_bytes();assert sha(raw)==r['input_sha256']
    name=r['id']+'.json';(stage/'e2e26_data'/name).write_bytes(raw)
    cases.append({k:r[k] for k in ['id','family','source','group','input_sha256','features']}|dict(file=name,split='dev'))
plan=dict(version='CODEX_E2E_DEV40_V1',seed=42,cases=cases,source_counts=dict(counts),
    selection='28BTC in7kit-area strata,4per stratum;12Vinh round robin10groups; SHA256 order before outcomes',
    reference40_excluded=True,canonical_only=True,seed_repetitions=1,
    reference_engine='Unmodified sblocks.py: block-share0.9,max96,shrink0.002; best research starting point named by CODEX_E2E',
    default_solver='FINAL_20261213/solve.py untouched; not promoted before step8 approval',
    checker_sha256='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b')
target=RUNS/'DEV40.json'
if target.exists():assert json.loads(target.read_text())==plan,'DEV40 already frozen; do not resample'
else:target.write_text(json.dumps(plan,indent=2),encoding='utf8')
(DEST/'DEV40.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
archive=stage/'dev40.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=1) as tar:
    for c in cases:tar.add(stage/'e2e26_data'/c['file'],arcname='e2e26_data/'+c['file'])
env=dict(os.environ,MVP_ARTIFACT_KEY=(PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-iter','200000','-salt','-in',str(archive),'-out',str(DEST/'dev40.tar.enc'),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
guards={p:sha((PRIVATE/p).read_bytes()) for p in ['_research/IT_Hackathon_2026_FINAL_20261213/solve.py']}
ledger=dict(plan_sha256=sha((NEXT/'CODEX_E2E.md').read_bytes()),next_directions_sha256=sha((NEXT/'NEXT_DIRECTIONS.md').read_bytes()),
    private_repository='lenamkhanhh/ITHackPackingSolver',write_vinh_repository=False,
    dev40_source_counts=dict(counts),dev40_ids=[c['id'] for c in cases],guards=guards,
    dev_attempts={str(i):0 for i in range(1,6)},validation_used={str(i):False for i in range(1,6)},
    holdout_used=False,reference40_used=False,btc1000_used=False,test_locked_used=False,
    default_changed=False,proposal_written=False,current_step=1)
if not (RUNS/'E2E_STATE.json').exists():(RUNS/'E2E_STATE.json').write_text(json.dumps(ledger,indent=2),encoding='utf8')
print(json.dumps(dict(cases=40,counts=dict(counts),reference40_excluded=True,output=str(target))))
