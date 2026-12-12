"""Reproduce a job completing after the snapshot, before the status probe."""
import io
import tarfile

def test_terminal_job_gets_fresh_snapshot_before_any_requeue(tmp_path,monkeypatch):
    import orchestrate as o
    from orchestrate_live import SafeWorker
    cid='fixture_chunk'
    monkeypatch.setattr(o,'ORCH',tmp_path)
    monkeypatch.setattr(o,'STATE',{'workers':{},'jobs':{}})
    worker=SafeWorker('acc3','2')
    worker.w.update(state='busy',chunk=cid)
    monkeypatch.setattr(worker,'set',lambda **kw:worker.w.update(kw))
    monkeypatch.setattr(worker,'ingest',lambda *args:0)
    monkeypatch.setattr(o,'log',lambda *args:None)
    requeued=[]
    monkeypatch.setattr(o,'requeue',lambda *args:requeued.append(args))
    def call(action,*args,**kw):
        if action=='jobs':return True,{'result':{'jobs':[{'name':'q_'+cid,'status':'completed','exit_code':0}]}}
        return True,{'result':{}}
    monkeypatch.setattr(worker,'call',call)
    archive=tmp_path/'collected'/worker.name/cid/'q.tgz'
    archive.parent.mkdir(parents=True)
    with tarfile.open(archive,'w:gz') as tar:
        item=tarfile.TarInfo('qout/'+cid);item.type=tarfile.DIRTYPE;tar.addfile(item)
    worker.collect()
    assert not requeued
    assert worker.w['state']=='busy' and worker.w['last_collect']==0
    with tarfile.open(archive,'w:gz') as tar:
        item=tarfile.TarInfo('qout/'+cid+'/DONE');item.size=2;tar.addfile(item,io.BytesIO(b'{}'))
    worker.collect()
    assert requeued==[(cid,'chunk done')]
    assert worker.w['state']=='idle'
