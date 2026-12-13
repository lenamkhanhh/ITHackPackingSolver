import json
from pathlib import Path
P=Path(__file__).resolve().parent/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=P/'runs'
dev=json.loads((R/'STEP4_DEV1_SUMMARY.json').read_text());val=json.loads((R/'STEP4_VAL_SUMMARY.json').read_text())
assert not val['accepted_step']
rows=[json.loads(s) for s in (R/'STEP4_DEV1_ROWS.jsonl').read_text().splitlines()]
roster=json.loads((R/'DEV40.json').read_text())['cases'];idx={(r['case_id'],r['method']):r for r in rows}
groups={}
for c in roster:
    f=c['features'];labels=[f"types {'1–4' if f['types']<=4 else '5–8' if f['types']<=8 else '>8'}",
        'có tròn' if f['circle_type_fraction']>0 else 'không tròn',
        'độ lồi <0,9' if f['convexity_min']<.9 else 'độ lồi ≥0,9']
    for name in labels:
        q=groups.setdefault(name,dict(cases=0,kits=0));q['cases']+=1
        q['kits']+=idx[c['id'],'paired']['n']-idx[c['id'],'control90']['n']
(R/'STEP4_DEV_GROUPS.json').write_text(json.dumps(groups,indent=2),encoding='utf8')
text='''# Bước 4 — ghép cặp có lợi trung bình, chưa đủ ổn định

Tự viết ghép cặp GEOS grid/refine; góc0/180/MRR; khe nội bộ1,025mm.
Giữ mật độ hai mảnh/bao lồi≥0,85 và giảm hộp MRR≥2%; giữ đúng loại/số lượng.
Bao lồi là proxy bảo thủ; sau xếp tách về mảnh gốc, nén ngắn và kiểm lại.
Mỗi khối so hai nhánh MRR/cặp với tổng thời gian không đổi; tiền xử lý tính vào giờ.
Sparrow MIT6186a79 + deadlinefix tự viết; jagua-rs2.0 MPL2.0; tham số tuned/SIMD/grow35 tắt.
Không dùng code/patch/hằng số của đối thủ; không đổi checker/khe/margin.

| Tập / seed42 | Khối cũ | Ghép cặp | ΔBTC | Thắng/hòa/thua | Thua nhất |
|---|---:|---:|---:|---|---:|
| DEV40 |982|992|+1|4/36/0|0|
| VAL49 duy nhất |1247|1252|+2|6/39/4|**−2**|

MRR không ghép trên DEV:990 bộ (+8), nhưng BTC+0 nên không được chọn VAL.
VAL ghép cặp giảm tổng WA9.751.474mm²;CI95% ΔWA trung bình/ca[−557.895,50;+257,05].
Ứng viên49/49hợp lệ và margin≥1,0001;wall lớn nhất104,70s (outer120s,3CPU).
Đối chứng49/49qua checker,46/49qua kiểm khe nghiêm ngặt bổ sung.
**Không giữ:** CI chưa hoàn toàn âm và có ca mất2bộ. Không chỉnh theo VAL.
Bước5 dùng lại control90; ghép cặp nằm sau cờ tắt, mặc định FINAL chưa đổi.

Phân nhóm DEV (các trục chồng nhau; số bộ so với control90, không phải tác động nhân quả riêng của ghép):

| Nhóm | Số ca | Δbộ |
|---|---:|---:|
'''
text+=''.join(f"|{name}|{q['cases']}|{q['kits']:+d}|\n" for name,q in groups.items())
text+='\n[DEV](./runs/STEP4_DEV1_SUMMARY.json) · [VAL](./runs/STEP4_VAL_SUMMARY.json) · [Rows](./STEP4_ROWS.jsonl).\n'
assert len(text.splitlines())<60
(P/'STEP4.md').write_text(text,encoding='utf8')
(P/'STEP4_ROWS.jsonl').write_text((R/'STEP4_DEV1_ROWS.jsonl').read_text()+(R/'STEP4_VAL_ROWS.jsonl').read_text(),encoding='utf8')
print('Step4 closed rejected; one DEV and one VAL, no VAL retune')
