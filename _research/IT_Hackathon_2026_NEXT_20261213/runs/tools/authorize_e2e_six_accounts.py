"""Record the user's explicit override; configure only already existing repos."""
import hashlib,json,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;N=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
repos=['lenamkhanhh/geo-sweeps','wibulord2k7/geo-sweeps','KenGieth/geo-sweeps',
       'thegayaic-cpu/geo-sweeps','lenamkhanh070820072-cloud/geo-sweeps','user07080403-lab/geo-sweeps']
plan=N/'CODEX_E2E.md';before=hashlib.sha256(plan.read_bytes()).hexdigest();text=plan.read_text(encoding='utf8')
old='5. Chỉ bench trên `lenamkhanhh/geo-sweeps`, `KenGieth/geo-sweeps`, `wibulord2k7/geo-sweeps`.'
new='5. Bench được dùng 6 repo hiện có: '+', '.join('`'+r+'`' for r in repos)+'.'
oldban='6. Không dùng các tài khoản tạo ngày 13/12: `thegayaic-cpu`, `lenamkhanh070820072-cloud`, `user07080403-lab`.'
newban='6. Anh Khánh đã cho phép thêm 3 acc trên trong chat: “dùng lun đi ko cấm đâu”. Gỡ giới hạn 3 acc cũ; không tạo thêm repo public. Lượt đã xong giữ nguyên; BTC790 chia 6 acc, checker/seed/budget không đổi.'
if old in text:
    assert oldban in text;text=text.replace(old,new).replace(oldban,newban)
    plan.write_text(text,encoding='utf8')
else:assert new in text and newban in text
after=hashlib.sha256(plan.read_bytes()).hexdigest()
state=json.loads((R/'E2E_STATE.json').read_text())
state['authorized_repositories']=repos
state['six_accounts_user_override']=dict(authorized=True,message='dùng lun đi ko cấm đâu',
    previously_excluded_accounts_now_allowed=True,new_public_repositories_created=False,
    reference33_keeps_three_reused_blackbox_repos=True,BTC790_uses_six=True)
if before!=after:
    state.setdefault('plan_revisions',[]).append(dict(previous_sha256=before,new_sha256=after,
        reason='Explicit user override authorizes6 existing Actions accounts; no solver/data/seed/budget change'))
state['plan_sha256']=after
(R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
key=(P/'packingsolver/.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip()
receipts=[]
for repo in repos[3:]:
    meta=json.loads(subprocess.check_output(['gh','repo','view',repo,'--json','nameWithOwner,isPrivate,viewerPermission']))
    assert meta['nameWithOwner']==repo and meta['viewerPermission'] in ['WRITE','MAINTAIN','ADMIN']
    result=subprocess.run(['gh','secret','set','MVP_ARTIFACT_KEY','-R',repo],input=key,text=True,capture_output=True)
    # Never include the secret, stdin, or command output in receipts.
    receipts.append(dict(repository=repo,permission=meta['viewerPermission'],existing_repository=True,
        data_key_configured=result.returncode==0,exit_code=result.returncode))
    print(json.dumps(receipts[-1]),flush=True)
(R/'SIX_ACCOUNT_PREFLIGHT.json').write_text(json.dumps(dict(user_authorized=True,repositories=repos,
    configuration=receipts,solver_changed=False),indent=2),encoding='utf8')
