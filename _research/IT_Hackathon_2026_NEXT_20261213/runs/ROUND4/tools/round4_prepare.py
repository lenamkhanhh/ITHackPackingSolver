"""Old-evidence-only A/A and edge-clearance measurement. No solver execution."""
import argparse,collections,concurrent.futures,hashlib,itertools,json,math,os,subprocess,sys,tarfile
from pathlib import Path
import numpy as np
import round3_manage as v3
c=v3.c;B=v3.B;N=v3.N;R=c.RUNS/'ROUND4';R.mkdir(exist_ok=True)
read=v3.read;write=v3.write
REF={f'set_{i:06d}' for i in range(0,1000,25)}


def protocol():
    value=dict(authorization='User14Dec explicit overnightRound4; replaces V3VAL/large; no locked,no defaultchange',
        deadline='2026-12-14T08:00:00+07:00',
        AA='Existing samecontrol90 library/native/seed42/3CPU rows only; reference40 excluded from calibration',
        SD='Sample SD(ddof1) of complete fixedDEV40 control totals across independent runs',
        q95='95th percentile of absolute pair differences,weighted equally by caseID and then equally among that case valid same-inputSHA pairs; empirical higher quantile. Per-case maxima are diagnostics only.',
        gates='totalDelta>2SD_AA;case-bootstrap10000 sumDelta CI lower>=-2SD_AA;worstloss<=max(2,q95);100%validmargin,maxwall110',
        CI_units='Bootstrap SUM of kitcount differences,not mean; noise tolerance in same total-kit units',
        bootstrap_seed=20261213,edge_F2='Per-case true four-edge minima on previously checked outputs; >=95% of Sparrow cases must have ALLfour edge gaps>=1-1e-6 to confirm F2; otherwise skip wallpatch')
    dest=R/'CALIBRATION_PROTOCOL.json'
    if dest.exists() and read(dest)!=value:
        assert not (R/'V4_DEV1_PLAN.json').exists(),'No gate change after native V4 preregistration'
        write(R/'CALIBRATION_DRAFT_BEFORE_NATIVE.json',dict(previous=read(dest),reason='Clarify ordinary case-weighted q95 rather than maximum of per-case quantiles; stricter tail gate, before any V4 solver runs'))
    write(dest,value)


