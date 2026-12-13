"""Second-use large audits only; no parameter selection or locked-data access."""
import argparse,hashlib,json
import round2_manage as m
from analyze_e2e_large import compare


def plan(cohort):
    state=m.read(m.R/'STATE.json');assert state['current']=='large' and not state['locked_used']
    assert cohort not in state['large_used']
    if cohort=='holdout':
        assert not state['large_used']
        m.write(m.PROTO/'SELECTED.json',state['retained'])
        wrapper=m.N/'solve_next.py'
        wrapper.write_text('''"""Round2 research entry; production default remains unchanged."""
import runpy
from pathlib import Path
if __name__=='__main__':
    runpy.run_path(str(Path(__file__).resolve().parent/'e2e_engine/e2e26/round2/solve_next.py'),run_name='__main__')
''',encoding='utf8')
    else:
        prior={'reference':'holdout','btc':'reference'}[cohort]
        assert state['large_used'].get(prior,{}).get('completed')
    old=m.read(m.B/f'e2e26/large/{cohort}.json');cases=old['cases']
    assert all(c['split']!='test_locked' for c in cases)
    assert len(cases)=={'holdout':100,'reference':33,'btc':790}[cohort]
    methods={'next':dict(script='e2e26/round2/solve_next.py',budget=120,args=[])}
    if cohort=='reference':methods['minh:3']=dict(kind='minh_blackbox',source_commit='eceb083bc320055a578426441c0198373790b264')
    plan=dict(epoch='LARGE_'+cohort.upper(),step='large',cohort=cohort,cases=cases,methods=methods,
        seed=42,checker_sha256=state['checker'],data_dir=old['data_dir'],data_archive=f'e2e26/large/{cohort}.tar.enc',
        repositories=state['repositories'],owners=m.owners(len(cases),[20,20,20,0,0,0] if cohort=='reference' else [20,20,20,7,7,7]),
        selection='No retuning; second use authorized14Dec. Same exact allowed case sets and olddefault caches.',
        locked_excluded=True,second_use=True,default_rerun=False)
    m.write(m.PROTO/'PLAN.json',plan);m.write(m.R/(plan['epoch']+'_PLAN.json'),plan)


def pin():
    state=m.read(m.R/'STATE.json');assert state['current']=='large' and not state['large_used']
    manifest=m.read(m.B/'e2e26/SOURCES.json')
    files={k:v for k,v in manifest.items() if k.endswith('.py') or '/bin/' in k or '/native/' in k or k in ['NOTICE','e2e26/round2/SELECTED.json','e2e26/round2/BASE.json','e2e26/RETAINED.json']}
    m.write(m.R/'FIXED_SOLVER.json',dict(files=files,selected=state['retained'],accepted=state['accepted'],
        source=m.read(m.R/'SOURCE.json'),no_more_tuning=True))


def analyze(cohort):
    plan=m.read(m.R/('LARGE_'+cohort.upper()+'_PLAN.json'));epoch=plan['epoch'];state=m.read(m.R/'STATE.json')
    rows=[json.loads(s) for s in (m.R/(epoch+'_ROWS.jsonl')).read_text().splitlines()]
    ids=[c['id'] for c in plan['cases']];own={r['case_id']:r for r in rows if r['method']=='next'}
    assert set(ids)==set(own)
    wall=max(r['execution']['wall_seconds'] for r in own.values())
    gates=dict(valid_margin=all(r['accepted'] and r['margin']['margin_ok'] for r in own.values()),maxwall110=wall<=110)
    result=dict(cases=len(ids),candidate_kits=sum(r['n'] for r in own.values()),maxwall=wall,
        valid=sum(r['accepted'] for r in own.values()),margin_ok=sum(r['margin']['margin_ok'] for r in own.values()),
        comparisons={},second_use=True,default_rerun=False,locked_used=False,default_changed=False)
    if cohort=='reference':
        fresh={r['case_id']:r for r in rows if r['method']=='minh:3'}
        cached={r['case_id']:r for r in map(json.loads,(m.c.RUNS/'STEP7_REFERENCE_CACHED_ALLOWED_ROWS.jsonl').read_text().splitlines()) if r['variant']=='minh:3'}
        result['comparisons']['same_host_minh']=compare(ids,own,fresh)
        result['comparisons']['cached_minh']=compare(ids,own,cached)
        gates.update(blackbox_valid=all(r['accepted'] for r in fresh.values()),
            ge_samehost_minh=result['comparisons']['same_host_minh']['kit_delta']>=0,
            ge_cached_minh=result['comparisons']['cached_minh']['kit_delta']>=0)
    else:
        cached={r['case_id']:r for r in map(json.loads,(m.c.RUNS/('STEP7_'+cohort.upper()+'_CACHED_ROWS.jsonl')).read_text().splitlines())}
        result['comparisons']['cached_default']=comp=compare(ids,own,cached)
        if cohort=='holdout':
            overlap=m.read(m.c.RUNS/'STEP7_HOLDOUT_OVERLAP.json');result['overlap']=overlap
            excluded=set(overlap['dev_overlap'])|set(overlap['val_overlap'])
            result['comparisons']['exclude_DEV_VAL']=compare([k for k in ids if k not in excluded],own,cached)
            gates.update(WA_ci_negative=comp['mean_WA_ci95'][1]<0,worst_loss_le1=comp['worst_kit_delta']>=-1)
        else:gates['kits_gt_olddefault790']=comp['kit_delta']>0
    result.update(gates=gates,passed=all(gates.values()))
    m.write(m.R/(epoch+'_SUMMARY.json'),result)
    state['large_used'][cohort].update(completed=True,passed=result['passed'])
    if len(state['large_used'])==3 and all(v.get('completed') for v in state['large_used'].values()):
        state['large_passed']=all(v['passed'] for v in state['large_used'].values())
        state['current']='freeze' if state['large_passed'] else 'complete_failed_gates'
    m.write(m.R/'STATE.json',state);print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['plan','pin','analyze']);p.add_argument('--cohort',choices=['holdout','reference','btc']);a=p.parse_args()
    if a.action=='pin':pin()
    else:globals()[a.action](a.cohort)
