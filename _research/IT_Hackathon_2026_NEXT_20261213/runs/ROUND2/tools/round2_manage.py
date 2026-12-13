"""Round2 ledger, paired frozen epochs and private evidence. No local solver."""
import argparse,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path
import manage_e2e as c
B=c.ROOT;N=c.RUNS.parent;R=c.RUNS/'ROUND2';R.mkdir(exist_ok=True)
PROTO=B/'e2e26/round2'
read=lambda p:json.loads(p.read_text(encoding='utf8'))
write=c.write


def init():
    path=R/'STATE.json'
    if path.exists():return
    prior=read(c.RUNS/'E2E_STATE.json')
    assert not prior['test_locked_used']
    write(path,dict(round=2,plan_sha256=c.hashlib.sha256((N/'CODEX_E2E.md').read_bytes()).hexdigest(),
        authorization='User14Dec explicit R1->R2->R3 then large audits second use',
        guards=prior['guards'],checker='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b',
        current='R1',retained=dict(script='lib/m_arch/e2e_solver.py',budget=120,args=[]),
        repositories=prior['authorized_repositories'],dev_used=dict(R1=0,R2=0,R3=0),
        val_used=dict(R1=False,R2=False,R3=False),confirm46_used=False,locked_used=False,
        default_changed=False,large_used={},accepted={}))


def owners(count,weights):
    assigned=[0]*len(weights);result=[]
    for i in range(count):
        best=min(range(len(weights)),key=lambda j:((assigned[j]+1)/weights[j],j))
        result.append(best);assigned[best]+=1
    return result


def plan_r1():
    init();state=read(R/'STATE.json');assert state['current']=='R1' and state['dev_used']['R1']==0
    cases=read(c.RUNS/'DEV40.json')['cases']
    methods=dict(control=state['retained'],default=dict(script='lib/m_arch/solver_v2.py',budget=105,
        args=['--profile','gap102','--rot-mode','hybrid','--threads','3']))
    for cut in [55,65]:methods['cut'+str(cut)]=dict(script='lib/m_arch/round2_solver.py',budget=120,args=['--cut',str(cut)])
    plan=dict(epoch='R1_DEV1',step='R1',cohort='dev',attempt=1,cases=cases,methods=methods,
        seed=42,checker_sha256=state['checker'],data_dir='e2e26_data',data_archive='e2e26/dev40.tar.enc',
        repositories=state['repositories'],owners=owners(len(cases),[20,20,20,7,7,7]),
        selection='Two cutoffs55/65 prespecified before outcomes; select minimal meanWA among eligible; no further cutoff values',
        gates='candidate allvalid+margin,maxwall<=110,total>=control,BTC>control,no case vsdefault<-1;fallback onabort>=35s')
    write(PROTO/'PLAN.json',plan);write(R/'R1_DEV1_PLAN.json',plan)


def package():
    c.git('add','--','e2e26/round2','lib/m_arch/round2_solver.py','lib/m_arch/test_round2_solver.py','.github/workflows/e2e26-round2.yml')
    c.git('commit','-m','feat: own early cold-abort controller and frozen Round2 paired protocol')
    c.freeze();c.git('add','--','e2e26/SOURCES.json');c.git('commit','-m','bench: pin Round2 runtime and prespecified paired epoch')
    c.git('push','origin','main');c.sync();c.private_source()
    target=R/'tools';target.mkdir(exist_ok=True)
    for name in ['round2_manage.py','manage_e2e.py']:(target/name).write_bytes((B.parent/name).read_bytes())
    write(R/'SOURCE.json',read(c.RUNS/'E2E_SOURCE.json'));write(R/'SYNC.json',read(c.RUNS/'E2E_SYNC.json'))


