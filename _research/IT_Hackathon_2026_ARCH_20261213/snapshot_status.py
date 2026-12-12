"""IO-only public-safe ledger snapshot. Never reads account credentials."""
from datetime import datetime,timezone
import json
from pathlib import Path
import time

ROOT=Path(__file__).resolve().parent
ledger=ROOT/'JOBS.json'
doc=json.loads(ledger.read_text())
state=json.loads((ROOT/'orch_r2/state.json').read_text())
rows=[json.loads(line) for line in (ROOT/'orch_r2/rows.jsonl').read_text().splitlines() if line.strip()]
main=[row for row in rows if row['phase']=='main']
now=datetime.now(timezone.utc).isoformat()
history=doc.setdefault('session_history',[])
seen={row['session_id'] for row in history}
workers=[]
owners={'acc1':'khanhss','acc2':'phattruongpo344','acc3':'doduydong'}
for name,worker in state['workers'].items():
    account,slot=name.split('_')
    info=dict(name=name,account=account,owner=owners[account],slot=slot,
              session_id=worker.get('session_id'),kernel_session_id=worker.get('kernel_session_id'),
              state=worker['state'],chunk=worker.get('chunk'))
    workers.append(info)
    if info['session_id'] and info['session_id'] not in seen:
        history.append(dict(info,first_recorded_utc=now))
        seen.add(info['session_id'])
doc.update(updated_utc=now,workers=workers,
    main_progress=dict(sealed_case_blocks=len(main),expected_case_blocks=36,
                       sealed_timed_runs=sum(len(row['rows']) for row in main),expected_timed_runs=180,
                       rejected=sum(not r['accepted'] for row in main for r in row['rows'])),
    operator_events=state.get('operator_events',[]))
doc['jobs']=[dict(spec=job['spec'],status=job['status'],attempts=job['attempts'],
                  worker=job.get('worker'),chunk=job.get('chunk'))
             for job in state['jobs'].values()]
doc['status']=('MAIN_PAUSED_BY_USER' if state.get('paused_by_user') else
               'MAIN_RESULTS_AWAIT_ANALYSIS' if len(main)==36 else 'MAIN_RUNNING')
temp=ledger.with_suffix('.json.tmp')
temp.write_text(json.dumps(doc,indent=2),encoding='utf8')
for attempt in range(8):
    try:
        temp.replace(ledger)
        break
    except PermissionError:
        if attempt==7:raise
        time.sleep(.05*(attempt+1))
print(json.dumps(doc['main_progress']))
