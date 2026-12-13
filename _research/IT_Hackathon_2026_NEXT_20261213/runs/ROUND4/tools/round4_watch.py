"""Read-only watch; exits after this epoch's six workflows terminate."""
import concurrent.futures,json,subprocess,time
import round4_manage as m
plan=m.read(m.PROTO/'PLAN.json');epoch=plan['epoch'];runs=m.read(m.R/(epoch+'_RUNS.json'));previous=None
while True:
    try:m.time_guard()
    except RuntimeError:
        for run in runs:
            subprocess.run(['gh','run','cancel',str(run['databaseId']),'-R',run['repository']],capture_output=True)
        raise SystemExit(2)
    def one(run):
        info=json.loads(subprocess.check_output(['gh','run','view',str(run['databaseId']),'-R',run['repository'],
            '--json','status,conclusion,jobs'],timeout=35))
        return dict(owner=run['owner'],status=info['status'],conclusion=info['conclusion'],
            done=sum(j['status']=='completed' for j in info['jobs']),total=len(info['jobs']),
            failed=[j['name'] for j in info['jobs'] if j['conclusion']=='failure'])
    try:
        with concurrent.futures.ThreadPoolExecutor(6) as pool:status=list(pool.map(one,runs))
    except (subprocess.SubprocessError,ValueError) as exc:
        print('Read-only status request failed; no reruns dispatched: '+str(type(exc).__name__),flush=True);time.sleep(45);continue
    if status!=previous:print(json.dumps(dict(epoch=epoch,status=status)),flush=True)
    m.write(m.R/(epoch+'_STATUS.json'),status);previous=status
    if all(r['status']=='completed' for r in status):
        raise SystemExit(0 if all(r['conclusion']=='success' for r in status) else 1)
    time.sleep(45)
