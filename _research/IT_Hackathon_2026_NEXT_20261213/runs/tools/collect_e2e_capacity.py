"""Verify the new accounts can restore our data, without any solver run."""
import json,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;N=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
runs=[('thegayaic-cpu/geo-sweeps',49120773724),('lenamkhanh070820072-cloud/geo-sweeps',49120778793),('user07080403-lab/geo-sweeps',49120784515)]
receipts=[]
for repo,run in runs:
    status=json.loads(subprocess.check_output(['gh','run','view',str(run),'-R',repo,'--json','conclusion,status']))
    assert status==dict(conclusion='success',status='completed')
    dest=N/'remote_reports/CAPACITY6'/repo.split('/')[0];dest.mkdir(parents=True,exist_ok=True)
    if not (dest/'capacity.json').exists():
        subprocess.run(['gh','run','download',str(run),'-R',repo,'-n','capacity-receipt','-D',str(dest)],check=True)
    receipt=json.loads((dest/'capacity.json').read_text())
    assert receipt['repository']==repo and receipt['data_key_valid'] and receipt['available_cpus']>=3
    assert not receipt['solver_executed'] and not receipt['locked_inputs_opened']
    receipts.append(dict(run=run,**receipt))
(R/'SIX_ACCOUNT_REMOTE_PREFLIGHT.json').write_text(json.dumps(receipts,indent=2),encoding='utf8')
state=json.loads((R/'E2E_STATE.json').read_text());assert state['six_accounts_user_override']['authorized']
state['six_accounts_ready']=True
(R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
print(json.dumps(dict(new_accounts_verified=len(receipts),ready_accounts=6,solver_runs=0)))
