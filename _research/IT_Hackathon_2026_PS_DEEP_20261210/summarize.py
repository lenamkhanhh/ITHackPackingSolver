"""Rejudge all probes and full-budget outputs; apply the predeclared stability gate."""
from collections import defaultdict
import json
from pathlib import Path
import statistics
from native import ROOT,JUDGE,FIT,EXE
from benchmark_fair import ensure_gate,sha,scored_verdict
from checker import check_files,parse_instance,load_json_text
from benchmark import verify


def review_full(phase):
    folder=ROOT/'artifacts'/phase;plan=json.loads((folder/'plan.json').read_text())
    completed=json.loads((folder/'COMPLETED.json').read_text());rows=json.loads((folder/'results.json').read_text())
    assert completed['results_sha256']==sha(folder/'results.json') and completed['plan_sha256']==sha(folder/'plan.json')
    verify(plan['hashes']);cases={c['id']:c for c in plan['cases']}
    if 'resume_plan_sha256' in completed:
        resume=ROOT/'artifacts/resume_1';resume_plan=json.loads((resume/'plan.json').read_text())
        assert sha(resume/'plan.json')==completed['resume_plan_sha256']
        verify(resume_plan['hashes'])
        before=json.loads((resume/'before_results.json').read_text());original={(r['case_id'],r['method']):r for r in before}
        sessions=defaultdict(set)
        for row in rows:
            sessions[row['case_id']].add(row['session'])
            if row['session']=='before_pause':
                assert all(row[k]==v for k,v in original[row['case_id'],row['method']].items())
        assert all(len(s)==1 for s in sessions.values()),'A paired case crosses user pause'
    expected={(s['case_id'],s['method'],s['seed']) for s in plan['schedule']}
    assert len(rows)==completed['runs']==len(expected)
    assert {(r['case_id'],r['method'],r['seed']) for r in rows}==expected
    native_counts=defaultdict(lambda:dict(native_errors=0,native_timeouts=0,rejected_candidates=0))
    for row in rows:
        case=cases[row['case_id']];assert sha(case['path'])==case['sha256']==row['input_sha256']
        assert row['cpu_group']==case['group'] and row['seed']==plan['root_seed'] and row['budget_seconds']==120
        artifact=Path(row.get('artifact_dir',str(folder/row['case_id']/row['method'])))
        assert artifact.resolve().is_relative_to(folder.resolve())
        output=artifact/'output.json'
        assert (sha(output) if output.exists() else None)==row['output_sha256']
        verdict=check_files(case['path'],output)
        instance=parse_instance(load_json_text(Path(case['path']).read_text()))
        score=scored_verdict(instance,verdict,{'status':row['execution_status']})
        assert all(row[k]==v for k,v in score.items()) and row['output_valid']==verdict['valid']
        if row['accepted']:assert row['wall_seconds']<=120
        meta_path=output.with_suffix('.metrics.json')
        if meta_path.exists():
            meta=json.loads(meta_path.read_text());assert row['attempts']==len(meta.get('attempts',[]))
            for attempt in meta.get('attempts',[]):
                count=native_counts[row['method']]
                count['native_errors']+='error' in attempt
                count['native_timeouts']+=attempt.get('native_timeout',False)
                count['rejected_candidates']+=bool(attempt.get('validation')) and not attempt['validation']['valid']
    return plan,rows,dict(native_counts)