def aa():
    protocol();assert (v3.R/'V3_DEV1_ROWS.jsonl').exists(),'Complete V3DEV before4A'
    specs=[('R2_R1_DEV',c.RUNS/'ROUND2/R1_DEV1_ROWS.jsonl','control',True),
           ('R2_R3_DEV',c.RUNS/'ROUND2/R3_DEV1_ROWS.jsonl','control',True),
           ('V3_DEV',v3.R/'V3_DEV1_ROWS.jsonl','control',True),
           ('R1_HOLD',c.RUNS/'STEP7_HOLDOUT_ROWS.jsonl','next',False),
           ('R2_HOLD',c.RUNS/'ROUND2/LARGE_HOLDOUT_ROWS.jsonl','next',False),
           ('R1_BTC',c.RUNS/'STEP7_BTC_ROWS.jsonl','next',False),
           ('R2_BTC',c.RUNS/'ROUND2/LARGE_BTC_ROWS.jsonl','next',False)]
    current=read(B/'e2e26/SOURCES.json');prior=read(c.RUNS/'STEP7_FIXED_SOLVER.json')['files']
    names=['lib/m_arch/e2e_solver.py','lib/m_arch/sblocks.py','lib/m_arch/solver_v2.py','lib/m_arch/safety.py',
           'lib/m_rot/bin/sparrow_target','budget31v2/native/sparrow_deadline','lib/m_warm/bin/rebuilt_irregular']
    assert all(prior[p]==current[p] for p in names),'Control configuration drift'
    by_case={};totals={};sources=[]
    expected={case['id'] for case in read(c.RUNS/'DEV40.json')['cases']}
    for label,path,method,dev in specs:
        rows=[json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]
        selected=[r for r in rows if r['method']==method]
        assert all(r['seed']==42 and r['budget_seconds']==120 and len(r['cpus'])==3 for r in selected)
        assert all(r['accepted'] and r['margin']['margin_ok'] for r in selected)
        if dev:
            assert {r['case_id'] for r in selected}==expected and len(selected)==40
            totals[label]=sum(r['n'] for r in selected)
        for row in selected:
            if row['case_id'] in REF:continue
            key=(row['case_id'],row['input_sha256'])
            by_case.setdefault(key,[]).append(dict(run=label,n=row['n']))
        sources.append(dict(label=label,path=str(path.relative_to(c.PRIVATE)),rows=len(selected),file_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            entry_note='Same engine/library and settings; old large entry wrapper differs in import/exec startup,not algorithm'))
    pairs=[];per_case=[]
    for (case,sha),values in sorted(by_case.items()):
        diffs=[]
        for first,second in itertools.combinations(values,2):
            delta=second['n']-first['n'];diffs.append(abs(delta))
            pairs.append(dict(case_id=case,input_sha256=sha,first=first,second=second,delta=delta,abs_delta=abs(delta)))
        if diffs:per_case.append(dict(case_id=case,input_sha256=sha,pairs=len(diffs),q95=float(np.quantile(diffs,.95,method='higher')),max_abs=max(diffs)))
    sd=float(np.std(list(totals.values()),ddof=1))
    counts=collections.Counter(pair['case_id'] for pair in pairs);cumulative=0.;q95=None
    for pair in sorted(pairs,key=lambda p:p['abs_delta']):
        cumulative+=1/(len(counts)*counts[pair['case_id']])
        if cumulative>=.95-1e-12:q95=float(pair['abs_delta']);break
    assert q95 is not None
    hist={str(n):sum(p['abs_delta']==n for p in pairs) for n in sorted({p['abs_delta'] for p in pairs})}
    value=dict(SD_AA=sd,q95=q95,total_gain_threshold=2*sd,bootstrap_sum_CI_lower_floor=-2*sd,
        worst_loss_limit=max(2,q95),DEV40_control_totals=totals,absolute_delta_distribution=hist,
        pairs=len(pairs),case_input_groups=len(per_case),unique_case_ids=len(counts),per_case=per_case,sources=sources,
        maximum_per_case_q95_diagnostic=max(row['q95'] for row in per_case),
        library_hashes={p:current[p] for p in names},reference40_excluded=True,new_solver_runs=0,
        caveat='Empirical small-replicate calibration,not a population guarantee; correlated pairs are not independent samples',
        supplied_plan_sign_correction='Round2 gap1.006 VAL was -6total kits(not+6); BTC+2. Raw rows retained as authority.')
    write(R/'AA_NOISE.json',value)
    (R/'AA_ROWS.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in pairs),encoding='utf8',newline='\n')
    print(json.dumps({k:value[k] for k in ['SD_AA','q95','total_gain_threshold','worst_loss_limit','DEV40_control_totals','pairs','case_input_groups']}),flush=True)


def edge():
    assert (R/'AA_NOISE.json').exists(),'4A before4B';protocol()
    base=N/'remote_reports/ROUND4/F2';base.mkdir(parents=True,exist_ok=True)
    runs=read(c.RUNS/'ROUND2/R1_DEV1_RUNS.json')
    def download(run):
        dest=base/'downloads'/str(run['owner']);dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'DONE').exists():
            subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-p','round2-*','-D',str(dest)],check=True,capture_output=True)
            (dest/'DONE').write_text('Original artifacts only,no solver')
        return dest
    with concurrent.futures.ThreadPoolExecutor(6) as pool:folders=list(pool.map(download,runs))
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    def decrypt(archive,out):
        dest=out/'decoded.tar.gz';out.mkdir(parents=True,exist_ok=True)
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(archive),'-out',str(dest),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(dest) as tar:tar.extractall(out,filter='data')
    decrypt(B/'e2e26/dev40.tar.enc',base/'inputs')
    cases={case['id']:case for case in read(c.RUNS/'DEV40.json')['cases']};measurements=[]
    for folder in folders:
        for archive in sorted(folder.glob('round2-*/evidence.tar.enc')):
            decoded=base/'decoded'/folder.name/archive.parent.name;decrypt(archive,decoded)
            raw=decoded/'round2_out';rows=[json.loads(s) for s in (raw/'rows.jsonl').read_text().splitlines()]
            row=next(r for r in rows if r['method']=='control');case=cases[row['case_id']]
            inp=base/'inputs/e2e26_data'/case['file'];assert hashlib.sha256(inp.read_bytes()).hexdigest()==case['input_sha256']
            data=read(inp);output_path=raw/'control/output.json';manifest=read(raw/'manifest.json')
            assert hashlib.sha256(output_path.read_bytes()).hexdigest()==manifest['control/output.json']
            output=read(output_path);pieces={p['id']:p for p in data['pieces']};edges=[]
            for placed in output['placements']:
                piece=pieces[placed['piece_id']]
                if 'radius' in piece:
                    x,y=placed['center'];r=piece['radius'];lo=[x-r,y-r];hi=[x+r,y+r]
                else:
                    points=np.asarray(placed['vertices']);lo=points.min(axis=0);hi=points.max(axis=0)
                edges.append([float(lo[0]),float(data['L']-hi[0]),float(lo[1]),float(data['W']-hi[1])])
            minima=np.min(edges,axis=0).tolist();metric=row.get('metric') or {}
            source=(metric.get('engine_meta') or {}).get('source') if metric.get('source')=='selected_engine' else metric.get('source')
            measurements.append(dict(case_id=case['id'],edges=dict(zip(['left','right','bottom','top'],minima)),
                minimum=min(minima),touches_boundary=min(minima)<=1e-6,all_edges_atleast1=min(minima)>=1-1e-6,
                bounds_ok=min(minima)>=-1e-6,source=source,output_sha256=hashlib.sha256(output_path.read_bytes()).hexdigest(),original_artifact=str(archive.relative_to(N))))
    assert len(measurements)==40 and {r['case_id'] for r in measurements}==set(cases)
    sparrow=[r for r in measurements if r['source'] in ['blocks','grow']]
    assert sparrow,'No old Sparrow outputs available for F2'
    share=sum(r['all_edges_atleast1'] for r in sparrow)/len(sparrow);confirmed=share>=.95
    write(R/'EDGE_MEASUREMENT.json',dict(cases=40,Sparrow_cases=len(sparrow),all_four_edges_ge1_share=share,
        F2_confirmed=confirmed,wall_patch_enabled=confirmed,decision='Applywall-onlypadding' if confirmed else 'F2 not true as stated; final layouts already touch boundaries,skip4B per plan',
        actual_solver_runs=0,rows=measurements))
    print(json.dumps(dict(cases=40,Sparrow_cases=len(sparrow),all_four_edges_ge1_share=share,F2_confirmed=confirmed)),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['protocol','aa','edge']);a=p.parse_args();globals()[a.action]()
