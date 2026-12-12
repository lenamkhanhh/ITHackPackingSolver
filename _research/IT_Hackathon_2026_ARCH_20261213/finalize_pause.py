"""IO-only checkpoint after user pause; never launches or provisions compute."""
from datetime import datetime,timezone
import json
from pathlib import Path
import shutil
import orchestrate as o

ROOT=Path(__file__).resolve().parent
o.STATE=json.loads((o.ORCH/'state.json').read_text())
base=ROOT/'remote_reports/pause_20261213'
manifest=json.loads((base/'PAUSE_MANIFEST.json').read_text())
added=0
for worker_info in manifest['workers']:
    name=worker_info['account']+'_'+worker_info['slot']
    chunk=worker_info['chunk']
    source=base/name/chunk
    target=o.ORCH/'collected'/name/chunk
    target.mkdir(parents=True,exist_ok=True)
    if (target/'q.tgz').exists() and not (target/'q.pre_pause.tgz').exists():
        shutil.copyfile(target/'q.tgz',target/'q.pre_pause.tgz')
    shutil.copyfile(source/'q.tgz',target/'q.tgz')
    shutil.copytree(source/'x',target/'x',dirs_exist_ok=True)
    worker=o.Worker(worker_info['account'],worker_info['slot'])
    added+=worker.ingest(target/'x/qout'/chunk,chunk)
    worker.w.update(state='down',chunk=None,session_id=None,kernel_session_id=None,
                    next_try=0,user_paused=True)
    o.STATE['chunks'][chunk]['closed']='user pause after verified final snapshot'
missing=[]
for job in o.STATE['jobs'].values():
    if job['status']=='done':continue
    job.update(status='pending',worker=None,chunk=None,
        pause_reason='Rerun the complete case block; do not mix partial profiles across platforms')
    missing.append(job['spec'])
o.STATE.update(paused_by_user=True,paused_at_utc=datetime.now(timezone.utc).isoformat())
o.save()
rows=[json.loads(line) for line in (o.ORCH/'rows.jsonl').read_text().splitlines() if line.strip()]
main=[row for row in rows if row['phase']=='main']
result=ROOT/'results'
(result/'MAIN_PARTIAL_BLOCKS.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in main))
(result/'MAIN_PARTIAL_ROWS.jsonl').write_text(''.join(json.dumps(row)+'\n' for block in main for row in block['rows']))
(result/'REMAINING_CASE_BLOCKS.json').write_text(json.dumps(missing,indent=2))
print(json.dumps(dict(new_full_blocks_recovered=added,main_blocks=len(main),
    matched_runs=sum(len(block['rows']) for block in main),remaining_cases=[j['case_id'] for j in missing],
    internal_rejected=sum(not row['accepted'] for block in main for row in block['rows']))))
