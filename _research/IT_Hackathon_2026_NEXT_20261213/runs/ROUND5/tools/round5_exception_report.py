"""Append measured frozen5C exception results; CI never silently becomes a win."""
import argparse,json
import numpy as np
import round5_manage as m


def stats(cohort):
    p=m.read(m.R/f'V5_5C_{cohort.upper()}_PLAN.json')
    rows=[json.loads(line) for line in (m.R/f'V5_5C_{cohort.upper()}_ROWS.jsonl').read_text().splitlines()]
    ids=[q['id'] for q in p['cases']];own={r['case_id']:r for r in rows if r['method']=='stack'}
    name='minh:3' if cohort=='reference' else 'control';ref={r['case_id']:r for r in rows if r['method']==name}
    wa=np.asarray([own[i]['WA']-ref[i]['WA'] for i in ids],float)
    ci=np.quantile(np.random.default_rng(20261213).choice(wa,(10000,len(ids)),replace=True).sum(axis=1),[.025,.975]).tolist()
    return p,own,ref,ci


def report(cohort):
    p,own,ref,waci=stats(cohort);summary=m.read(m.R/f'V5_5C_{cohort.upper()}_SUMMARY.json')
    v=summary['comparison'] if cohort=='reference' else summary['results']['stack']['comparison']
    ci=v['kit_delta_sum_CI95'];confident=ci[0]>0;includes_zero=ci[0]<=0<=ci[1]
    verdict='CI chứa 0: chưa chứng minh tốt hơn.' if includes_zero else ('CI số bộ nằm hẳn trên 0 ở tập này.' if confident else 'CI số bộ nằm hẳn dưới 0 ở tập này.')
    label={'val':'VAL49 theo ngoại lệ','reference':'33 tham chiếu với minh:3','btc':'BTC790 với control90'}[cohort]
    marker='**'+label+'**';path=m.c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md';text=path.read_text(encoding='utf8');assert marker not in text
    wall=max(r['execution']['wall_seconds'] for r in own.values());valid=sum(r['accepted'] and r['margin']['margin_ok'] for r in own.values())
    line=f"{v['reference_kits']}→{v['candidate_kits']} bộ (Δ{v['kit_delta']:+d}), W/T/L={v['WTL']}, thua tối đa {v['worst_loss']}; hợp lệ+margin {valid}/{len(own)}, wall max {wall:.2f}s."
    detail=f"CI95% tổng Δn={[round(x,2) for x in ci]}; ΔWA={v['WA_delta']:+.2f}mm², CI95% ΔWA={[round(x,2) for x in waci]}. {verdict}"
    if cohort=='val':
        decision='PASS điều kiện ngoại lệ → chạy đúng 1 lượt 33 tham chiếu và BTC790.' if summary['passed'] else 'FAIL điều kiện ngoại lệ → dừng, không chạy 33 tham chiếu/BTC790.'
    elif cohort=='reference':decision='Đây là kết quả mới cùng runner, không dùng mốc 684/700 cũ thay số; vẫn chạy BTC790 một lần theo lệnh.'
    else:decision='Đã hoàn tất hai lượt đối chiếu; dừng theo lệnh, không mở hướng mới. Không đổi mặc định, không mở locked.'
    text+='\n'+'\n'.join([marker,line,detail,decision])+'\n'
    assert len(text.splitlines())<60,len(text.splitlines())
    path.write_text(text,encoding='utf8',newline='\n')
    m.write(m.R/f'5C_EXCEPTION_{cohort.upper()}_INTERPRETATION.json',dict(cohort=cohort,kit_delta_sum_CI95=ci,WA_delta_sum_CI95=waci,
        CI_includes_zero=includes_zero,positive_delta_supported_on_this_reused_cohort=confident,
        unconditional_win_claim=False,one_seed_only=True,source=p['frozen_DEV_source']))
    s=m.read(m.R/'STATE.json');s.setdefault('5C_exception_reports',{})[cohort]=True
    if cohort=='val' and not summary['passed']:s['current']='stopped_after_5C_exception_VAL_fail';s['stop_required']=True
    if cohort=='btc':
        s['point_target10_5_conditions_met']=s.get('target_reached',False);s['current']='stopped_after_5C_exception_audits';s['stop_required']=True
        ref_interp=m.read(m.R/'5C_EXCEPTION_REFERENCE_INTERPRETATION.json')
        s['positive_kit_CI_on_both_audits']=confident and ref_interp['positive_delta_supported_on_this_reused_cohort']
        s['statistical_overall_win_claim']=False
    m.write(m.R/'STATE.json',s)
    t=m.R/'tools';t.mkdir(exist_ok=True)
    for name in ['round5_manage.py','round5_analyze.py','round5_watch.py','round5_exception_report.py']:(t/name).write_bytes((m.B.parent/name).read_bytes())
    m.persist('research: report frozen5C '+cohort+' result under explicit user exception')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cohort',choices=['val','reference','btc']);a=p.parse_args();report(a.cohort)
