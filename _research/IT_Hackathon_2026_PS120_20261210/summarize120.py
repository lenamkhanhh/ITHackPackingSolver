"""Rejudge frozen runs and report development separately from evaluation."""
from collections import defaultdict
import json
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).parent.resolve()
JUDGE=ROOT.parent/'IT_Hackathon_2026_CHECKER_20261210'
sys.path.insert(0,str(JUDGE))
from benchmark_fair import ensure_gate,sha
from checker import check_files


def review(folder):
    completion=json.loads((folder/'COMPLETED.json').read_text())
    plan=json.loads((folder/'plan.json').read_text())
    rows=json.loads((folder/'results.json').read_text())
    assert completion['plan_sha256']==sha(folder/'plan.json')
    assert completion['results_sha256']==sha(folder/'results.json')
    for path,expected in plan['hashes'].items():assert sha(path)==expected,path
    cases={c['id']:c for c in plan['cases']}
    assert len(rows)==len(cases)*2==completion['runs']
    assert len({(r['case_id'],r['method']) for r in rows})==len(rows)
    pairs=defaultdict(dict)
    attempt_counts=defaultdict(lambda:{'attempts':0,'full_target_successes':0,'no_certificate':0,'errors':0})
    for row in rows:
        case=cases[row['case_id']]
        assert row['budget_seconds']==120 and row['seed']==42 and row['cpu_group']==case['group']
        assert sha(case['path'])==row['input_sha256']==case['sha256']
        output=folder/row['case_id']/row['method']/'output.json'
        if output.exists():assert sha(output)==row['output_sha256']
        verdict=check_files(case['path'],output)
        accepted=verdict['valid'] and row['execution_status']=='OK'
        assert row['accepted']==accepted and row['n']==(verdict['n'] if accepted else 0)
        if accepted:
            assert row['wall_seconds']<=120 and row['WA']==verdict['WA']
        else:
            source=json.loads(Path(case['path']).read_text());assert row['WA']==source['L']*source['W']
        meta=output.with_suffix('.metrics.json')
        if meta.exists():
            for attempt in json.loads(meta.read_text()).get('attempts',[]):
                count=attempt_counts[row['method']];count['attempts']+=1
                count['full_target_successes']+=bool(attempt.get('validation',{}).get('valid') and attempt.get('validation',{}).get('n')==attempt.get('target_n'))
                count['no_certificate']+=attempt.get('status')=='no_feasible_certificate'
                count['errors']+='error' in attempt
        pairs[row['case_id']][row['method']]=row
    wins=sum(p['adaptive']['n']>p['reference']['n'] for p in pairs.values())
    losses=sum(p['adaptive']['n']<p['reference']['n'] for p in pairs.values())
    stats={}
    for method in ['reference','adaptive']:
        rr=[r for r in rows if r['method']==method]
        stats[method]={'accepted':sum(r['accepted'] for r in rr),'sum_WA':sum(r['WA'] for r in rr),
            'mean_utilization':statistics.mean(r['utilization'] for r in rr),
            'mean_wall_seconds':statistics.mean(r['wall_seconds'] for r in rr),
            'max_wall_seconds':max(r['wall_seconds'] for r in rr),**attempt_counts[method]}
    summary={'phase':plan['phase'],'integrity':'PASS','cases':len(pairs),'runs':len(rows),
        'wins':wins,'ties':len(pairs)-wins-losses,'losses':losses,'stats':stats,
        'waste_reduction_percent':100*(stats['reference']['sum_WA']-stats['adaptive']['sum_WA'])/stats['reference']['sum_WA'],
        'elapsed_batch_seconds':completion['elapsed_seconds']}
    (folder/'verified_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    return summary,pairs


def main():
    ensure_gate(JUDGE)
    selection=json.loads((ROOT/'dataset_plan.json').read_text())
    freeze=json.loads((ROOT/'FROZEN_MODEL.json').read_text())
    assert sha(ROOT/'solver.py')==freeze['solver_sha256']
    assert sha(ROOT/'dataset_plan.json')==freeze['dataset_plan_sha256']
    for path,expected in freeze['hashes'].items():assert sha(path)==expected
    development,dev_pairs=review(ROOT/'artifacts/development_v1')
    evaluation,eval_pairs=review(ROOT/'artifacts/evaluation_frozen_v1')
    assert not set(dev_pairs)&set(eval_pairs)
    previous=json.loads((JUDGE/'artifacts/fair_40s_v2/plan.json').read_text())
    previously_seen={c['id'] for c in previous['cases']}
    assert not previously_seen&set(eval_pairs)
    lines=['# PackingSolver chính — tối ưu controller và benchmark 120 giây','',
        '## Thiết kế thí nghiệm','',
        '28 input BTC khác nhau: 4 development đã biết, 24 evaluation mới được chọn trước bằng seed 20261210. '
        'Tập mới lấy hai input từ mỗi trong 12 phân vị diện tích/bộ, loại toàn bộ sáu input đã benchmark trước. '
        'Đây là holdout cho quyết định controller; các input vẫn có thể cùng họ polygon. Không có nhãn tối ưu cho các ca BTC.','',
        'Mỗi input chạy PackingSolver reference và adaptive với cùng seed gốc 42 và cùng giới hạn ngoài 120 giây. '
        'Tổng cộng 56 lượt solver; checker v1.0.1 và epsilon/khe cũ giữ nguyên hash. Native binary và lõi sửa khe/biên trước đó không đổi.','',
        'Bốn nhóm CPU [0,1,2], [4,5,6], [8,9,10], [12,13,14] chạy song song. Trong mỗi input, hai phương án chạy lần lượt trên đúng cùng nhóm. '
        'Thứ tự cân bằng ở mức toàn mẫu; trong từng nhóm CPU thứ tự cố định do cách chia nhóm. CPU P/E/SMT, RAM và thermal limit có thể khác nhau; '
        'không so thời gian tuyệt đối với bảng 40 giây chạy tuần tự trước. Đây không phải môi trường chấm chính thức của BTC.','',
        'Wall time tính cả Python startup, đọc/chuyển input, tìm kiếm, kiểm tra nội bộ và ghi output. '
        'Checker độc lập chạy sau, thời gian chấm báo riêng. Lỗi/timeout/mất output/vi phạm hình học bị tính n=0, WA=LW; không cứu output ghi trễ.','',
        '## Thay đổi controller','',
        '| Thành phần | Reference | Adaptive |','|---|---|---|',
        '| Engine chính | PackingSolver | PackingSolver |',
        '| Target đầu | Khoảng 82% cận diện tích | Baseline + 1 bộ |',
        '| Target sau khi có nghiệm | Tăng từng bộ | Ước lượng từ chiều dài strip, chặn trong cận diện tích |',
        '| Khi chưa có chứng chỉ | Giảm một bộ | Thu khoảng tìm giữa incumbent và target; thử lại lân cận với seed sau |',
        '| Ngân sách native | Tối đa 24s/lượt, bốn lượt | Tỷ lệ phần thời gian còn lại 12%/23%/40%/100%, dự phòng 8s |',
        '| Seed native | 42,43,44,45 | 42,43,44,45 |','',
        'Một lần heuristic thất bại không chứng minh target bất khả thi. Controller không warm-start geometry giữa các lượt; '
        'chỉ dùng thống kê strip và giữ nghiệm tốt nhất. Thay đổi được đánh giá là cả lựa chọn target lẫn sử dụng thêm thời gian được phép, '
        'chưa có ablation để quy công riêng cho một thành phần.','',
        '13 unit/integration tests mới đạt; solver statement coverage 85%. Các ca nhỏ có nghiệm tối ưu cũ vẫn đạt đúng. '
        'Bản adaptive được khóa sau development bằng FROZEN_MODEL.json trước khi chạy evaluation; không sửa solver theo kết quả evaluation.','']
    for title,summary,pairs in [('Development — dùng để quyết định khóa phiên bản',development,dev_pairs),
                                ('Evaluation — kết quả chính trên 24 input mới',evaluation,eval_pairs)]:
        lines += ['## '+title,'','| Phương án | Output được nhận | Tổng WA (mm²) | Dùng vải trung bình | Mean / max wall time |',
                  '|---|---:|---:|---:|---:|']
        for method in ['reference','adaptive']:
            s=summary['stats'][method]
            lines.append(f"| {method} | {s['accepted']}/{summary['cases']} | {s['sum_WA']:.3f} | {100*s['mean_utilization']:.2f}% | {s['mean_wall_seconds']:.2f}s / {s['max_wall_seconds']:.2f}s |")
        lines += ['',f"Adaptive tăng/hòa/giảm số bộ: **{summary['wins']}/{summary['ties']}/{summary['losses']}**. "
                  f"Mức giảm tổng WA so reference: **{summary['waste_reduction_percent']:.2f}%** (âm nghĩa là xấu hơn).",'',
                  '| Input | Nhóm CPU | Reference n | Adaptive n | Chênh n |','|---|---:|---:|---:|---:|']
        for cid,p in sorted(pairs.items()):
            lines.append(f"| {cid} | {p['reference']['cpu_group']} | {p['reference']['n']} | {p['adaptive']['n']} | {p['adaptive']['n']-p['reference']['n']:+d} |")
        lines += ['']
    ref,adapt=evaluation['stats']['reference'],evaluation['stats']['adaptive']
    quality_better=adapt['sum_WA']<ref['sum_WA']-0.01
    quality_tied=abs(adapt['sum_WA']-ref['sum_WA'])<0.01
    promote=adapt['accepted']==24 and (quality_better or (quality_tied and adapt['mean_wall_seconds']<ref['mean_wall_seconds']))
    verdict='Dùng adaptive làm lựa chọn chính cho bộ dữ liệu đã đo; tiếp tục theo dõi các ca giảm.' if promote else \
        'Chưa thay controller reference bằng adaptive: bản thử chưa cải thiện tổng WA trên evaluation hoặc chưa giữ đủ độ hợp lệ. Reference vẫn là lựa chọn chính.'
    lines += ['## Quyết định sau benchmark','',verdict,'',
        'Quyết định này dựa trên mẫu evaluation hiện tại, không phải chứng minh SOTA hay tối ưu. Chỉ có một seed gốc trên mỗi input, '
        'chưa đo peak RSS và chưa chạy hết 1000 input. Không sửa/ngừng các ca xấu để làm đẹp tổng. '
        'Đổi thứ tự/cấu hình phần cứng hoặc seed có thể đổi kết quả do wall-time và nhiều luồng.','',
        '## Artifact','',
        '- dataset_plan.json: selection trước tuning, input SHA, CPU groups và thứ tự cặp.',
        '- FROZEN_MODEL.json: hash source trước evaluation.',
        '- artifacts/development_v1/ và evaluation_frozen_v1/: plan, results JSON/CSV, raw output, metrics, judge và logs.',
        '- verified_summary.json: kết quả đọc lại và chấm lại toàn bộ output; hash/deadline/score đã đối chiếu.',
        '- solver.py: controller mới, tái dùng lõi/binary của bản sửa khe biên.',
        '- COMMANDS.md và artifacts_manifest.json: nhật ký, file và hash.']
    (ROOT/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    result={'development':development,'evaluation':evaluation,'promote_adaptive':promote,'verdict':verdict}
    (ROOT/'artifacts/final_summary.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