def stats(rows,reference='reference'):
    methods=sorted({r['method'] for r in rows});pairs=defaultdict(dict);summaries={};comparisons={}
    for r in rows:pairs[r['case_id']][r['method']]=r
    for method in methods:
        rr=[r for r in rows if r['method']==method]
        summaries[method]=dict(runs=len(rr),accepted=sum(r['accepted'] for r in rr),sum_WA=sum(r['WA'] for r in rr),
            mean_utilization=statistics.mean(r['utilization'] for r in rr),mean_wall=statistics.mean(r['wall_seconds'] for r in rr),
            max_wall=max(r['wall_seconds'] for r in rr),timeouts=sum(r['execution_status']=='TIMEOUT' for r in rr),
            invalid=sum(not r['output_valid'] for r in rr))
        if method!=reference:
            delta=[p[method]['n']-p[reference]['n'] for p in pairs.values()]
            comparisons[method]=dict(wins=sum(d>0 for d in delta),ties=sum(d==0 for d in delta),losses=sum(d<0 for d in delta))
    for method,c in comparisons.items():
        c['waste_reduction_percent']=100*(1-summaries[method]['sum_WA']/summaries[reference]['sum_WA'])
    return dict(cases=len(pairs),runs=len(rows),stats=summaries,comparisons=comparisons)


def review_probes(name):
    folder=ROOT/'artifacts'/name;rows=json.loads((folder/'results.json').read_text())
    plan=json.loads((folder/'plan.json').read_text());completed=json.loads((folder/'COMPLETED.json').read_text())
    assert len(rows)==completed['runs']==36 and completed['results_sha256']==sha(folder/'results.json')
    verify(plan['hashes']);selection=json.loads((ROOT/'dataset_plan.json').read_text());cases={c['id']:c for c in selection['cases']}
    invalid=0
    for row in rows:
        output=folder/row['case_id']/row['profile']/'output.json';verdict=check_files(cases[row['case_id']]['path'],output)
        assert row['accepted']==(row['execution_status']=='OK' and verdict['valid'])
        assert row['n']==(verdict['n'] if row['accepted'] else 0)
        assert row['WA']==verdict['WA'];invalid+=not verdict['valid']
    return dict(runs=36,full_targets=sum(r['full_target'] for r in rows),invalid=invalid)


def table(summary):
    lines=['| Phương án | Hợp lệ | WA tổng (mm²) | Dùng vải TB | Wall TB / max |', '|---|---:|---:|---:|---:|']
    for method,s in summary['stats'].items():
        lines.append(f"| {method} | {s['accepted']}/{s['runs']} | {s['sum_WA']:.3f} | {100*s['mean_utilization']:.2f}% | {s['mean_wall']:.2f}s / {s['max_wall']:.2f}s |")
    for method,c in summary['comparisons'].items():
        lines += ['',f"{method}: tăng/hòa/giảm **{c['wins']}/{c['ties']}/{c['losses']}**, giảm tổng WA **{c['waste_reduction_percent']:.2f}%** (âm nghĩa là kém hơn)."]
    return lines


