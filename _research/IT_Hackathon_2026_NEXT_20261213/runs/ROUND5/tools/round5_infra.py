"""Only undisbursed cases move to existing own runner; canonical cohort unchanged."""
import hashlib,json,re,subprocess
import round5_manage as m


def dispatch():
    m.time_guard();p=m.read(m.PROTO/'PLAN.json');infra=m.read(m.PROTO/'INFRA.json');s=m.read(m.R/'STATE.json')
    assert infra['epoch']==p['epoch'] and len(infra['unstarted_indices'])==29
    old=infra['original_source']['public_commit']
    evaluated=json.loads(subprocess.check_output(['git','show',old+':e2e26/SOURCES.json'],cwd=m.B));current=m.read(m.B/'e2e26/SOURCES.json')
    runtime={k:v for k,v in evaluated.items() if k.startswith(('lib/','budget31/','budget31v2/','budget31v3/','budget31v4/')) or k.startswith('e2e26/round5/native')}
    assert all(current.get(k)==v for k,v in runtime.items()),'Solver change during infrastructure migration'
    runs_path=m.R/(p['epoch']+'_RUNS.json');runs=m.read(runs_path);assert len(runs)==1 and runs[0]['owner']==0 and runs[0]['cases']==11
    assert set(infra['unstarted_indices']).isdisjoint(i for i,v in enumerate(p['owners']) if v==0)
    s['epochs'][p['epoch']]['infra_supplement']=dict(source=m.read(m.R/'SOURCE.json'),runtime_unchanged=runtime,
        case_indices=infra['unstarted_indices'],original_plan_unchanged=True,rerun_completed_cases=False)
    m.write(m.R/'STATE.json',s);m.persist('research: reroute only29unstarted DEV cases after external Actions disabled')
    repo=infra['repository'];out=subprocess.check_output(['gh','workflow','run','e2e26-round5.yml','-R',repo,'-f','epoch='+p['epoch']+'_INFRA',
        '-f','owner=0','-f','infra=true','-f','cases='+json.dumps(infra['unstarted_indices'],separators=(',',':')),'-f','data_archive='+p['data_archive']],text=True)
    match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',out);assert match,out
    runs.append(dict(repository=repo,owner=0,cases=29,databaseId=int(match.group(1)),headSha=m.read(m.R/'SOURCE.json')['public_commit'],
        status='queued',url=match.group(0),displayTitle='Infrastructure supplement:29previously unstarted cases',infra=True))
    m.write(runs_path,runs);print(match.group(0),flush=True)


if __name__=='__main__':dispatch()
