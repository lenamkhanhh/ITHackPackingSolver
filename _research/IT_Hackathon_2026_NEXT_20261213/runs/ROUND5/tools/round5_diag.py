"""5A: existing allowed reference outputs only; no solver or competitor source."""
import concurrent.futures,copy,datetime,hashlib,json,math,os,re,subprocess,sys,tarfile
from collections import Counter
from pathlib import Path
import manage_e2e as c
N=c.RUNS.parent;R=c.RUNS/'ROUND5';R.mkdir(exist_ok=True)
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
write=lambda p,x:Path(p).write_text(json.dumps(x,indent=2),encoding='utf8',newline='\n')


def collect():
    rows=[json.loads(s) for s in (c.RUNS/'ROUND2/LARGE_REFERENCE_ROWS.jsonl').read_text().splitlines()]
    own={r['case_id']:r for r in rows if r['method']=='next'};ref={r['case_id']:r for r in rows if r['method']=='minh:3'}
    ids=[i for i in own if own[i]['n']<ref[i]['n']]
    plan=read(c.RUNS/'ROUND2/LARGE_REFERENCE_PLAN.json');runs=read(c.RUNS/'ROUND2/LARGE_REFERENCE_RUNS.json')
    assert len(plan['cases'])==33 and all(ca['split']!='test_locked' for ca in plan['cases'])
    jobs=[]
    for index,case in enumerate(plan['cases']):
        if case['id'] in ids:
            run=next(r for r in runs if r['owner']==plan['owners'][index]);jobs.append((index,case,run))
    def one(job):
        index,case,run=job;dest=N/f"remote_reports/ROUND5/DIAG/{case['id']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'evidence.tar.enc').exists():subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n','round2-'+str(index),'-D',str(dest)],check=True,capture_output=True)
        env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
        archive=dest/'raw.tar.gz';subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'evidence.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(archive) as tar:
            for member in tar:
                assert member.isfile() or member.isdir()
                safe=copy.copy(member);safe.name=member.name.replace('minh:3','minh_3');tar.extract(safe,dest,filter='data')
        manifest=read(dest/'round2_out/manifest.json');assert all(hashlib.sha256((dest/'round2_out'/name.replace('minh:3','minh_3')).read_bytes()).hexdigest()==digest for name,digest in manifest.items())
        return dict(case=case,index=index,destination=str(dest),run=run,own=own[case['id']],reference=ref[case['id']])
    with concurrent.futures.ThreadPoolExecutor(5) as pool:records=list(pool.map(one,jobs))
    write(R/'DIAG_INPUT_INDEX.json',dict(own_kits=sum(r['n'] for r in own.values()),minh_kits=sum(r['n'] for r in ref.values()),
        losses=len(ids),ties=sum(own[i]['n']==ref[i]['n'] for i in own),cases=records,existing_outputs_only=True))
    # Only the previously authorized33 reference inputs, no locked files.
    dest=N/'remote_reports/ROUND5/REFERENCE_INPUTS';dest.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(c.ROOT/'e2e26/large/reference.tar.enc'),'-out',str(dest/'raw.tar.gz'),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
    with tarfile.open(dest/'raw.tar.gz') as tar:tar.extractall(dest,filter='data')
    print(json.dumps(dict(cases=len(records),fresh_solver_runs=0)),flush=True)


def geometry(data,out,n):
    quantities={p['id']:p['quantity'] for p in data['pieces']};boxes=[]
    for p in out['placements']:
        if 'vertices' in p:
            xs=[v[0] for v in p['vertices']];ys=[v[1] for v in p['vertices']];bbox=[min(xs),min(ys),max(xs),max(ys)]
        else:
            r=next(i['radius'] for i in data['pieces'] if i['id']==p['piece_id']);x,y=p['center'];bbox=[x-r,y-r,x+r,y+r]
        boxes.append((bbox,p['piece_id']))
    groups=[]
    for box,pid in sorted(boxes,key=lambda q:q[0][0]):
        if not groups or box[0]>groups[-1]['right']+1e-6:groups.append(dict(left=box[0],right=box[2],counts=Counter()))
        groups[-1]['right']=max(groups[-1]['right'],box[2]);groups[-1]['counts'][pid]+=1
    for group in groups:
        counts=group['counts'];kits=[counts[pid]/qty for pid,qty in quantities.items()]
        group['complete_kit_block']=all(k==kits[0] and k==int(k) for k in kits)
        group['kits']=int(kits[0]) if group['complete_kit_block'] else None;group['counts']=dict(counts)
    left=min(b[0][0] for b in boxes) if boxes else 0;right=max(b[0][2] for b in boxes) if boxes else 0
    area=0.
    for p in data['pieces']:
        if 'radius' in p:a=math.pi*p['radius']**2
        else:
            v=p['vertices'];a=abs(sum(x*y1-y*x1 for (x,y),(x1,y1) in zip(v,v[1:]+v[:1])))/2
        area+=a*p['quantity']
    for g in groups:
        g['density']=g['kits']*area/((g['right']-g['left'])*data['W']) if g['kits'] else None
    span=max(0,right-left);tail=max(0,data['L']-right)
    return dict(n=n,kit_area=area,occupied_span_mm=span,occupied_density=n*area/(span*data['W']) if span else 0,
        tail_mm=tail,tail_area=tail*data['W'],head_mm=left,interior_free_area=span*data['W']-n*area,
        x_components=groups,x_component_count=len(groups),
        block_measurement='Observed disjoint x-projection components, not proof of native construction block identity.')


