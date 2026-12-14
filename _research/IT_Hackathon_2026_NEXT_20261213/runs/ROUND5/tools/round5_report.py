"""Append exactly one compact completed-component update, then private push."""
import argparse,json
import round5_manage as m


def report(component):
    s=m.read(m.R/'STATE.json');cs=s['components'][component];report_path=m.c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md'
    old=report_path.read_text(encoding='utf8');marker='**'+component+' —'
    assert marker not in old,'Completed component update already appended'
    dev=m.read(m.R/(cs['last_DEV_epoch']+'_SUMMARY.json'));d=dev['results']['stack'];v=d['comparison']
    lines=[f"**{component} — "+('chèn trọn bộ vào lỗ, mảnh cũ cố định.' if component=='5B' else 'khối chung k=1..4, dải theo hình học và nén khối lâu hơn.'),
        f"DEV40: {v['reference_kits']}→{v['candidate_kits']} (Δ{v['kit_delta']:+d}), BTC {d['sources']['BTC']['kit_delta']:+d}, CI tổng95% {v['kit_delta_sum_CI95']}, thua tối đa {v['worst_loss']}; {'PASS' if dev['passed'] else 'FAIL'} A/A; wall {d['maxwall']:.2f}s."]
    if component=='5B':
        mechanism=dev['mechanism'];note=''
        if cs['dev_used']==2:
            first=m.read(m.R/'V5_5B_DEV1_SUMMARY.json')['results']['stack'];note=f"DEV1 Δ{first['comparison']['kit_delta']:+d}, wall {first['maxwall']:.2f}s; sửa đúng một lỗi kiểm lặp/thiếu giờ chấm. "
        lines.append(note+f"Chèn lỗ: thử {mechanism['holes_attempted_cases']}/40 ca, thêm {mechanism['holes_added_kits']} bộ so với layout trước chèn; không quy Δ do nhiễu cho cơ chế này.")
    else:lines.append('Không đổi khe hoặc bộ tham số Sparrow; chỉ đổi cấu trúc khối/dải và phân bổ thời gian nén, giữ checker/margin và output atomic.')
    vp=m.R/f'V5_{component}_VAL_SUMMARY.json'
    if vp.exists():
        val=m.read(vp);v=val['results']['stack']['comparison'];lines.append(f"VAL49: {v['reference_kits']}→{v['candidate_kits']} (Δ{v['kit_delta']:+d}); {'PASS' if val['passed'] else 'FAIL'}; thua tối đa {v['worst_loss']}.")
    else:lines.append('VAL và 33 tham chiếu/BTC790: không chạy vì DEV chưa qua cổng; không bật thành phần này.')
    if cs['accepted']:
        ref=m.read(m.R/f'V5_{component}_REFERENCE_SUMMARY.json');btc=m.read(m.R/f'V5_{component}_BTC_SUMMARY.json')
        r=ref['comparison'];b=btc['results']['stack']['comparison']
        lines.append(f"Stack mới: tham chiếu {r['candidate_kits']}/{r['reference_kits']} minh:3; BTC790 Δ{b['kit_delta']:+d}, thua tối đa {b['worst_loss']}; mục tiêu10.5 {'ĐẠT' if s.get('target_reached') else 'CHƯA ĐẠT'}. Locked/mặc định giữ nguyên.")
    else:lines.append('Thành phần để OFF; giữ stack trước đó. Không dùng reference/locked để chỉnh; mặc định giữ nguyên.')
    assert len(lines)==5
    report_path.write_text(old+'\n'+'\n'.join(lines)+'\n',encoding='utf8',newline='\n')
    cs['report_completed']=True;m.write(m.R/'STATE.json',s)
    t=m.R/'tools';t.mkdir(exist_ok=True)
    for name in ['round5_diag.py','round5_manage.py','round5_analyze.py','round5_watch.py','round5_report.py','round5_infra.py','manage_e2e.py']:
        (t/name).write_bytes((m.B.parent/name).read_bytes())
    m.persist('research: report completed '+component+' gate and measured mechanism')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('component',choices=['5B','5C']);a=p.parse_args();report(a.component)