def main():
    gate=ensure_gate(JUDGE);freeze=json.loads((ROOT/'FROZEN.json').read_text());verify(freeze['hashes'])
    selection=json.loads((ROOT/'SELECTED_CANDIDATE.json').read_text());candidate=selection['mode']
    plan=json.loads((ROOT/'dataset_plan.json').read_text());main_plan,main_rows,main_native=review_full('main')
    _,dev_rows,dev_native=review_full('development');stability_plan,stability_rows,stability_native=review_full('stability')
    confirmation_plan,confirmation_rows,confirmation_native=review_full('confirmation')
    assert len(main_rows)==80 and len(dev_rows)==12 and len(stability_rows)==16
    assert {r['case_id'] for r in main_rows}=={c['id'] for c in plan['cases']}
    assert {r['case_id'] for r in stability_rows}==set(plan['stability_cases'])
    assert main_plan['root_seed']==42 and stability_plan['root_seed']==314159
    for current in [main_plan,stability_plan]:
        for group in range(4):
            order=[s['method'] for s in current['schedule'] if s['group']==group][::2]
            assert order.count('reference')==order.count(candidate)
    primary=stats([r for r in main_rows if r['dataset_phase']=='evaluation']);full=stats(main_rows)
    dev=stats(dev_rows);stability=stats(stability_rows)
    primary_pairs=defaultdict(dict);confirmation_pairs=defaultdict(dict)
    for r in main_rows:
        if r['dataset_phase']=='evaluation':primary_pairs[r['case_id']][r['method']]=r
    for r in confirmation_rows:confirmation_pairs[r['case_id']][r['method']]=r
    discordant={cid for cid,pair in primary_pairs.items() if pair[candidate]['n']!=pair['reference']['n']}
    assert set(confirmation_pairs)==discordant and len(confirmation_rows)==2*len(discordant)
    assert confirmation_plan['root_seed']==271828
    confirmation=stats(confirmation_rows) if confirmation_rows else None
    for cid in discordant:
        initial_order=[s['method'] for s in main_plan['schedule'] if s['case_id']==cid]
        repeated_order=[s['method'] for s in confirmation_plan['schedule'] if s['case_id']==cid]
        assert initial_order==list(reversed(repeated_order))
    cp=primary['comparisons'][candidate];cs=stability['comparisons'][candidate]
    all_accepted=all(r['accepted'] for r in main_rows+stability_rows)
    checks=dict(all_main_and_repeat_accepted=all_accepted,
                evaluation_WA_lower=cp['waste_reduction_percent']>1e-9,
                evaluation_more_wins_than_losses=cp['wins']>cp['losses'],evaluation_at_most_three_losses=cp['losses']<=3,
                secondary_seed_WA_lower=cs['waste_reduction_percent']>1e-9,
                secondary_more_wins_than_losses=cs['wins']>cs['losses'])
    stable=all(checks.values());recommended=candidate if stable else 'reference'
    recommendation=dict(recommended=recommended,candidate=candidate,profile=selection['profile'],stable_on_measured_benchmark=stable,
        entrypoint=str(ROOT/'solver.py' if stable else FIT/'pipeline.py'),
        checker_sha256=sha(JUDGE/'checker.py'),stability_checks=checks,
        warning='All 40 inputs were previously benchmarked; this is tuning/replication, not unseen test performance. No claim of global optimality or SOTA.')
    (ROOT/'RECOMMENDED_SOLVER.json').write_text(json.dumps(recommendation,indent=2),encoding='utf8')
    probes={n:review_probes(n) for n in ['screen','screen_known']}
    resume_note=json.loads((ROOT/'artifacts/main/COMPLETED.json').read_text()).get('superseded_completed_runs',0)
    result=dict(integrity='PASS',full120_runs=108+len(confirmation_rows),completed_full120_including_superseded=108+len(confirmation_rows)+resume_note,base_full120_runs=108,conditional_confirmation_runs=len(confirmation_rows),superseded_completed_runs=resume_note,unique_inputs=40,probe_runs=72,checker_sha256=sha(JUDGE/'checker.py'),
                development=dev,primary_evaluation=primary,main_all40=full,secondary_seed=stability,
                conditional_confirmation=confirmation,native_diagnostics=dict(main=main_native,development=dev_native,stability=stability_native,confirmation=confirmation_native),
                probes=probes,recommendation=recommendation)
    lines=['# PackingSolver: nghiên cứu native và đối chứng đủ 120s', '',
           f"**Bản khuyến nghị: `{recommended}`. Ứng viên `{candidate}` / `{selection['profile']}` {'đạt' if stable else 'chưa đạt'} cổng ổn định đã đặt trước.**",'',
           f"{108+len(confirmation_rows)} lượt full-budget được đưa vào bảng đối chứng trên đúng 40 input cũ (108 lượt theo lịch ban đầu và {len(confirmation_rows)} lượt xác nhận có điều kiện), cộng 72 native probe ngắn phục vụ screening. "
           '36 evaluation là kết quả chính, 4 development dùng chọn cấu hình, 8 ca được lặp thêm với seed khác. '
           'Mọi lượt full-budget chặn ngoài ở 120s, gồm startup/IO/search/kiểm tra nội bộ/ghi output; chấm độc lập chạy sau deadline.','',
           '## Kết quả chính: cùng 36 evaluation, root seed 42','']+table(primary)
    if resume_note:
        lines += ['', 'Đợt main được tạm dừng theo yêu cầu để sleep máy: giữ 48 lượt của 24 cặp đã đủ, chạy tiếp 32 lượt sau khi mở máy. '
                  'Một lượt reference đã hoàn tất nhưng chưa đủ cặp được lưu nguyên trong checkpoint và chạy lại cùng counterpart; '
                  'không có cặp so sánh nào ghép hai phía trước/sau sleep. Các lượt bị ngắt không được chấm như timeout hoặc dùng ngân sách còn dở; '
                  'mỗi lượt chạy lại nhận đủ 120s. PAUSED.json và artifacts/resume_1/ ghi toàn bộ lịch sử; mã solver/checker/binary không đổi.']
    lines += ['', '| Input | CPU group | Reference n | Candidate n | Delta n |', '|---|---:|---:|---:|---:|']
    pairs=defaultdict(dict)
    for r in main_rows:
        if r['dataset_phase']=='evaluation':pairs[r['case_id']][r['method']]=r
    for cid,pair in sorted(pairs.items()):
        r=pair['reference'];c=pair[candidate]
        lines.append(f"| {cid} | {r['cpu_group']} | {r['n']} | {c['n']} | {c['n']-r['n']:+d} |")
    lines += ['', '## Kiểm tra đổi seed trên 8 ca đã chọn trước', '',
              'Root seed 314159 tạo chuỗi native không trùng root seed 42–49. Đây là đổi seed trên cùng hình học, không phải thêm tám input mới.','']+table(stability)
    secondary_pairs=defaultdict(dict)
    for row in stability_rows:secondary_pairs[row['case_id']][row['method']]=row
    lines += ['', '| Input | Reference n seed314159 | Candidate n seed314159 | Delta seed42 | Delta seed314159 |', '|---|---:|---:|---:|---:|']
    for cid,pair in sorted(secondary_pairs.items()):
        original=primary_pairs[cid]
        lines.append(f"| {cid} | {pair['reference']['n']} | {pair[candidate]['n']} | {original[candidate]['n']-original['reference']['n']:+d} | {pair[candidate]['n']-pair['reference']['n']:+d} |")
    lines += ['', '## Cổng đánh giá ổn định đã khai báo trước', '']
    for name,passed in checks.items():lines.append(f"- {'PASS' if passed else 'FAIL'}: {name}")
    lines += ['', 'Cổng yêu cầu mọi output hợp lệ/dưới hạn; WA giảm và số ca tăng nhiều hơn giảm ở cả 36 evaluation lẫn 8 ca đổi seed; '
              'không quá 3 ca giảm trên 36 evaluation. Đây chỉ là bằng chứng trong mẫu đo, không chứng minh ổn định ở toàn bộ 1000 file hoặc máy chấm BTC.', '',
              '## Xác nhận có điều kiện trên toàn bộ ca có chênh lệch', '',
              'Root seed 271828, chạy cả ca tăng lẫn ca giảm; thứ tự phương án đảo lại so với từng ca gốc. '
              'Quy tắc bổ sung ghi khi main đã có 36/80 lượt, trước khi main hoàn tất. Đây là xác nhận có chọn mẫu sau quan sát, '
              'không gộp vào ước lượng cải thiện toàn tập hoặc thay cổng tám ca ban đầu.','']
    if confirmation:lines += table(confirmation)
    lines += ['', '| Input | Delta n seed42 | Delta n seed271828 |', '|---|---:|---:|']
    for cid in sorted(discordant):
        p=primary_pairs[cid];c=confirmation_pairs[cid]
        lines.append(f"| {cid} | {p[candidate]['n']-p['reference']['n']:+d} | {c[candidate]['n']-c['reference']['n']:+d} |")
    lines += ['',
              '## Toàn bộ 40 input ở seed 42 (bao gồm development)', '']+table(full)
    lines += ['', '## Development chọn giữa hai controller', '']+table(dev)
    lines += ['', '## Đã áp dụng gì và tại sao', '',
              '- Đối chiếu 18 file nguồn của release pinned, xác minh zip/exe trùng binary cũ; không thay engine.',
              '- So chín cấu hình: auto open/feasibility, tree riêng, tree ratio thấp/0, local riêng, periodic riêng và maximal spaces. Xem RESEARCH.md và hai thư mục screen.',
              '- Probe reference+1 chưa có target thành công trong 24s. Probe mức reference chọn local_feasible: 4/4 target, mean 10,24s; auto_feasible 4/4, mean 11,80s. Không coi đây là kết quả tối ưu 120s.',
              '- research_search: prior mật độ 0,82 như reference, tối đa tám lượt; hai lượt đầu tối đa 24s, sau đó tối đa 48s; ưu tiên tìm đủ số bộ thay vì tiếp tục thu ngắn strip của một số bộ đã cố định.',
              '- reference_tail: gọi đúng reference cũ để lấy incumbent mới trong run, sau đó tìm thêm best+1 bằng local_feasible trong thời gian còn lại. Tối đa hai lượt, seed gốc+4/+5. Không đọc sẵn output của run khác.',
              '- Cả hai chừa 8s; thay đổi gồm objective/engine/lịch tìm kiếm nên chưa quy công riêng từng yếu tố. Không warm-start layout giữa các process; CLI không expose initial-solution.', '',
              '## Kiểm chứng và giới hạn', '',
              f"Checker giữ nguyên SHA `{sha(JUDGE/'checker.py')}`, gate `{gate['qa_gate_sha256']}`. Binary `{sha(EXE)}` không đổi. "
              'Khe 1mm, epsilon 1e-6mm, biên/hình gốc/không mirror vẫn như trước.', '',
              '21 test đạt: native adapter 100% statement coverage, controller 96,30%. Kiểm lại đủ lịch, hash input/source/output/results, điểm và deadline; tái chấm mọi output/probe bằng checker cũ.', '',
              'Một native output maximal-spaces trong screening bị loại vì khe khoảng 0,9999976357mm. Giữ cả nghiệm lỗi, không nới epsilon. Controller mới chỉ nhận candidate qua checker và giữ incumbent khi candidate lỗi.', '',
              'Tất cả dữ liệu đã được dùng ở đợt trước. Chọn cấu hình bằng bốn development, khóa trước khi xem đối chứng mới; kết quả là tuning/replication trên cùng benchmark, không phải test chưa thấy. '
              'Tham số và cohort/seed thứ hai được ghi trước; không đổi cấu hình giữa đợt.', '',
              'Mỗi cặp cùng ba logical CPU; bốn nhóm P/E/SMT không trùng chạy đồng thời và chia sẻ RAM/thermal. Thứ tự hai phương án cân bằng trong từng group. '
              'Chưa đo peak RSS, chưa chạy hết 1000 input, chưa đối chiếu checker chính thức. Các seed lặp không phải nhiều hình học độc lập.', '',
              '## Artifact', '',
              'RESEARCH.md: nguồn và ma trận tối ưu. README.md: cách chạy bản được khuyến nghị và bản thử. COMMANDS.md: file/lệnh. '
              'dataset_plan.json/FOLLOWUP_PLAN.json: cùng input và quy tắc chọn. FROZEN.json/SELECTED_CANDIDATE.json: khóa trước đối chứng. '
              'artifacts/{development,main,stability,confirmation,screen,screen_known}: plan, results, output, judge, metrics, native certificates/logs. '
              'artifacts_manifest.json: hash artifact cuối đợt.']
    (ROOT/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    (ROOT/'artifacts/final_summary.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(dict(integrity='PASS',primary=primary,secondary=stability,recommendation=recommendation),indent=2))

if __name__=='__main__':main()
