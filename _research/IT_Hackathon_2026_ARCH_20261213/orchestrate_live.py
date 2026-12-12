"""Operational collector overlay; pinned timed solver/archive stay unchanged."""
import orchestrate as o
import json
import tarfile
import time

class SafeWorker(o.Worker):
    def collect(self):
        cid=self.w['chunk']
        tmp=f'/tmp/orchcol/{cid}'
        command=(f'mkdir -p {tmp} && cd {o.REMOTE} && '
                 f'tar czf {tmp}/q.tgz qout/{cid} qlog_{cid}.log 2>/dev/null; '
                 f'test -f qout/{cid}/DONE && echo CHUNK_DONE || true')
        ok,_=self.call('exec',command,120,timeout=200)
        if not ok:return
        dest=o.ORCH/'collected'/self.name
        dest.mkdir(parents=True,exist_ok=True)
        ok,_=self.call('pull',tmp,dest,timeout=300)
        if not ok:return
        self.set(last_collect=time.time())
        archive=dest/cid/'q.tgz'
        if not archive.exists():
            o.log(f'{self.name} missing archive {cid}')
            return
        out=dest/cid/'x'
        with tarfile.open(archive) as tar:tar.extractall(out,filter='data')
        new=self.ingest(out/'qout'/cid,cid)
        done=(out/'qout'/cid/'DONE').exists()
        o.log(f'{self.name} collected {cid}: +{new} blocks, done={done}')
        if done:
            o.requeue(cid,'chunk done')
            self.set(state='idle',chunk=None,terminal_probe=None)
            return
        ok,doc=self.call('jobs',timeout=120)
        if not ok:return
        mine=[job for job in doc['result'].get('jobs',[]) if job.get('name')=='q_'+cid]
        if not mine or mine[-1].get('status')=='running':return
        # A completed status can be newer than the tar snapshot just downloaded.
        # Obtain another complete snapshot before classifying missing outputs.
        if self.w.get('terminal_probe')!=cid:
            o.log(f'{self.name} terminal {cid}: requesting fresh final snapshot before requeue')
            self.set(terminal_probe=cid,last_collect=0)
            return
        o.log(f'{self.name} final snapshot still lacks DONE: {cid}')
        o.requeue(cid,'confirmed incomplete terminal snapshot')
        self.set(state='idle',chunk=None,terminal_probe=None)

if __name__=='__main__':
    o.Worker=SafeWorker
    o.main()