def analyze():
    index=read(R/'DIAG_INPUT_INDEX.json');plan=read(c.RUNS/'ROUND2/LARGE_REFERENCE_PLAN.json');rows=[]
    sys.path[:0]=[str(c.ROOT/'lib/m_arch'),str(c.ROOT/'lib/m_check')]
    import sblocks as b
    for item in index['cases']:
        data=read(N/'remote_reports/ROUND5/REFERENCE_INPUTS'/plan['data_dir']/item['case']['file'])
        folder=Path(item['destination'])/'round2_out'
        own=geometry(data,read(folder/'next/output.json'),item['own']['n']);ref=geometry(data,read(folder/'minh_3/output.json'),item['reference']['n'])
        missing=ref['n']-own['n'];need=missing*own['kit_area']
        row=dict(case_id=item['case']['id'],missing_kits=missing,own=own,minh=ref,input_sha256=item['case']['input_sha256'],
            tail_area_sufficient_for_missing_kits=own['tail_area']>=need,
            native_own_block_candidates=((item['own'].get('metric') or {}).get('engine_meta') or {}).get('log',{}).get('blocks',[]),
            missing_area=need,density_gain_needed_in_same_span=missing*own['kit_area']/(own['occupied_span_mm']*data['W']),
            classification='tail_area_possible_not_sufficient_geometry_proof' if own['tail_area']>=need else 'interior_density_or_fragmented_holes_required')
        meta=((item['own'].get('metric') or {}).get('engine_meta') or {});log=meta.get('log',{})
        blocks=log.get('blocks',[])
        sequence=b.compose(data,blocks) if blocks else []
        own_plan=Counter(block['k'] for block in sequence)
        row['own']['construction_blocks']=dict(count=sum(own_plan.values()),kits_per_block=dict(own_plan),
            kits=sum(k*v for k,v in own_plan.items()),native_composed_n=(log.get('composed') or {}).get('n'),
            origin='DP reconstruction from rounded native block lengths; approximate near ceil boundaries; final grow can alter layout.')
        row['own']['candidate_block_density']=[dict(k=q['k'],length=q['length'],density=q['k']*own['kit_area']/(q['length']*data['W'])) for q in blocks]
        text=(folder/'minh_3/process.log').read_text(encoding='utf8')
        candidates=[dict(k=int(k),length=float(length),density=int(k)*own['kit_area']/(float(length)*data['W'])) for k,length in re.findall(r'khối (\d+) bộ: dài\s+([\d.]+) mm',text)]
        native_plans=[]
        for line in text.splitlines():
            if re.search(r'pha 2: '+str(ref['n'])+r' bộ =',line) or (re.search(r'= '+str(ref['n'])+r' bộ[, ]',line) and 'pha 1: ghép' in line):
                terms=re.findall(r'(\d+)×khối (\d+) bộ \(([\d.]+) mm\)',line)
                if terms:native_plans.append(dict(count=sum(int(x[0]) for x in terms),
                    components=[dict(copies=int(copies),k=int(k),length_mm=float(length)) for copies,k,length in terms],
                    kits=sum(int(x[0])*int(x[1]) for x in terms)))
        row['minh']['construction_blocks']=native_plans[-1] if native_plans else None
        row['minh']['construction_block_caveat']='Measured numeric plans from archived stdout before joint compaction; not copied source/parameters.'
        row['minh']['candidate_block_density']=candidates
        rows.append(row)
    result=dict(own_kits=index['own_kits'],minh_kits=index['minh_kits'],actual_loss_cases=index['losses'],actual_ties=index['ties'],
        correction='Rows show15losses/18ties, not18losses. No extra reference tuning or solver runs.',
        tail_area_sufficient_cases=sum(r['tail_area_sufficient_for_missing_kits'] for r in rows),
        interior_density_required_cases=sum(not r['tail_area_sufficient_for_missing_kits'] for r in rows),cases=rows,
        limitations='Area gives necessary conditions only. Native construction plans extracted from stdout or own DP reconstruction; rounded lengths and later compaction limit precision. X-components are separate observed geometry, not native blocks.',
        source='ROUND2/LARGE_REFERENCE existing66rows and original encrypted worker artifacts',fresh_solver_runs=0)
    write(R/'DIAG.json',result)
    (R/'DIAG_ROWS.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8',newline='\n')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'}),flush=True)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('action',choices=['collect','analyze']);a=p.parse_args();globals()[a.action]()