def persist(message):
    paths=[str(R.relative_to(c.PRIVATE)),str((N/'e2e_engine').relative_to(c.PRIVATE)),
        str((N/'CODEX_E2E.md').relative_to(c.PRIVATE)),str((c.RUNS/'E2E_SOURCE.json').relative_to(c.PRIVATE)),
        str((c.RUNS/'E2E_SYNC.json').relative_to(c.PRIVATE))]
    subprocess.run(['git','add','--',*paths],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','commit','-m',message],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)


def dispatch():
    plan=read(PROTO/'PLAN.json');epoch=plan['epoch'];state=read(R/'STATE.json')
    blob=subprocess.check_output(['git','show','HEAD:e2e26/round2/PLAN.json'],cwd=B)
    assert json.loads(blob)==plan,'Working plan differs from the committed plan'
    plan_sha=hashlib.sha256(blob).hexdigest()
    assert not state['locked_used']
    for path,digest in state['guards'].items():assert hashlib.sha256((c.PRIVATE/path).read_bytes()).hexdigest()==digest
    if epoch not in state.get('epochs',{}):
        step=plan['step'];assert state['current']==step
        if plan['cohort']=='dev':
            assert state['dev_used'][step]<2;state['dev_used'][step]+=1
        elif plan['cohort']=='val':
            assert not state['val_used'][step];state['val_used'][step]=True
        elif plan['cohort']=='confirm46':
            assert not state['confirm46_used'];state['confirm46_used']=True
        state.setdefault('epochs',{})[epoch]=dict(plan_sha256=plan_sha,started=True)
        write(R/'STATE.json',state);persist('research: preregister Round2 '+epoch+' before any native dispatch')
    assert state['epochs'][epoch]['plan_sha256']==plan_sha
    target=R/(epoch+'_RUNS.json');runs=read(target) if target.exists() else []
    source=read(R/'SOURCE.json')['public_commit'];sync=read(R/'SYNC.json')
    for i,repo in enumerate(plan['repositories']):
        indices=[k for k,j in enumerate(plan['owners']) if j==i]
        if not indices or any(r['repository']==repo for r in runs):continue
        expected=source if i==0 else sync[repo]['commit'];title=f'Round2 {epoch} account {i}'
        prior=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-round2.yml','--limit','20','--json','databaseId,headSha,status,url,displayTitle'))
        matches=[r for r in prior if r['headSha']==expected and r['displayTitle']==title]
        if not matches:
            out=subprocess.check_output(['gh','workflow','run','e2e26-round2.yml','-R',repo,'-f','epoch='+epoch,
                '-f',f'owner={i}','-f','cases='+json.dumps(indices,separators=(',',':')),'-f','data_archive='+plan['data_archive']],text=True)
            match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',out);assert match,out
            matches=[dict(databaseId=int(match.group(1)),headSha=expected,status='queued',url=match.group(0),displayTitle=title)]
        runs.append(dict(repository=repo,owner=i,cases=len(indices),**matches[0]));write(target,runs);print(json.dumps(runs[-1]),flush=True)


def collect():
    plan=read(PROTO/'PLAN.json');epoch=plan['epoch'];runs=read(R/(epoch+'_RUNS.json'));rows=[];receipts=[]
    assert len(runs)==len(set(plan['owners']))
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for run in runs:
        dest=N/f"remote_reports/ROUND2/{epoch}/{run['owner']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'verified.tar.enc').exists():subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n','round2-verified','-D',str(dest)],check=True)
        archive=dest/'verified.tar.gz'
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
        rows.extend(json.loads(s) for s in (dest/'verified/rows.jsonl').read_text().splitlines());receipts.append(read(dest/'verified/receipt.json'))
    assert len(rows)==len(plan['cases'])*len(plan['methods'])
    assert {(r['case_id'],r['method']) for r in rows}=={(c['id'],m) for c in plan['cases'] for m in plan['methods']}
    (R/(epoch+'_ROWS.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8');write(R/(epoch+'_RECEIPTS.json'),receipts)
    print(json.dumps(dict(epoch=epoch,rows=len(rows),receipts=len(receipts))))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['init','plan_r1','package','dispatch','collect']);a=p.parse_args();globals()[a.action]()
