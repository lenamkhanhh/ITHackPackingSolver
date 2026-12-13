"""Make the user's existing no-Vinh-push instruction durable in the plan."""
import hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent;N=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
path=N/'CODEX_E2E.md';before=hashlib.sha256(path.read_bytes()).hexdigest();text=path.read_text(encoding='utf8')
text=text.replace('### Báo cáo vào repo Vinh (`docs/khanh/`)',
    '### Báo cáo vào repo private `lenamkhanhh/ITHackPackingSolver`')
text=text.replace('12. Commit và push vào repo private hay repo Vinh: được, theo quy ước đã có.',
    '12. Theo yêu cầu trực tiếp “pushs repo của mình đừng push của vinh nx”: code/báo cáo/metadata push vào repo private của Khánh; không push vào Vinh. Sáu repo Actions đã cho phép chỉ đồng bộ runtime phục vụ bench, giữ nguyên lịch sử.')
text=text.replace('- Viết báo cáo tổng, 1 trang, vào `docs/khanh/`.',
    '- Viết báo cáo tổng, 1 trang, vào `docs/khanh/` của repo private `lenamkhanhh/ITHackPackingSolver`. Báo cáo từng bước nằm trong thư mục NEXT, metadata/rows trong `runs/`.')
path.write_text(text,encoding='utf8');after=hashlib.sha256(path.read_bytes()).hexdigest()
state=json.loads((R/'E2E_STATE.json').read_text())
if before!=after:
    state.setdefault('plan_revisions',[]).append(dict(previous_sha256=before,new_sha256=after,
        reason='Persist already-authorized own-private destination; Vinh is read-only reference; no benchmark changes'))
state.update(plan_sha256=after,write_vinh_repository=False)
(R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
print('Plan now explicitly preserves own-private destination; no Vinh writes')
