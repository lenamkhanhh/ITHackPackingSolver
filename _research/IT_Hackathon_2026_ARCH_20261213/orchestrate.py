"""Local job-queue orchestrator for Kaggle CPU workers (acc1-acc3, slots 1-2) running queue_run.py chunks.

State: orch/state.json (resumable). Input: orch/jobs.json (re-read every loop; new job_ids are appended to the queue).
Log: orch/orch.log. Status: orch/status.json. Rows: orch/rows.jsonl. Stop: create orch/STOP.
Transport is arch_remote.py (owner-guarded, scrubbed output); this script never reads or logs credentials.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import threading
import time
import traceback

STAGE = Path(__file__).resolve().parent
PUB = STAGE.parents[2]
ORCH = STAGE/'orch_r2'
PY = 'C:/Users/HP/AppData/Roaming/uv/tools/kaggle-shell-mcp/Scripts/python.exe'
REMOTE = '/kaggle/working/arch/_research/IT_Hackathon_2026_ARCH_20261213'
BUNDLE = STAGE/'bundle'/'arch_bundle.tar.gz'
WORKERS = [('acc1', '1'), ('acc1', '2'), ('acc2', '1'), ('acc2', '2'), ('acc3', '1'), ('acc3', '2')]
LOOP = 45
LIFE = 35*60          # interactive workers die after ~40-46 min
JOB_SECONDS = 650     # 120 s budget + judge/startup
MAX_CHUNK = 2
COLLECT_EVERY = 90
CAP_CACHE = 20*60
MAX_ATTEMPTS = 3
NO_WINDOW = 0x08000000 if sys.platform == 'win32' else 0
SETUP = ("cd /kaggle/working && sha256sum up/arch_bundle.tar.gz && mkdir -p arch && tar xzf up/arch_bundle.tar.gz -C arch && "
         "chmod +x arch/_research/IT_Hackathon_2026_PS_WARM_20261210/bin/* && "
         "python -m pip install -q numpy==2.3.5 shapely==2.1.2 psutil==7.2.2 spyrrow==0.10.0 pytest >/dev/null 2>&1; "
         "python -c 'import spyrrow,numpy,shapely,psutil;print(\"deps_ok\")'; nproc")

LOCK = threading.RLock()
CAP_LOCKS = {a: threading.Lock() for a, _ in WORKERS}
BUNDLE_LOCK = threading.Lock()
STATE = {}
HALT = threading.Event()


def log(msg):
    line = time.strftime('%Y-%m-%d %H:%M:%S ')+msg
    with LOCK:
        with (ORCH/'orch.log').open('a', encoding='utf8') as f:
            f.write(line+'\n')


def save():
    with LOCK:
        tmp = ORCH/'state.json.tmp'
        tmp.write_text(json.dumps(STATE, indent=1), encoding='utf8')
        for attempt in range(8):
            try:
                tmp.replace(ORCH/'state.json')
                break
            except PermissionError:
                if attempt == 7:
                    raise
                time.sleep(.05*(attempt+1))


def verify_frozen(base, frozen):
    base = Path(base).resolve()
    for name, expected in frozen.items():
        path = (base/name).resolve()
        if not path.is_relative_to(base) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f'Frozen source drift: {name}')


def verify_block(folder, row):
    folder = Path(folder)
    manifest = folder/'block_manifest.json'
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != row['block_manifest_sha256']:
        raise ValueError('Block manifest drift')
    entries = json.loads(manifest.read_text(encoding='utf8'))
    verify_frozen(folder, {name: info['sha256'] for name, info in entries.items()})
    for name, info in entries.items():
        if (folder/name).stat().st_size != info['bytes']:
            raise ValueError(f'Block size drift: {name}')
    if sorted(r['method'] for r in row['rows']) != sorted(row['profiles']):
        raise ValueError('Incomplete profile block')
    if any(r['budget_seconds'] != 120 or len(r['cpus']) != 3 for r in row['rows']):
        raise ValueError('Budget or CPU drift')


def remote(account, slot, action, *args, timeout=300, expected_session=None):
    cmd = [PY, '-X', 'utf8', str(PUB/'arch_remote.py'), '--account', account, '--slot', slot]
    if expected_session:
        cmd += ['--expected-session', expected_session]
    cmd += [action, *map(str, args)]
    try:
        p = subprocess.run(cmd, cwd=PUB, capture_output=True, text=True, encoding='utf8', errors='replace',
                           timeout=timeout, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return False, {'message': f'local timeout {timeout}s'}
    out = [x for x in p.stdout.strip().splitlines() if x.startswith('{')]
    try:
        doc = json.loads(out[-1]) if out else {'message': (p.stdout+p.stderr)[-300:]}
    except ValueError:
        doc = {'message': out[-1][:300]}
    return p.returncode == 0 and doc.get('status') != 'ERROR', doc


def is_dead(doc):
    m = json.dumps(doc)
    return '404' in m or 'WorkerSessionStopped' in m or 'stopped' in m.lower() or 'local timeout' in m


def load_jobs():
    path = ORCH/'jobs.json'
    add = ORCH/'add_jobs.json'
    if add.exists():  # append-only drop box: merged into jobs.json, then renamed
        try:
            extra = json.loads(add.read_text(encoding='utf8'))
        except ValueError:
            extra = None  # half-written; retry next loop
        if extra is not None:
            base = json.loads(path.read_text(encoding='utf8')) if path.exists() else []
            known = {j['job_id'] for j in base}
            fresh = [j for j in extra if j['job_id'] not in known]
            tmp = ORCH/'jobs.json.tmp'
            tmp.write_text(json.dumps(base+fresh, indent=1), encoding='utf8')
            tmp.replace(path)
            add.replace(ORCH/f'add_jobs.{int(time.time())}.merged.json')
            log(f'add_jobs.json merged: +{len(fresh)} jobs')
    if not path.exists():
        return
    specs = json.loads(path.read_text(encoding='utf8'))
    with LOCK:
        jobs = STATE.setdefault('jobs', {})
        order = STATE.setdefault('order', [])
        for spec in specs:
            if spec['job_id'] not in jobs:
                jobs[spec['job_id']] = dict(spec=spec, status='pending', attempts=0, worker=None, chunk=None)
        listed = [spec['job_id'] for spec in specs]  # jobs.json order is the priority order
        seen = set(listed)
        order[:] = listed+[j for j in order if j not in seen]


def done_ids():
    path = ORCH/'rows.jsonl'
    if not path.exists():
        return set()
    return {json.loads(x)['job_id'] for x in path.read_text(encoding='utf8').splitlines() if x.strip()}


def requeue(chunk_id, reason):
    with LOCK:
        chunk = STATE['chunks'].get(chunk_id)
        if not chunk or chunk.get('closed'):
            return
        chunk['closed'] = reason
        back = []
        for jid in chunk['jobs']:
            job = STATE['jobs'][jid]
            if job['status'] == 'assigned' and job['chunk'] == chunk_id:
                job['attempts'] += 1
                job['status'] = 'failed' if job['attempts'] >= MAX_ATTEMPTS else 'pending'
                job['worker'] = job['chunk'] = None
                back.append(jid)
        save()
    log(f'chunk {chunk_id} closed ({reason}); requeued {len(back)}')


def fresh_bundle():
    """Verify the declared immutable archive. Never rebuild during a run."""
    frozen = json.loads((STAGE/'SOURCE_FREEZE.json').read_text())
    verify_frozen(STAGE.parents[1], frozen)
    sha = hashlib.sha256(BUNDLE.read_bytes()).hexdigest()
    if sha != json.loads((STAGE/'BUNDLE_PIN.json').read_text())['sha256']:
        raise ValueError('Archive drift')
    with LOCK:
        STATE['bundle_sha256'] = sha
    return sha


def capacity(account, ref):
    """Fresh (<20 min) capacity file; returns False if this slot's kernel is queued/running."""
    with CAP_LOCKS[account]:
        path = STAGE/'remote_reports/capacity'/f'{account}.json'
        checked = STATE.setdefault('cap', {}).get(account, 0)
        if time.time()-checked > CAP_CACHE or not path.exists():
            p = subprocess.run([PY, '-X', 'utf8', 'capacity_check.py', '--account', account], cwd=STAGE, capture_output=True,
                               text=True, encoding='utf8', errors='replace', timeout=600, creationflags=NO_WINDOW)
            if p.returncode != 0:
                log(f'capacity {account} failed rc={p.returncode}')
                return False
            with LOCK:
                STATE['cap'][account] = time.time()
            log(f'capacity {account} refreshed')
        cap = json.loads(path.read_text(encoding='utf8'))
        return not any(k['ref'].endswith('/'+ref) for k in cap['active_or_queued'])


