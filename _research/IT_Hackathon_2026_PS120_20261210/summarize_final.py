"""Rejudge every recorded output; report both experiments without pooling holdouts."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).parent.resolve()
JUDGE = ROOT.parent / 'IT_Hackathon_2026_CHECKER_20261210'
sys.path.insert(0, str(JUDGE))
from benchmark_fair import ensure_gate, sha, scored_verdict
from checker import check_files, parse_instance, load_json_text

METHODS = ['reference', 'adaptive', 'frontier']


def review(name):
    folder = ROOT / 'artifacts' / name
    completion = json.loads((folder / 'COMPLETED.json').read_text())
    plan = json.loads((folder / 'plan.json').read_text())
    rows = json.loads((folder / 'results.json').read_text())
    assert sha(folder / 'plan.json') == completion['plan_sha256']
    assert sha(folder / 'results.json') == completion['results_sha256']
    for path, expected in plan['hashes'].items():
        assert sha(path) == expected, path
    cases = {c['id']: c for c in plan['cases']}
    expected_pairs = {(c['id'], m) for c in cases.values() for m in c['method_order']}
    assert len(rows) == len(expected_pairs) == completion['runs']
    assert {(r['case_id'], r['method']) for r in rows} == expected_pairs
    pairs = defaultdict(dict)
    attempts = defaultdict(Counter)
    for row in rows:
        case = cases[row['case_id']]
        assert sha(case['path']) == case['sha256'] == row['input_sha256']
        assert row['budget_seconds'] == 120 and row['seed'] == 42
        assert row['cpu_group'] == case['group']
        output = folder / row['case_id'] / row['method'] / 'output.json'
        assert (sha(output) if output.exists() else None) == row['output_sha256']
        instance = parse_instance(load_json_text(Path(case['path']).read_text()))
        verdict = check_files(case['path'], output)
        score = scored_verdict(instance, verdict, {'status': row['execution_status']})
        for key, value in score.items():
            assert row[key] == value, (name, row['case_id'], key)
        assert row['output_valid'] == verdict['valid']
        if row['accepted']:
            assert row['wall_seconds'] <= 120
        meta_path = output.with_suffix('.metrics.json')
        if meta_path.exists():
            meta = json.loads(meta_path.read_text())
            assert row['attempts'] == len(meta.get('attempts', []))
            for attempt in meta.get('attempts', []):
                counts = attempts[row['method']]
                counts['attempts'] += 1
                counts['no_certificate'] += attempt.get('status') == 'no_feasible_certificate'
                counts['errors'] += 'error' in attempt
        pairs[row['case_id']][row['method']] = row
    methods = [m for m in METHODS if any(r['method'] == m for r in rows)]
    stats = {}
    for method in methods:
        rr = [r for r in rows if r['method'] == method]
        stats[method] = {
            'runs': len(rr), 'accepted': sum(r['accepted'] for r in rr),
            'invalid_geometry': sum(not r['output_valid'] for r in rr),
            'timeouts': sum(r['execution_status'] == 'TIMEOUT' for r in rr),
            'sum_WA': sum(r['WA'] for r in rr),
            'mean_utilization': statistics.mean(r['utilization'] for r in rr),
            'mean_wall_seconds': statistics.mean(r['wall_seconds'] for r in rr),
            'max_wall_seconds': max(r['wall_seconds'] for r in rr),
            'mean_judge_seconds': statistics.mean(r['judge_seconds'] for r in rr),
            **attempts[method],
        }
    comparison = {}
    if 'reference' in methods:
        for method in methods[1:]:
            deltas = [p[method]['n'] - p['reference']['n'] for p in pairs.values()]
            comparison[method] = {
                'wins': sum(d > 0 for d in deltas), 'ties': sum(d == 0 for d in deltas),
                'losses': sum(d < 0 for d in deltas),
                'waste_reduction_percent': 100 * (1 - stats[method]['sum_WA'] / stats['reference']['sum_WA']),
            }
    result = dict(integrity='PASS', cases=len(cases), runs=len(rows), stats=stats,
                  comparisons=comparison, elapsed_batch_seconds=completion['elapsed_seconds'])
    (folder / 'verified_summary.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    return result, pairs


def table(summary):
    lines = ['| Bản | Hợp lệ | Tổng WA (mm²) | Dùng vải TB | Wall time TB / max |',
             '|---|---:|---:|---:|---:|']
    for method, s in summary['stats'].items():
        lines.append(f"| {method} | {s['accepted']}/{s['runs']} | {s['sum_WA']:.3f} | "
                     f"{100*s['mean_utilization']:.2f}% | {s['mean_wall_seconds']:.2f}s / {s['max_wall_seconds']:.2f}s |")
    for method, c in summary['comparisons'].items():
        lines += ['', f"{method} so reference: tăng/hòa/giảm **{c['wins']}/{c['ties']}/{c['losses']}**; "
                  f"giảm tổng WA **{c['waste_reduction_percent']:.2f}%** (âm là kém hơn)."]
    return lines


def main():
    gate = ensure_gate(JUDGE)
    for filename in ['FROZEN_MODEL.json', 'FROZEN_FRONTIER.json']:
        freeze = json.loads((ROOT / filename).read_text())
        for path, expected in freeze['hashes'].items():
            assert sha(path) == expected, path
    a, ap = review('evaluation_frozen_v1')
    da, dap = review('development_v1')
    db, dbp = review('development_frontier')
    b, bp = review('final_evaluation_frontier')
    assert not set(ap) & set(bp)
    assert set(dap) == set(dbp) and len(dap) == 4
    assert not set(dap) & (set(ap) | set(bp))
    unique_inputs = len(set(ap) | set(bp) | set(dap))
    assert unique_inputs == 40
    final_plan = json.loads((ROOT / 'final_plan.json').read_text())
    excluded = set(final_plan['excluded_inputs'])
    assert not {cid + '.json' for cid in bp} & excluded
    evaluation_cases = [c for c in final_plan['cases'] if c['phase'] == 'evaluation']
    for group in range(4):
        group_cases = [c for c in evaluation_cases if c['group'] == group]
        assert len(group_cases) == 3
        for position in range(3):
            assert {c['method_order'][position] for c in group_cases} == set(METHODS)
    # Selection rule: all outputs accepted, lowest total waste, then mean time if waste tied.
    eligible = [m for m in METHODS if b['stats'][m]['accepted'] == len(bp)]
    assert eligible, 'No candidate passed all final inputs'
    best_wa = min(b['stats'][m]['sum_WA'] for m in eligible)
    tied = [m for m in eligible if abs(b['stats'][m]['sum_WA'] - best_wa) < 0.01]
    selected = min(tied, key=lambda m: b['stats'][m]['mean_wall_seconds'])
    entrypoints = {
        'reference': str(ROOT.parent / 'IT_Hackathon_2026_FIT_FIX_20261210' / 'pipeline.py'),
        'adaptive': str(ROOT / 'solver.py'), 'frontier': str(ROOT / 'solver_frontier.py')}
    selection = dict(selected=selected, entrypoint=entrypoints[selected],
                     entrypoint_sha256=sha(entrypoints[selected]),
                     rule='All 12 accepted; minimum final-B total WA; if within 0.01mm2 choose lower mean wall time',
                     final_results_sha256=sha(ROOT / 'artifacts/final_evaluation_frontier/results.json'))
    (ROOT / 'SELECTED_SOLVER.json').write_text(json.dumps(selection, indent=2), encoding='utf8')
    # Preserve the B-only ranking above. Separately review stability for the default.
    # V1 was frozen before both A and B; their 36 paired runs may be pooled for V1.
    pooled_v1 = {
        m: {'sum_WA': a['stats'][m]['sum_WA'] + b['stats'][m]['sum_WA'],
            'mean_wall_seconds': (24*a['stats'][m]['mean_wall_seconds'] + 12*b['stats'][m]['mean_wall_seconds'])/36}
        for m in ['reference', 'adaptive']}
    pooled_v1['waste_increase_percent'] = 100 * (pooled_v1['adaptive']['sum_WA']/pooled_v1['reference']['sum_WA'] - 1)
    recommended = 'reference' if selected == 'adaptive' and pooled_v1['waste_increase_percent'] > 0 else selected
    recommendation = dict(recommended=recommended, entrypoint=entrypoints[recommended],
                          entrypoint_sha256=sha(entrypoints[recommended]),
                          rationale='Post-benchmark stability judgment; B-only selection rule and result remain unchanged. V1 is worse over all 36 inputs frozen before evaluation; do not promote on its small B-only gain.'
                          if recommended != selected else 'Same as the B-only selection; inspect sample and seed limitations.')
    (ROOT / 'RECOMMENDED_SOLVER.json').write_text(json.dumps(recommendation, indent=2), encoding='utf8')
    total_runs = sum(x['runs'] for x in [a, da, db, b])
    total_accepted = sum(s['accepted'] for x in [a, da, db, b] for s in x['stats'].values())
    lines = ['# PackingSolver: đối chứng controller với giới hạn 120 giây', '',
             f"**Giữ `{recommended}` làm bản chính.** Xếp hạng theo quy tắc tập B chọn `{selected}`, nhưng quyết định dùng mặc định còn xét độ ổn định trên dữ liệu đã đo. "
             'Đây là kết quả mẫu cục bộ, chưa phải kết quả checker chính thức.', '',
             f'Đã chạy **{total_runs} lượt trên 40 input BTC riêng biệt**: 4 development, 24 evaluation A, 12 evaluation B. '
             f'Checker độc lập nhận {total_accepted}/{total_runs} output. Mọi lượt có giới hạn ngoài 120 giây, tính cả startup/IO/tìm kiếm/ghi output.', '',
             '## Tập B: đối chứng cuối trên 12 input mới', '']
    lines += table(b)
    lines += ['', '| Input | CPU group | Reference n | V1 adaptive n | V2 frontier n |', '|---|---:|---:|---:|---:|']
    for cid, pair in sorted(bp.items()):
        lines.append(f"| {cid} | {pair['reference']['cpu_group']} | {pair['reference']['n']} | {pair['adaptive']['n']} | {pair['frontier']['n']} |")
    lines += ['', '## Tập A: giữ đầy đủ thí nghiệm đầu trên 24 input', ''] + table(a)
    lines += ['', '## Quyết định dùng mặc định sau khi xem độ ổn định', '',
              f"V1 đã khóa trước cả A/B, nên có thể tổng hợp 36 input cho V1/reference: tổng WA reference **{pooled_v1['reference']['sum_WA']:.3f}mm²**, "
              f"V1 **{pooled_v1['adaptive']['sum_WA']:.3f}mm²**; V1 tăng vải thừa **{pooled_v1['waste_increase_percent']:.2f}%**. "
              f"Thời gian trung bình tương ứng **{pooled_v1['reference']['mean_wall_seconds']:.2f}s / {pooled_v1['adaptive']['mean_wall_seconds']:.2f}s**.", '',
              'V1 nhỉnh nhẹ trên B nhưng giảm trên A lớn hơn; V2 không thắng reference trên B. Vì vậy chưa có bằng chứng cải thiện đủ ổn định để thay controller reference. '
              'Đây là nhận định thận trọng sau benchmark, không phải quy tắc đã đăng ký trước. Xếp hạng theo quy tắc B vẫn giữ nguyên trong SELECTED_SOLVER.json; '
              'RECOMMENDED_SOLVER.json ghi bản được khuyến nghị làm mặc định. Không gộp A cho V2 vì V2 được thiết kế sau khi đọc A.']
    lines += ['', 'Tập A được khóa trước khi đánh giá V1. Sau khi đọc một phần A, em thiết kế V2; '
              'vì vậy A là dữ liệu chẩn đoán cho V2. B loại toàn bộ A, development và sáu input đã benchmark từ đợt trước. '
              'Không gộp A/B để quảng cáo mức cải thiện V2.', '',
              '## Development (không tính vào kết quả chính)', ''] + table(da) + [''] + table(db)
    lines += ['', '## Các thay đổi thực sự', '',
              '- Engine duy nhất là PackingSolver native, binary đã có sẵn; không cài/build lại. Dùng lõi chuyển đổi polygon/circle và sửa khe biên cũ nguyên SHA.',
              '- Reference: bốn lần tìm tối đa 24s, seed 42–45; target ban đầu dựa cận diện tích. Chạy trong cùng hạn ngoài 120s; không bắt buộc dùng hết thời gian.',
              '- V1 adaptive: bắt đầu baseline+1, dùng độ dài strip đã tìm được để chọn target; bốn lượt thời gian tăng dần, seed 42–45. Giữ incumbent hợp lệ.',
              '- V2 frontier: giữ chính sách target của V1, tăng tối đa sáu lượt; năm lượt đầu tối đa 12s và lượt cuối dùng phần còn lại sau dự phòng. Seed 42–47, có thêm seed 46/47 so reference.',
              '- Hai bản mới chừa 8s để kiểm tra/ghi kết quả; harness ngoài vẫn chặn thật ở 120s và tính output trễ là thất bại. Mỗi thay đổi gồm cả chính sách tìm và phân phối thời gian; chưa có ablation riêng.',
              '- `workers=3` giữ tương thích CLI/metadata; không sửa số thread mặc định native. Harness ghim tiến trình và con vào ba logical CPU.', '',
              '## Kiểm tra và giới hạn của bằng chứng', '',
              f"Checker v1.0.1 giữ nguyên SHA `{sha(JUDGE / 'checker.py')}`; epsilon 1e-6mm, khe 1mm, không nới biên. Gate corpus/QA: `{gate['qa_gate_sha256']}`.", '',
              '13 test V1 đạt (85% statement coverage) và 8 test V2 đạt (100%). Tái chấm mọi output bằng checker cũ, '
              'đối chiếu SHA source/input/output, đủ lịch chạy, deadline và điểm. Không thay dữ liệu khó hay dừng ca xấu.', '',
              'Hai tập chọn có seed cố định và phân tầng theo 12 phân vị diện tích/bộ từ 1000 file train đã audit. '
              'Không có nhãn tối ưu; có thể còn cùng họ hình. Mới dùng một seed gốc/input, chưa đo peak RSS và chưa kiểm hết 1000 file ở 120s.', '',
              'Bốn nhóm CPU [0,1,2], [4,5,6], [8,9,10], [12,13,14] chạy song song; trong mỗi input các phương án lần lượt cùng nhóm. '
              'CPU P/E/SMT và tài nguyên nhiệt/RAM dùng chung nên còn nhiễu wall-time. A cân bằng thứ tự toàn mẫu nhưng cố định trong nhóm; '
              'B cân bằng cả vị trí phương án trong từng nhóm. Không so thời gian tuyệt đối với đợt 40s trước.', '',
              '## Chạy lại và artifact', '',
              'Xem README.md cho lệnh chạy solver được chọn, COMMANDS.md cho nhật ký và file đã tạo. '
              'SELECTED_SOLVER.json lưu người thắng theo quy tắc B, RECOMMENDED_SOLVER.json lưu khuyến nghị dùng mặc định; cả hai trỏ đúng entrypoint đã bench. '
              'FROZEN_MODEL.json/FROZEN_FRONTIER.json lưu khóa trước mỗi evaluation. '
              'results.json/csv, output.json, metrics, judge và native logs nằm trong từng thư mục artifacts. '
              'artifacts_manifest.json ghi hash toàn bộ artifact bền vững.']
    (ROOT / 'RESULTS.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    result = dict(integrity='PASS', checker_sha256=sha(JUDGE / 'checker.py'),
                  total_runs=total_runs, total_accepted=total_accepted, unique_inputs=unique_inputs,
                  development_v1=da, evaluation_A=a, development_v2=db, evaluation_B=b, selection=selection,
                  pooled_v1_stability=pooled_v1, recommendation=recommendation)
    (ROOT / 'artifacts/final_summary.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
