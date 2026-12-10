"""Report only a completed, frozen, independently judged benchmark."""
from collections import defaultdict
from functools import cmp_to_key
import json
from pathlib import Path


ROOT = Path(__file__).parent
RUN = ROOT/"artifacts/fair_40s_v2"
METHODS = ["baseline", "packingsolver", "sparrow", "portfolio"]


def main():
    if not (RUN/"COMPLETED.json").exists():
        raise RuntimeError("Do not publish partial benchmark as completed")
    plan = json.loads((RUN/"plan.json").read_text())
    rows = json.loads((RUN/"results.json").read_text())
    assert len(rows) == len(plan["schedule"]) == 48
    audit = json.loads((ROOT/"artifacts/corpus_audit.json").read_text())
    qa = json.loads((ROOT/"artifacts/qa_gate.json").read_text())
    groups = defaultdict(dict)
    for row in rows:
        groups[(row["kind"], row["case_id"], row["seed"])][row["method"]] = row
    lines = ["# Benchmark với checker độc lập", "",
        "Chỉ dùng run hoàn tất `artifacts/fair_40s_v2`. Không trộn lượt fair_40s bị hủy hoặc số đo từ nghiên cứu trước.", "",
        "## Kiểm duyệt hoàn tất trước khi benchmark", "",
        f"- {audit['passed']}/{audit['cases']} ca chuẩn khớp giữa expectation thiết kế, GEOS/SVD, exhaustive pairs và oracle scalar nhỏ.",
        f"- {qa['tests']} tests đạt; statement coverage checker {qa['checker_statement_coverage_percent']:.2f}%.",
        "- 200 proper rotations, 200 reflections và 200 scale mutations, seed 20261210.",
        "- 1000/1000 input BTC qua kiểm tra schema/hình học; đây không phải chạy 1000 lần solver.",
        "- Gate gắn SHA của checker/corpus/test/harness. Benchmark kiểm tra gate trước mỗi lượt.", "",
        "Kiểm duyệt cục bộ bởi agent, có oracle đối chiếu và chứng minh cho các ca nhỏ; chưa được BTC hay người kiểm định bên ngoài chứng nhận.", "",
        "## Giao thức dùng chung", "",
        "48 lượt = 6 input BTC × 4 phương án ở seed 42, 4 ca có nghiệm tối ưu biết trước × 4 phương án, "
        "và hai input BTC × 4 phương án lặp seed 43. Cả bốn cách đều dùng cùng input và seed trong mỗi nhóm.", "",
        f"Ngân sách **{plan['budget_seconds']:g} giây wall time** mỗi lượt; CPU affinity **{plan['cpu_affinity']}** "
        "(ba CPU logic, không đồng nghĩa ba core vật lý), chạy tuần tự và xáo trộn thứ tự theo lịch đã khóa. "
        "Sparrow đặt ba worker; PackingSolver giữ thread mặc định nhưng bị cùng affinity. Không dùng GPU.", "",
        "Wall time tính cả Python startup, đọc/chuyển dữ liệu, tìm kiếm, checker nội bộ và ghi output. "
        "Thời gian checker độc lập báo riêng. Timeout/nonzero exit/missing output/invalid output ⇒ n=0, WA=LW. "
        "Không cứu output ghi trễ. Baseline được kết thúc sớm.", "",
        "Các tên `packingsolver`/`sparrow`/`portfolio` là **pipeline có cùng baseline dự phòng và controller cũ**, "
        "không phải solver nguyên bản được tune tối ưu riêng. Source solver được giữ nguyên hash trong plan.", "",
        "## Dữ liệu BTC — seed 42", "",
        "| Input | Baseline | +PackingSolver | +Sparrow | Portfolio |",
        "|---|---:|---:|---:|---:|"]
    real_cases = [c for c in plan["cases"] if c["kind"] == "real_development"]
    for case in real_cases:
        group = groups[(case["kind"], case["id"], 42)]
        lines.append("| "+case["id"]+" | "+" | ".join(str(group[m]["n"]) for m in METHODS)+" |")
    aggregate = []
    lines += ["", "| Phương án | Output được nhận | Tổng WA (mm²) | Dùng vải trung bình | Tổng thời gian (s) | Max thời gian (s) |",
              "|---|---:|---:|---:|---:|---:|"]
    for method in METHODS:
        rr = [r for r in rows if r["kind"] == "real_development" and r["seed"] == 42 and r["method"] == method]
        stats = {"method": method, "accepted": sum(r["accepted"] for r in rr), "sum_WA": sum(r["WA"] for r in rr),
            "mean_utilization": sum(r["utilization"] for r in rr)/len(rr), "sum_wall_seconds": sum(r["wall_seconds"] for r in rr),
            "max_wall_seconds": max(r["wall_seconds"] for r in rr)}
        aggregate.append(stats)
        lines.append(f"| {method} | {stats['accepted']}/{len(rr)} | {stats['sum_WA']:.3f} | {100*stats['mean_utilization']:.2f}% | {stats['sum_wall_seconds']:.2f} | {stats['max_wall_seconds']:.2f} |")
    def compare(a, b):
        if abs(a["sum_WA"]-b["sum_WA"]) < 0.01:
            return (a["sum_wall_seconds"] > b["sum_wall_seconds"])-(a["sum_wall_seconds"] < b["sum_wall_seconds"])
        return (a["sum_WA"] > b["sum_WA"])-(a["sum_WA"] < b["sum_WA"])
    ranked = sorted(aggregate, key=cmp_to_key(compare))
    # Values differ by complete kits; report the common competition tie tolerance explicitly.
    lines += ["", f"Trong sáu ca development ở seed 42, cấu hình đứng đầu theo WA và tiebreak thời gian là **{ranked[0]['method']}**. "
        "Nếu tổng WA chênh dưới 0,01 mm² thì so thời gian; không suy ra thứ hạng test ẩn hoặc ưu thế thống kê từ mẫu nhỏ.", "",
        "## Lặp seed 43 trên hai ca đã chọn trước", "",
        "| Input | Baseline 42→43 | +PackingSolver 42→43 | +Sparrow 42→43 | Portfolio 42→43 |",
        "|---|---:|---:|---:|---:|"]
    for case_id in ("set_000181", "set_000336"):
        a, b = groups[("real_development", case_id, 42)], groups[("real_development", case_id, 43)]
        lines.append("| "+case_id+" | "+" | ".join(f"{a[m]['n']}→{b[m]['n']}" for m in METHODS)+" |")
    lines += ["", "Seed được giữ cố định theo nhóm nhưng wall-time và multi-thread không bảo đảm bit-for-bit. "
        "Hai ca lặp chưa đủ để tính confidence interval đáng tin hoặc kết luận độ ổn định trên toàn bộ dataset.", "",
        "## Bốn ca có chứng minh tối ưu", "",
        "| Ca | n tối ưu | Baseline | +PackingSolver | +Sparrow | Portfolio |",
        "|---|---:|---:|---:|---:|---:|"]
    gaps = []
    for case in [c for c in plan["cases"] if c["kind"] == "analytic_optimum"]:
        g = groups[(case["kind"], case["id"], 42)]
        lines.append("| "+case["id"]+" | "+str(case["optimal_n"])+" | "+" | ".join(str(g[m]["n"]) for m in METHODS)+" |")
        for method in METHODS:
            if g[method]["n"] != case["optimal_n"]:
                gaps.append({"case": case["id"], "method": method, "found": g[method]["n"], "optimal": case["optimal_n"]})
    lines += ["", "Chứng minh ở CORPUS_REVIEW.md: cận diện tích + bố trí đạt cận cho ba ca; circle quá lớn không lọt tấm cho ca tối ưu 0. "
        "Ca toy dùng tấm nhỏ để kiểm thử, không phải phân bố test BTC.", ""]
    if gaps:
        lines.append("Có ca output hợp lệ nhưng **không đạt tối ưu đã biết**. Các ca exact-fit phơi bày guard bảo thủ của solver cũ "
            "(khe 1,05 mm, chiều cao W−0,02, biên/circle ngoại tiếp). Đây là vấn đề chất lượng solver, không hạ chuẩn checker để cho qua. "
            "Đã giữ nguyên tham số và mã solver trong phép so này; cần thí nghiệm cải tiến riêng.")
    failures = [r for r in rows if not r["accepted"]]
    lines += ["", "## Tính hợp lệ và lỗi chạy", "",
        f"- Output được nhận: **{sum(r['accepted'] for r in rows)}/{len(rows)}**.",
        f"- Output hình học/schema hợp lệ: **{sum(r['output_valid'] for r in rows)}/{len(rows)}** (tách khỏi trạng thái chạy).",
        f"- Lượt không được nhận do lỗi chạy/timeout/invalid: **{len(failures)}**.",
        "- Empty output đúng được tính valid nhưng vẫn n=0; chỉ tối ưu khi có chứng minh n tối ưu bằng 0.", "",
        "## Giới hạn và verdict", "",
        "Checker và pipeline benchmark hoạt động, có bộ đúng/sai và gate kiểm duyệt trước chạy. Có thể dùng lại để đánh giá các cải tiến kế tiếp. "
        "Chưa đối chiếu checker BTC, chưa benchmark đủ 1000 file, chưa đo peak RSS, chưa thử nhiều seed rộng và chưa có holdout độc lập. "
        "Sáu ca BTC đều đã quan sát trong vòng nghiên cứu trước. Không gọi bảng này là SOTA hay điểm chính thức.", "",
        "Không so trực tiếp thời gian/chất lượng với bảng cũ dùng toàn bộ CPU khác; chỉ so các cấu hình trong plan hiện tại.", "",
        "## File kết quả", "",
        "- artifacts/fair_40s_v2/plan.json: protocol và hash trước chạy.",
        "- results.json/results.csv: output score, thời gian và hash từng lượt.",
        "- Mỗi case/method_seed: output.json, judge.json, process.log và trace.",
        "- artifacts/corpus_audit.json, qa_gate.json, pytest.xml, coverage.json: bằng chứng checker.",
        "- artifacts/fair_40s/ABORTED.json: vòng đầu bị hủy, không dùng để xếp hạng."]
    (ROOT/"BENCHMARK_RESULTS.md").write_text("\n".join(lines)+"\n", encoding="utf8")
    summary = {"runs": len(rows), "accepted": sum(r["accepted"] for r in rows), "real_seed42_aggregate": aggregate,
               "known_optimum_gaps": gaps, "failed_runs": failures}
    (RUN/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
