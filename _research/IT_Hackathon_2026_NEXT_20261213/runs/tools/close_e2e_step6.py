"""Accept only completed remote fixture receipts; never execute a local solver."""
import hashlib,json,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;B=P/'benchpub';N=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
runs=[49108485316,49108870818];receipts=[];logs=[]
repair=json.loads(subprocess.check_output(['gh','run','view',str(runs[1]),'-R','lenamkhanhh/geo-sweeps','--json','conclusion,status'],text=True))
assert repair['status']=='completed' and repair['conclusion']=='success'
for run in runs:
    raw=subprocess.check_output(['gh','run','view',str(run),'-R','lenamkhanhh/geo-sweeps','--log'])
    logs.append(dict(run_id=run,log_sha256=hashlib.sha256(raw).hexdigest()))
    for line in raw.decode('utf8').splitlines():
        marker='{"fixture":'
        if marker in line:receipts.append(dict(run_id=run,**json.loads(line[line.index(marker):])))
expected={'one_piece','circles','many_small_pieces','plain_without_avx2_route','native_termination'}
assert {r['fixture'] for r in receipts}==expected and len(receipts)==5
assert all(r['valid'] and r['n']>=1 and r['margin']['margin_ok'] and r['wall']<=80 for r in receipts)
original=json.loads(subprocess.check_output(['git','show','4fb58fe:e2e26/SOURCES.json'],cwd=B))
repaired=json.loads(subprocess.check_output(['git','show','ade7eca:e2e26/SOURCES.json'],cwd=B))
changed=[k for k in original if original[k]!=repaired[k]]
assert changed==['e2e26/qualify_runtime.py'],changed
result=dict(qualified=True,runs=runs,receipts=receipts,logs=logs,contracts=14,
    engine_unchanged_between_fixture_epochs=True,changed_files=changed,
    invalid_fixture_first_run='3types x20 =60 pieces violated unchanged maximum40; corrected to3x13=39; parser now runs before search',
    no_avx2_test='Route injection on normal hardware; not physical non-AVX2 hardware',
    native_failure_test='Injected native error; timed real default fallback exercised',default_promoted=False)
(R/'STEP6_QUALIFICATION.json').write_text(json.dumps(result,indent=2),encoding='utf8')
state=json.loads((R/'E2E_STATE.json').read_text());assert state['current_step']==6
state.update(current_step=7,step6_qualified=True)
(R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
text='''# Bước 6 — entry E2E đã kiểm, chưa đổi mặc định

Entry: `solve_next.py --input in.json --output out.json --budget 120 --seed 42`.
Giữ control90: cold serial90%,max96,shrink0,002; chưa có bước mới qua toàn bộ cổng.
Mọi hướng tuned/SIMD/parallel/ghép cặp/LNS giữ cờ tắt.
Fallback: engine→FINAL tương đương gap102/hybrid bằng giờ còn lại→1bộ shelf được kiểm→rỗng hợp lệ nếu cần.
Đầu ra qua checker cũ,margin≥1,0001 và micro_jitter;giới hạn nội bộ≤105s trong outer120s.
Nhánh thiếuAVX2 dùng binary plain đã pin;không tự bật SIMD đã bị loại.

14test hợp đồng đạt trên Actions,coverage runtime98%.
Năm fixture tích hợp đều hợp lệ,n≥1,đạt margin vàwall≤80s với budget thử70s:
'''
text+=''.join(f"- {r['fixture']}:n={r['n']},wall={r['wall']:.2f}s.\n" for r in receipts)
text+='''
ThiếuAVX2 là ép nhánh chọn binary,không phải máy thật không cóAVX2;native chết là tiêm lỗi có kiểm soát.
Lượt đầu fixture nhiều mảnh sai schema60>40;đã sửa về39mảnh và kiểm schema trước tìm kiếm.
Chỉ chạy lại ca fixture lỗi;hash toàn bộ engine không đổi giữa hai lượt,giữ đủ receipt gốc.
Không nới checker,không dùng fixture này để chỉnh thuật toán hay gộp vào benchmark.
Mặc định FINAL chưa đổi;chưa đọc locked,chuẩn bị duyệt lớn đúng thứ tự.

[Receipt](./runs/STEP6_QUALIFICATION.json) · [Cấu hình giữ lại](./e2e_engine/e2e26/RETAINED.json).
'''
assert len(text.splitlines())<60;(N/'STEP6.md').write_text(text,encoding='utf8')
print(json.dumps(dict(qualified=True,fixtures=len(receipts),max_wall=max(r['wall'] for r in receipts),next_step=7)))
