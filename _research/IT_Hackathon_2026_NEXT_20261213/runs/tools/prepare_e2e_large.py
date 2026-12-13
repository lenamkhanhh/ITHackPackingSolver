"""Fixed split metadata; payload construction can only open its allowed inputs."""
import argparse,hashlib,json,os,subprocess,tarfile
from pathlib import Path
P=Path(__file__).resolve().parent;B=P/'benchpub';PRIVATE=P/'packingsolver';N=PRIVATE/'_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
M=PRIVATE/'_research/IT_Hackathon_2026_DATASET_20261213/artifacts/mvp-ready/rebuilt'
TRAIN=PRIVATE/'_research/IT_Hackathon_2026_20261205/sources/ITHackathon/train'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def records():return {r['id']:r for r in [json.loads(s) for s in (M/'manifest_certified.jsonl').read_text(encoding='utf8').splitlines()] if r['kind']=='canonical'}


def metadata():
    state=json.loads((R/'E2E_STATE.json').read_text());assert state['step6_qualified'] and state['current_step']==7
    rec=records();locked={k for k,r in rec.items() if r['split']=='test_locked'}
    full=json.loads((B/'lib/m_run/PLAN_FULL1000.json').read_text());by_id={c['id']:c for c in full['cases']}
    hold=json.loads((PRIVATE/'_research/IT_Hackathon_2026_HOLDOUT_20261212/PLAN.json').read_text())
    ref=json.loads((B/'lib/m_run/PLAN_MINH40.json').read_text())
    assert len(locked)==300 and sum(rec[k]['source']=='BTC' for k in locked)==210
    def case(c):
        r=rec.get(c['id'],{});locked_case=c['id'] in locked
        out=dict(id=c['id'],file=c['id']+'.json',source=r.get('source','BTC'),group=r.get('group','BTC'),
            family=r.get('family',c['id']),split='test_locked' if locked_case else r.get('split','external_nonlocked'),
            input_sha256=c['sha256'])
        if locked_case and out['source']=='BTC':out['canonical_input_sha256']=r['input_sha256']
        return out
    groups=dict(holdout=[case(c) for c in hold['cases']],reference=[case(c) for c in ref['cases'] if c['id'] not in locked],
        btc=[case(c) for c in full['cases'] if c['id'] not in locked])
    groups['locked']=[case(by_id[k]) if rec[k]['source']=='BTC' else case(dict(id=k,sha256=rec[k]['input_sha256'])) for k in sorted(locked)]
    groups['locked_reference']=[case(c) for c in ref['cases'] if c['id'] in locked]
    assert [len(groups[k]) for k in ['holdout','reference','btc','locked','locked_reference']]==[100,33,790,300,7]
    assert not({c['id'] for c in groups['holdout']}&locked)
    dev={c['id'] for c in json.loads((R/'DEV40.json').read_text())['cases']}
    overlap=sorted(dev&{c['id'] for c in groups['holdout']});assert len(overlap)==5
    target=B/'e2e26/large';target.mkdir(exist_ok=True)
    for cohort,cases in groups.items():
        plan=dict(cohort=cohort,cases=cases,seed=42,budget_seconds=120,cpus=3,
            methods=['next','minh:3'] if cohort=='reference' else ['minh:3'] if cohort=='locked_reference' else ['next'],
            repositories=state['authorized_repositories'] if cohort=='btc' and state.get('six_accounts_user_override',{}).get('authorized') else ['lenamkhanhh/geo-sweeps','wibulord2k7/geo-sweeps','KenGieth/geo-sweeps'],
            checker_sha256='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b',
            data_dir='large_data/'+('locked' if cohort=='locked_reference' else cohort),
            candidate_locked_reference_reused=cohort=='locked_reference',default_rerun=False)
        if cohort=='holdout':plan['dev40_overlap']=overlap
        text=json.dumps(plan,indent=2)
        file=target/(cohort+'.json')
        if file.exists():assert json.loads(file.read_text())==plan,'Cohort already frozen'
        else:file.write_text(text,encoding='utf8')
        (R/f"{'STEP8' if cohort.startswith('locked') else 'STEP7'}_{cohort.upper()}_PLAN.json").write_text(text,encoding='utf8')
    print(json.dumps(dict(metadata_only=True,counts={k:len(v) for k,v in groups.items()},holdout_dev_overlap=overlap,locked_inputs_opened=0)))


def pack(cohort):
    state=json.loads((R/'E2E_STATE.json').read_text());assert state.get('step6_qualified')
    if cohort.startswith('locked'):
        assert cohort=='locked' and state.get('step7_passed') and state.get('frozen_code') and not state['test_locked_used']
    else:
        assert state['current_step']==7 and not state['test_locked_used']
        if cohort=='reference':assert state.get('step7_holdout_completed')
        if cohort=='btc':assert state.get('step7_reference_completed')
    plan=json.loads((B/f'e2e26/large/{cohort}.json').read_text());rec=records()
    stage=N/f'remote_reports/PAYLOAD_{cohort}';stage.mkdir(parents=True,exist_ok=True)
    parsed_equal=0
    for c in plan['cases']:
        is_locked=c['split']=='test_locked';assert is_locked==cohort.startswith('locked')
        source=TRAIN/c['file'] if c['source']=='BTC' else M/rec[c['id']]['input_path']
        assert sha(source)==c['input_sha256'],'Original byte input drift:'+c['id']
        if c['id'] in rec and c['source']=='BTC':
            original=rec[c['id']];assert (original['split']=='test_locked')==is_locked
            canonical=M/original['input_path'];assert sha(canonical)==original['input_sha256']
            assert json.loads(canonical.read_text())==json.loads(source.read_text()),'Canonical geometry differs'
            parsed_equal+=1
        target=stage/plan['data_dir']/c['file'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(source.read_bytes())
    archive=stage/'payload.tar.gz'
    with tarfile.open(archive,'w:gz',compresslevel=1) as tar:tar.add(stage/'large_data',arcname='large_data')
    output=stage/'payload.tar.enc' if cohort.startswith('locked') else B/f'e2e26/large/{cohort}.tar.enc'
    env=dict(os.environ,MVP_ARTIFACT_KEY=(PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-iter','200000','-salt','-in',str(archive),'-out',str(output),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
    receipt=dict(cohort=cohort,cases=len(plan['cases']),original_source_bytes_matched=True,
        canonical_json_equality_verified=parsed_equal,payload_sha256=sha(output),solver_executed=False)
    (R/f'PAYLOAD_{cohort.upper()}_RECEIPT.json').write_text(json.dumps(receipt,indent=2))
    print(json.dumps(receipt))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['metadata','pack']);p.add_argument('--cohort',choices=['holdout','reference','btc','locked']);a=p.parse_args()
    if a.action=='metadata':metadata()
    else:pack(a.cohort)
