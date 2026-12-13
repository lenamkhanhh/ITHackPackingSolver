"""Evidence-bound final Round4 report; no evaluations are launched here."""
import datetime,hashlib,json,subprocess
import round4_manage as m


def main():
    state=m.read(m.R/'STATE.json');aa=m.read(m.R/'AA_NOISE.json');dev=m.read(m.R/'V4_DEV1_SUMMARY.json')
    lines=['# Vòng 4 — báo cáo cuối, 14/12/2026','',
        'Giữ checker, seed 42, 3 CPU, budget cứng 120s, wall ≤110s, margin ≥1,0001mm; 378/378 output chất lượng hợp lệ. Không mở locked, không đổi mặc định.',
        'Vòng 3 dừng sau DEV40: V3 984 / control 992 (−8); không VAL/duyệt lớn V3. Không có Vòng 5.',
        f"A/A từ rows cũ: SD_AA={aa['SD_AA']:.4f}, q95={aa['q95']:g}; cổng tổng Δn>{aa['total_gain_threshold']:.4f}, CI tổng thấp≥{aa['bootstrap_sum_CI_lower_floor']:.4f}, thua tối đa≤{aa['worst_loss_limit']}.",
        'F2 không đúng theo phép đo đã chốt: 40 output control đều có mép chạm; 0/40 cách cả 4 mép ≥1mm. Không sửa wall-padding.',
        '', '| DEV40, 1 lượt | Tổng bộ | Δ control | Δ BTC | Thua lớn nhất |', '|---|---:|---:|---:|---:|']
    first=dev['results']['stack']['comparison'];lines.append(f"|control90|{first['reference_kits']}|0|0|0|")
    labels=dict(stack='stack đủ',no_watchdog='bỏ watchdog',no_edge='bỏ mép (A/A, mép đã OFF)',no_gap='bỏ khe 1,01',no_tuned='bỏ tham số',no_pairs='bỏ ghép cặp')
    for name,label in labels.items():
        value=dev['results'][name];c=value['comparison'];lines.append(f"|{label}|{c['candidate_kits']}|{c['kit_delta']:+d}|{value['sources']['BTC']['kit_delta']:+d}|{c['worst_loss']}|")
    lines.extend(['', 'Leave-one-out loại 4 thành phần có full−LOO≤0; mép bắt buộc OFF từ 4B. Cấu hình VAL: mọi cờ OFF, giữ wrapper atomic/giới hạn tiến trình; không phải thuật toán mới.',
        'DEV không bản nào vượt cổng nhiễu. Bỏ watchdog +5 cho phép đi một VAL theo quy tắc đã đăng ký; không chọn lại hoặc chạy DEV lần 2.'])
    vp=m.R/'V4_VAL_SUMMARY.json'
    if vp.exists():
        val=m.read(vp);v=val['results']['stack'];c=v['comparison']
        lines.append(f"VAL49, 1 lần: {c['reference_kits']}→{c['candidate_kits']} ({c['kit_delta']:+d}), BTC {v['sources']['BTC']['kit_delta']:+d}; CI tổng 95% {c['kit_delta_sum_CI95']}; thua tối đa {c['worst_loss']}; wall max {v['maxwall']:.2f}s. {'PASS' if val['passed'] else 'FAIL'}.")
        lines.append('Cổng VAL: tổng, CI, thua tối đa, tăng BTC đều FAIL; hợp lệ/margin và wall PASS. Watchdog OFF, không áp dụng cổng dự phòng 35s.')
    else:lines.append('VAL: chưa hoàn tất tại thời điểm báo cáo; không suy diễn kết quả.')
    for cohort,title in [('holdout','Holdout100'),('reference','Tham chiếu33'),('btc','BTC790')]:
        p=m.R/('V4_'+cohort.upper()+'_SUMMARY.json')
        if p.exists():
            value=m.read(p);c=value['comparison'] if cohort=='reference' else value['results']['stack']['comparison']
            lines.append(f"{title} (lần dùng thứ3): {c['reference_kits']}→{c['candidate_kits']},Δ{c['kit_delta']:+d};"+('chỉ mô tả với minh:3, không làm cổng.' if cohort=='reference' else ('PASS.' if value['passed'] else 'FAIL.')))
        else:lines.append(f"{title}: không chạy"+(' vì VAL không qua cổng.' if state.get('VAL_passed') is False else ' / chưa hoàn tất.'))
    lines.extend(['', '| Smoke tự tạo trên Actions, 20s/input | Kết quả |', '|---|---|'])
    sp=m.R/'SMOKE_ROWS.jsonl';rows=[json.loads(s) for s in sp.read_text().splitlines()] if sp.exists() else []
    descriptions=['L/W khác chuẩn, W>L','Hình tròn','Không đặt vừa → output rỗng hợp lệ','40 mảnh/bộ, 256 đỉnh lõm, chặn trên 44 bộ; đạt 12 bộ','1–2 CPU; nhánh không AVX2','Đọc lại JSON, kiểm hình học/độ chính xác','Atomic sớm; kill launcher ở 115s']
    for group,description in enumerate(descriptions,1):
        selected=[r for r in rows if r['edge_group']==str(group)]
        result='PASS' if selected and all(r['passed'] for r in selected) else ('FAIL' if selected else 'CHƯA XONG')
        if group==5:
            summary=m.read(m.R/'SMOKE_SUMMARY.json') if (m.R/'SMOKE_SUMMARY.json').exists() else {}
            if summary.get('native_ISA_details') and not summary.get('native_ISA_verified'):result='FAIL native ISA'
            result+='; native QEMU Nehalem, CPUID AVX/AVX2=0 (Python host)' if summary.get('native_ISA_verified') else '; nhánh plain, thiếu kiểm chứng ISA'
        if group==7:result+=' (solver 20s rồi launcher ngủ; không phải solver chạy 115s)'
        lines.append('|'+description+'|'+result+'|')
    lines.extend(['', 'Kết luận: giữ mặc định cũ; các thành phần thử chưa đủ bằng chứng để bật. Không retune hoặc mở Vòng 5; giao anh Khánh quyết định sau báo cáo.',
        'Bằng chứng: [`runs/ROUND4/`](../../_research/IT_Hackathon_2026_NEXT_20261213/runs/ROUND4/) có rows, receipt rejudge, SHA input/code, plan, lệnh và nguồn Actions; chi tiết smoke/giới hạn ở SMOKE_SUMMARY.json.',
        'Lưu ý: F1 trong kế hoạch ghi khe 1,006 VAL +6; rows thực là −6 tổng (BTC +2). A/A ít lượt DEV và cặp có tương quan; không coi là bằng chứng thắng ổn định.'])
    assert len(lines)<50,len(lines)
    report=m.c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND4_REPORT.md';report.write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n')
    for path,digest in state['guards'].items():assert hashlib.sha256((m.c.PRIVATE/path).read_bytes()).hexdigest()==digest
    assert hashlib.sha256((m.B/'lib/m_check/checker.py').read_bytes()).hexdigest()==state['checker']
    assert not state['locked_used'] and not state['default_changed']
    m.write(m.R/'FINAL_GUARD.json',dict(checker_unchanged=True,default_unchanged=True,locked_used=False,
        round3_VAL_and_large=False,DEV_round4_used_once=state['dev_used'],VAL_round4_used_once=state['val_used'],
        deadline=state['deadline_local'],report_lines=len(lines),generated_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print(json.dumps(dict(report=str(report),lines=len(lines),state=state['current'])))


if __name__=='__main__':main()