class Worker:
    def __init__(self, account, slot):
        self.account, self.slot = account, slot
        self.name = f'{account}_{slot}'
        self.ref = 'codex-live-worker'+('' if slot == '1' else '-'+slot)
        with LOCK:
            self.w = STATE.setdefault('workers', {}).setdefault(self.name, dict(state='down', next_try=0))
            if self.w['state'] not in ('busy', 'down'):  # unknown liveness after restart: re-probe through up
                self.w['state'] = 'down'

    def set(self, **kw):
        with LOCK:
            self.w.update(kw)
            save()

    def call(self, action, *args, timeout=300):
        ok, doc = remote(self.account, self.slot, action, *args, timeout=timeout,
                         expected_session=self.w.get('session_id'))
        if not ok and is_dead(doc):
            self.mark_down(f'{action}: {str(doc.get("message", doc))[:160]}')
        return ok, doc

    def mark_down(self, why):
        if self.w['state'] == 'down':
            return
        log(f'{self.name} DOWN ({why})')
        if self.w.get('chunk'):
            requeue(self.w['chunk'], f'{self.name} died')
        self.set(state='down', chunk=None, next_try=time.time()+30, session_id=None)

    def age(self):
        return time.time()-self.w.get('launched_at', time.time())

    def step(self):
        st = self.w['state']
        if st == 'down':
            self.bring_up()
        elif st == 'idle':
            self.assign()
        elif st == 'busy':
            if time.time()-self.w.get('last_collect', 0) >= (90 if self.age() > LIFE-360 else COLLECT_EVERY):
                self.collect()
        elif st in ('foreign', 'retired'):
            if time.time()-self.w.get('last_probe', 0) >= 180:
                self.set(last_probe=time.time())
                ok, doc = self.call('jobs', timeout=120)
                if ok and st == 'foreign' and not self.foreign_running(doc):
                    log(f'{self.name} foreign jobs finished')
                    self.setup()

    def foreign_running(self, doc):
        return [j['name'] for j in doc['result'].get('jobs', []) if j.get('status') == 'running' and not str(j.get('name', '')).startswith('q_')]

    def bring_up(self):
        if time.time() < self.w.get('next_try', 0):
            return
        if not capacity(self.account, self.ref):
            log(f'{self.name} slot kernel queued/running per capacity file; retry later')
            self.set(next_try=time.time()+180)
            return
        if HALT.is_set() or (ORCH/'STOP').exists():
            return
        ok, doc = remote(self.account, self.slot, 'up', timeout=420)
        res = doc.get('result', {}) if ok else {}
        if not ok or res.get('ready', True) is False:
            log(f'{self.name} up not ready: {str(doc.get("message") or res.get("kernel_status"))[:160]}')
            self.set(next_try=time.time()+120)
            return
        reused = bool(res.get('reused_existing'))
        launched = time.time()-float(res.get('uptime_sec') or 0) if reused else time.time()
        log(f'{self.name} up reused={reused} uptime={res.get("uptime_sec")} session={str(res.get("session_id"))[:8]}')
        self.set(launched_at=launched, session_id=res.get('session_id'), kernel_session_id=res.get('kernel_session_id'))
        if reused:
            ok, jobs = self.call('jobs', timeout=120)
            if not ok:
                return
            foreign = self.foreign_running(jobs)
            if foreign:
                log(f'{self.name} has foreign running jobs {foreign}; skipping until they finish or it dies')
                self.set(state='foreign', last_probe=time.time())
                return
            running_q = [j['name'] for j in jobs['result'].get('jobs', []) if j.get('status') == 'running']
            if running_q:
                log(f'{self.name} has stale orchestrator jobs {running_q}; treating as foreign')
                self.set(state='foreign', last_probe=time.time())
                return
        self.setup()

    def setup(self):
        if HALT.is_set() or (ORCH/'STOP').exists():
            return
        if self.age() > LIFE-6*60:
            log(f'{self.name} too old for setup (age {self.age()/60:.1f} min); retired')
            self.set(state='retired', last_probe=time.time())
            return
        with BUNDLE_LOCK:
            sha = fresh_bundle()
            if self.w.get('setup_session') == self.w.get('session_id') and self.w.get('setup_bundle') == sha:
                self.set(state='idle')
                return
            self.set(state='setup')
            ok, doc = self.call('push', BUNDLE, '/kaggle/working/up', timeout=600)
        if not ok:
            log(f'{self.name} push bundle failed: {str(doc.get("message"))[:160]}')
            if self.w['state'] != 'down':
                self.set(state='down', next_try=time.time()+60)
            return
        ok, doc = self.call('exec', SETUP, 420, timeout=480)
        text = json.dumps(doc.get('result', doc))
        if not ok or sha not in text or 'deps_ok' not in text:
            log(f'{self.name} setup failed (sha/deps check): {text[-200:]}')
            if self.w['state'] != 'down':
                self.set(state='down', next_try=time.time()+60)
            return
        log(f'{self.name} setup ok (bundle sha verified), age {self.age()/60:.1f} min')
        self.set(state='idle', setup_session=self.w.get('session_id'), setup_bundle=sha)

    def assign(self):
        if HALT.is_set() or (ORCH/'STOP').exists():
            return
        with BUNDLE_LOCK:
            stale = self.w.get('setup_bundle') != fresh_bundle()
        if stale:
            log(f'{self.name} bundle changed since setup; re-running setup')
            self.setup()
            return
        n = min(MAX_CHUNK, int((LIFE-self.age()-120)/JOB_SECONDS))
        if n < 1:
            log(f'{self.name} age {self.age()/60:.1f} min: no room for a chunk; retired until it dies')
            self.shutdown_idle()
            return
        with LOCK:
            pick = [j for j in STATE['order'] if STATE['jobs'][j]['status'] == 'pending'][:n]
            if not pick:
                return
            cid = f'{self.name}_{int(time.time())}'
            for j in pick:
                STATE['jobs'][j].update(status='assigned', worker=self.name, chunk=cid)
            STATE.setdefault('chunks', {})[cid] = dict(worker=self.name, jobs=pick, assigned_at=time.time())
            save()
        local = ORCH/'chunks'/f'{cid}.json'
        local.parent.mkdir(exist_ok=True)
        local.write_text(json.dumps([STATE['jobs'][j]['spec'] for j in pick], indent=1), encoding='utf8')
        ok, doc = self.call('push', local, REMOTE+'/qjobs', timeout=180)
        if ok:
            ok, doc = self.call('spawn', f'python -u queue_run.py --jobs qjobs/{cid}.json --output qout/{cid} > qlog_{cid}.log 2>&1',
                                REMOTE, f'q_{cid}', timeout=180)
        if not ok:
            log(f'{self.name} assign {cid} failed: {str(doc.get("message"))[:160]}')
            requeue(cid, 'assign failed')
            return
        log(f'{self.name} assigned {cid} ({len(pick)} jobs, age {self.age()/60:.1f} min)')
        self.set(state='busy', chunk=cid, last_collect=time.time())

    def collect(self):
        cid = self.w['chunk']
        tmp = f'/tmp/orchcol/{cid}'
        cmd = (f'mkdir -p {tmp} && cd {REMOTE} && tar czf {tmp}/q.tgz qout/{cid} qlog_{cid}.log 2>/dev/null; '
               f'ls qout/{cid} | wc -l; test -f qout/{cid}/DONE && echo CHUNK_DONE || true')
        ok, doc = self.call('exec', cmd, 120, timeout=200)
        if not ok:
            return
        dest = ORCH/'collected'/self.name
        dest.mkdir(parents=True, exist_ok=True)
        ok, doc = self.call('pull', tmp, dest, timeout=300)
        if not ok:
            return
        self.set(last_collect=time.time())
        archive = dest/cid/'q.tgz'
        if not archive.exists():
            log(f'{self.name} collect {cid}: archive missing after pull')
            return
        out = dest/cid/'x'
        with tarfile.open(archive) as tar:
            tar.extractall(out, filter='data')
        new = self.ingest(out/'qout'/cid, cid)
        finished = (out/'qout'/cid/'DONE').exists()
        log(f'{self.name} collected {cid}: +{new} rows, done={finished}')
        if finished:
            requeue(cid, 'chunk done')
            self.set(state='idle', chunk=None)
            return
        ok, doc = self.call('jobs', timeout=120)
        if ok:
            mine = [j for j in doc['result'].get('jobs', []) if j.get('name') == f'q_{cid}']
            if mine and mine[-1].get('status') != 'running':
                log(f'{self.name} q_{cid} ended without DONE (status {mine[-1].get("status")}, exit {mine[-1].get("exit_code")})')
                requeue(cid, 'runner exited')
                self.set(state='idle', chunk=None)

    def ingest(self, folder, cid):
        new = 0
        if not folder.exists():
            return 0
        with LOCK:
            have = done_ids()
            with (ORCH/'rows.jsonl').open('a', encoding='utf8') as f:
                for rowfile in sorted(folder.glob('*/row.json')):
                    row = json.loads(rowfile.read_text(encoding='utf8'))
                    verify_block(rowfile.parent, row)
                    jid = row['job_id']
                    if jid in STATE['jobs']:
                        STATE['jobs'][jid].update(status='done', worker=self.name, chunk=cid)
                    if jid in have:
                        continue
                    row['worker'] = self.name
                    row['chunk'] = cid
                    f.write(json.dumps(row)+'\n')
                    have.add(jid)
                    new += 1
            save()
        return new

    def shutdown_idle(self):
        if not self.w.get('session_id') or not self.w.get('kernel_session_id'):
            self.set(state='retired', last_probe=time.time())
            return
        ok, jobs = self.call('jobs', timeout=60)
        if not ok or any(j.get('status') == 'running' for j in jobs['result'].get('jobs', [])):
            return
        ok, _ = self.call('down', self.w['session_id'], str(self.w['kernel_session_id']), timeout=120)
        if ok:
            with LOCK:
                STATE.setdefault('cap', {})[self.account] = 0
            self.set(state='down', session_id=None, kernel_session_id=None, next_try=time.time()+30)

    def run(self):
        while not HALT.is_set() and not (ORCH/'STOP').exists():
            try:
                self.step()
            except Exception:
                log(f'{self.name} step error: {traceback.format_exc()[-400:]}')
            if self.w['state'] in ('down', 'idle', 'setup'):
                HALT.wait(5 if self.w['state'] == 'idle' else 15)
            else:
                HALT.wait(LOOP)


