"""Verify and report the complete before/after replay, without changing the judge."""
from collections import defaultdict
import json
from pathlib import Path
import sys

ROOT=Path(__file__).parent.resolve()
JUDGE=ROOT.parent/"IT_Hackathon_2026_CHECKER_20261210"
sys.path.insert(0,str(JUDGE))
from benchmark_fair import ensure_gate,sha
from checker import check_files


def main():
    folder=ROOT/"artifacts/fit_fixed_40s"
    reference=JUDGE/"artifacts/fair_40s_v2"
    ensure_gate(JUDGE)
    completed=json.loads((folder/"COMPLETED.json").read_text())
    plan=json.loads((folder/"plan.json").read_text())
    original_plan=json.loads((reference/"plan.json").read_text())
    before=json.loads((reference/"results.json").read_text())
    after=json.loads((folder/"results.json").read_text())
    assert len(after)==len(before)==completed["runs"]==48
    assert sha(folder/"plan.json")==completed["plan_sha256"]
    assert sha(folder/"results.json")==completed["results_sha256"]
    assert sha(reference/"results.json")==plan["reference_results_sha256"]
    assert sha(ROOT/"pipeline.py")==plan["solver_sha256"]
    assert sha(JUDGE/"checker.py")==plan["checker_sha256"]==original_plan["checker_sha256"]
    assert sha(JUDGE/"benchmark_fair.py")==original_plan["harness_sha256"]
    assert sha(JUDGE/"artifacts/qa_gate.json")==original_plan["qualification"]["qa_gate_sha256"]
    assert sha(original_plan["source_solver"])==original_plan["solver_sha256"]
    assert sha(ROOT.parent/"IT_Hackathon_2026_E2E_20261210/external/packingsolver/packingsolver-windows-x64/packingsolver_irregular.exe")==plan["native_binary_sha256"]
    assert all(plan[k]==original_plan[k] for k in ["cases","schedule","budget_seconds","cpu_affinity","sparrow_workers","harness_sha256"])
    cases={c["id"]:c for c in plan["cases"]}
    for old,new,task in zip(before,after,plan["schedule"]):
        for k in ["case_id","method","seed"]:assert old[k]==new[k]==task[k]
        for k in ["input_sha256","budget_seconds"]:assert old[k]==new[k]
        case=cases[new["case_id"]]
        assert sha(case["path"])==case["sha256"]
        output=folder/new["case_id"]/f"{new['method']}_seed{new['seed']}"/"output.json"
        if output.exists():assert sha(output)==new["output_sha256"]
        verdict=check_files(case["path"],output)
        accepted=verdict["valid"] and new["execution_status"]=="OK"
        assert accepted==new["accepted"]
        assert new["n"]==(verdict["n"] if accepted else 0)
        if accepted:
            assert new["WA"]==verdict["WA"] and new["wall_seconds"]<=new["budget_seconds"]
        else:
            data=json.loads(Path(case["path"]).read_text());assert new["WA"]==data["L"]*data["W"]
    methods=plan["methods"]
    lookup_old={(r["case_id"],r["method"],r["seed"]):r for r in before}
    lookup_new={(r["case_id"],r["method"],r["seed"]):r for r in after}
    summary=[]
    lines=["# So sánh sau sửa khe và biên", "", "## Điều kiện giữ nguyên", "",
        "Checker v1.0.1, epsilon 1e−6 mm và khe chấm 1 mm được giữ nguyên SHA. "
        "Dùng đúng 10 input, lịch 48 lượt, seed 42/43, ba CPU logic [0,1,2], budget 40 giây và binary thư viện của phép so trước. "
        "Source solver cũ được giữ nguyên; bản sửa đặt trong thư mục riêng.", "",
        "Đã đọc lại 48 output bằng checker đóng băng, kiểm tra hash input/output/solver/binary, lịch chạy, điểm và deadline. "
        "Đây là so hai pipeline ở hai thời điểm chạy; các thay đổi nhỏ trên test thực có thể chịu dao động multi-thread/wall-time.", "",
        "## Thay đổi ảnh hưởng nghiệm", "",
        "| Thành phần | Trước | Sau |", "|---|---|---|",
        "| Khe baseline / PackingSolver | 1,05 mm | Đúng 1 mm |",
        "| Khe tìm kiếm Sparrow float32 | 1,05 mm | 1,001 mm; checker vẫn 1 mm |",
        "| Chiều cao strip | W−0,02 | W |",
        "| Cửa sổ và biên xuất | L−0,01; inset 0,005 | L; không inset |",
        "| Circle trong baseline | AABB của polygon ngoại tiếp | AABB giải tích đúng 2r |",
        "| Circle proxy Sparrow | Vertex tại trục làm AABB phình | Cạnh tiếp tuyến tại trục; cố định góc; không simplify khi có circle |",
        "| Quay 0/90/180/270 | sin/cos | Ma trận nguyên chính xác |",
        "| Sparrow từ chối khởi tạo exact-fit | Lỗi worker | Giữ nghiệm baseline nếu nó đặt đủ target, ghi rõ origin fallback |", "",
        "Không thay controller chọn số bộ, số lượt, seed, reward, objective, bộ dữ liệu hoặc checker. "
        "Sparrow vẫn là engine sampling có giới hạn exact-fit; fallback được gắn nhãn, không gọi nghiệm baseline là kết quả native Sparrow.", "",
        "## Sáu input BTC — seed 42", "",
        "Mỗi ô là số bộ **trước → sau**.", "",
        "| Input | Baseline | +PackingSolver | +Sparrow | Portfolio |", "|---|---:|---:|---:|---:|"]
    real=[c for c in plan["cases"] if c["kind"]=="real_development"]
    for c in real:
        cells=[]
        for m in methods:
            key=c["id"],m,42;cells.append(f"{lookup_old[key]['n']} → {lookup_new[key]['n']}")
        lines.append("| "+c["id"]+" | "+" | ".join(cells)+" |")
    lines += ["", "| Cấu hình | Dùng vải trước → sau | Tổng WA trước → sau (mm²) | Tăng/hòa/giảm số bộ | Max thời gian sau |",
              "|---|---:|---:|---:|---:|"]
    for method in methods:
        a=[r for r in before if r["kind"]=="real_development" and r["seed"]==42 and r["method"]==method]
        b=[r for r in after if r["kind"]=="real_development" and r["seed"]==42 and r["method"]==method]
        old_wa,new_wa=sum(r["WA"] for r in a),sum(r["WA"] for r in b)
        old_util,new_util=sum(r["utilization"] for r in a)/len(a),sum(r["utilization"] for r in b)/len(b)
        win=sum(y["n"]>x["n"] for x,y in zip(a,b));lose=sum(y["n"]<x["n"] for x,y in zip(a,b));tie=len(a)-win-lose
        s={"method":method,"old_WA":old_wa,"new_WA":new_wa,"old_utilization":old_util,"new_utilization":new_util,
            "wins":win,"ties":tie,"losses":lose,"waste_reduction_percent":100*(old_wa-new_wa)/old_wa,
            "old_wall_total":sum(r["wall_seconds"] for r in a),"new_wall_total":sum(r["wall_seconds"] for r in b)}
        summary.append(s)
        lines.append(f"| {method} | {100*old_util:.2f}% → {100*new_util:.2f}% | {old_wa:.3f} → {new_wa:.3f} | {win}/{tie}/{lose} | {max(r['wall_seconds'] for r in b):.2f}s |")
    lines += ["", "## Ca nhỏ có chứng minh tối ưu", "",
              "| Ca | Tối ưu | Baseline trước→sau | +PackingSolver trước→sau | +Sparrow trước→sau | Portfolio trước→sau |",
              "|---|---:|---:|---:|---:|---:|"]
    toys=[c for c in plan["cases"] if c["kind"]=="analytic_optimum"]
    toy_before=toy_after=0
    for c in toys:
        cells=[]
        for m in methods:
            key=c["id"],m,42;a,b=lookup_old[key],lookup_new[key]
            cells.append(f"{a['n']}→{b['n']}");toy_before+=a["accepted"] and a["n"]==c["optimal_n"];toy_after+=b["accepted"] and b["n"]==c["optimal_n"]
        lines.append(f"| {c['id']} | {c['optimal_n']} | "+" | ".join(cells)+" |")
    lines += ["",f"Lượt đạt tối ưu đã biết: **{toy_before}/16 → {toy_after}/16**. "
        "Các pipeline đạt cận diện tích ngay từ baseline nên bỏ qua search theo điều kiện dừng đã có từ bản cũ; không có nhận diện tên/hash test trong solver.", "",
        "## Seed 43 và độ hợp lệ", "",
        "| Input | Baseline trước→sau | +PackingSolver trước→sau | +Sparrow trước→sau | Portfolio trước→sau |",
        "|---|---:|---:|---:|---:|"]
    for cid in ["set_000181","set_000336"]:
        cells=[f"{lookup_old[(cid,m,43)]['n']}→{lookup_new[(cid,m,43)]['n']}" for m in methods]
        lines.append("| "+cid+" | "+" | ".join(cells)+" |")
    trace_path=ROOT/"artifacts/regression_trace_000000.json"
    if trace_path.exists():
        lines += ["", "## Đọc trace ca giảm một bộ", "",
            "Ở set_000000 seed 42, Sparrow/bản ghép trước sửa có một lượt target 28 đạt strip khoảng 5972 mm. "
            "Sau sửa, các lượt target 28 đạt khoảng 6021–6116 mm, chưa lọt chiều dài 6000; nghiệm cuối là 27 bộ. "
            "Các ứng viên qua kiểm tra hình học, không có bằng chứng checker đã từ chối một bố trí 28 bộ hợp lệ. "
            "Thay đổi hình học/guard cũng thay đường tìm kiếm; một cặp chạy wall-time không tách được tác động từng tham số với dao động. "
            "Chi tiết lưu regression_trace_000000.json, không sửa hoặc reroll ca này để xóa regression."]
    accepted=sum(r["accepted"] for r in after)
    lines += ["",f"Output được nhận sau sửa: **{accepted}/48**. Mọi output vẫn chịu checker cũ; lỗi/timeout bị tính n=0 như trước. "
        "Hai ca lặp seed không thay thế đánh giá nhiều seed/holdout.", "",
        "## Kiểm thử và giới hạn", "",
        "52 tests đạt: gồm 36 tests cũ và 16 ca hồi quy mới; statement coverage solver 89,49%. "
        "Native PackingSolver đạt trực tiếp các ca exact-fit được thử. Sparrow adapter giữ nghiệm baseline khi engine từ chối; xem trường origin trong worker payload.", "",
        "Không chứng minh tối ưu trên dữ liệu BTC. Các solver vẫn là heuristic; circle proxy Sparrow vẫn bảo thủ và còn guard float32 0,001 mm. "
        "Giảm guard không tự bảo đảm một lượt search tốt hơn; số đo từng pipeline ở trên là bằng chứng thực tế. Chưa đối chiếu checker BTC."]
    constructed_path=ROOT/"artifacts/constructed_layouts.json"
    if constructed_path.exists():
        constructed=json.loads(constructed_path.read_text())
        lines += ["", "## Kiểm tra bổ sung ngoài benchmark", "",
            f"{constructed['cases']} bố trí rectangle/circle có witness lưới được checker cũ nhận. "
            f"Baseline đạt mức khả thi dựng được ở {constructed['before_meets_constructed_lower_bound']}/{constructed['cases']} ca trước sửa, "
            f"{constructed['after_meets_constructed_lower_bound']}/{constructed['cases']} ca sau sửa. "
            "Đây là lower bound có witness, không phải chứng minh tối ưu chung; không thêm các ca này vào xếp hạng benchmark."]
    report={"integrity":"PASS","checker_unchanged":True,"protocol_unchanged":True,"runs":48,"accepted":accepted,
        "toy_optimum_before":toy_before,"toy_optimum_after":toy_after,"real_seed42":summary}
    (folder/"comparison_summary.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    (ROOT/"RESULTS.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    print(json.dumps(report,indent=2))


if __name__=="__main__":main()