def write_status():
    with LOCK:
        counts = {}
        for j in STATE['jobs'].values():
            counts[j['status']] = counts.get(j['status'], 0)+1
        rows = done_ids()
        workers = {n: dict(state=w['state'], age_min=round((time.time()-w['launched_at'])/60, 1) if w.get('launched_at') else None,
                           chunk=w.get('chunk')) for n, w in STATE['workers'].items()}
        doc = dict(updated=time.strftime('%Y-%m-%d %H:%M:%S'), jobs_total=len(STATE['jobs']), jobs_done=len(rows), by_status=counts,
                   workers=workers, workers_up=sum(w['state'] in ('setup', 'idle', 'busy') for w in STATE['workers'].values()))
        (ORCH/'status.json').write_text(json.dumps(doc, indent=1), encoding='utf8')


def main():
    ORCH.mkdir(exist_ok=True)
    global STATE
    if (ORCH/'state.json').exists():
        STATE = json.loads((ORCH/'state.json').read_text(encoding='utf8'))
    STATE.setdefault('jobs', {}); STATE.setdefault('chunks', {}); STATE.setdefault('workers', {})
    with BUNDLE_LOCK:
        fresh_bundle()
    load_jobs()
    save()
    log(f'orchestrator start pid={__import__("os").getpid()} jobs={len(STATE["jobs"])} bundle={STATE["bundle_sha256"][:12]}')
    threads = []
    workers = []
    for a, s in WORKERS:
        worker = Worker(a, s)
        workers.append(worker)
        t = threading.Thread(target=worker.run, daemon=True)
        t.start()
        threads.append(t)
        time.sleep(2)
    while not (ORCH/'STOP').exists():
        try:
            load_jobs()
            write_status()
            if all(j['status'] in ('done', 'failed') for j in STATE['jobs'].values()):
                log('all jobs done or failed; exiting')
                break
        except Exception:
            log(f'main loop error: {traceback.format_exc()[-400:]}')
        time.sleep(LOOP)
    HALT.set()
    for thread in threads:
        thread.join(timeout=480)
    for worker in workers:
        if worker.w['state'] == 'idle':
            worker.shutdown_idle()
    write_status()
    log('orchestrator stop')


if __name__ == '__main__':
    main()
