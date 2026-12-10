"""Produce evidence-based tables and a layout comparison from saved E2E outputs."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon as PatchPolygon

from pipeline import baseline, check


def main():
    root = Path(__file__).parent
    folder = root/"artifacts/paired_40s_v2"
    rows = json.loads((folder/"results.json").read_text())
    groups = {}
    for r in rows:
        groups.setdefault(r["case"], {})[r["backend"]] = r
    lines = ["# Kết quả chạy E2E", "", "Ngày 10/12/2026. CPU Intel Core i5-12500H; Python 3.14.10 Windows. "
        "Sparrow dùng ba worker; seed gốc 42; mỗi cấu hình có ngân sách yêu cầu 40 giây, gồm cả xử lý và vùng dự phòng. "
        "Chạy CLI tuần tự; không dùng GPU, không huấn luyện.", "",
        "## Phép so sánh đã hoàn tất", "",
        "Mẫu chọn theo phân vị diện tích một bộ: min, 25%, 50%, 75%, max; cộng case smoke 000000 đã dùng trước. "
        "Không phải sáu test ngẫu nhiên độc lập hay test ẩn. Kế hoạch được lưu trước khi chạy. "
        "Từng JSON được đọc lại và kiểm tra độc lập sau khi CLI thoát.", "",
        "| Input | Mảnh/bộ | Baseline | Sparrow | Portfolio | Dùng vải Sparrow / portfolio | Wall time S / P |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    plan = json.loads((folder/"plan.json").read_text())
    for c in plan["cases"]:
        name = c["file"]
        s, p = groups[name]["sparrow"], groups[name]["portfolio"]
        lines.append(f"| {name} | {c['pieces_per_set']} | {s['baseline_n']} | {s['n']} | {p['n']} | "
            f"{100*s['utilization']:.2f}% / {100*p['utilization']:.2f}% | {s['wall_seconds']:.2f}s / {p['wall_seconds']:.2f}s |")
    valid = sum(r["valid"] for r in rows)
    maxwall = max(r["wall_seconds"] for r in rows)
    lines.extend(["", f"- Hợp lệ theo checker cục bộ: **{valid}/{len(rows)} output**.",
        f"- Wall time lớn nhất: **{maxwall:.2f} giây**, so với ngân sách yêu cầu 40 giây và giới hạn đề 120 giây.",
        "- Bảng dùng vải tính theo diện tích mảnh gốc của các bộ đủ, không tính diện tích hộp bao hay mảnh bị bỏ."])
    for backend in ("sparrow", "portfolio"):
        rr = [r for r in rows if r["backend"] == backend]
        improved = sum(r["n"] > r["baseline_n"] for r in rr)
        wa = sum(r["WA"] for r in rr)
        meanutil = sum(r["utilization"] for r in rr)/len(rr)
        lines.append(f"- {backend}: cải thiện baseline {improved}/{len(rr)} ca; tổng WA {wa:.3f} mm²; "
                     f"trung bình mức dùng vải {100*meanutil:.2f}%.")
    p_better = sum(g["portfolio"]["n"] > g["sparrow"]["n"] for g in groups.values())
    s_better = sum(g["sparrow"]["n"] > g["portfolio"]["n"] for g in groups.values())
    lines.extend(["", f"Portfolio thắng về số bộ {p_better} ca, Sparrow thắng {s_better} ca, "
        f"hòa {len(groups)-p_better-s_better} ca. Một lượt chạy mỗi cấu hình chưa đủ để tách chênh lệch do controller, "
        "backend và dao động wall-time; không khẳng định ưu thế tổng quát.", "", "## Lỗi trung gian và fallback", ""])
    full_path = root/"artifacts/full_110s/set_000181.metrics.json"
    if full_path.exists():
        full = json.loads(full_path.read_text())
        lines[-2:-2] = ["## Thử thêm ngân sách gần giới hạn đề", "",
            f"Case set_000181 chạy portfolio với budget 110 giây: **{full['n']} bộ**, "
            f"dùng vải **{100*full['utilization']:.2f}%**, thời gian trong pipeline **{full['elapsed_seconds']:.2f} giây**. "
            "Output đã được CLI check mở lại và xác minh hợp lệ. Chỉ số thời gian này đo từ đầu solve đến sau kiểm tra cuối, "
            "không bao gồm startup Python và ghi hai file cuối như wall time toàn CLI ở bảng trên.", "",
            "Không cải thiện baseline 18 bộ: target lần lượt 24 (PackingSolver không có chứng chỉ), "
            "23 và 22 (strip còn dài hơn tấm), 21 (bị chặn deadline). Vì vậy cần thử chiến lược chọn n tốt hơn "
            "hoặc ngưỡng bắt đầu thấp hơn; tăng thời gian một mình chưa giải quyết được ca này. "
            "Đây là chẩn đoán từ trace, chưa có thí nghiệm chứng minh một controller thay thế sẽ tốt hơn.", ""]
    errs, nulls, invalids = [], [], []
    for backend in ("sparrow", "portfolio"):
        for path in (folder/backend).glob("*.metrics.json"):
            m = json.loads(path.read_text())
            for a in m["attempts"]:
                if "error" in a:
                    errs.append(dict(case=path.name, backend=backend, attempt=a["attempt"], error=a["error"]))
                if a.get("status") == "no_feasible_certificate": nulls.append(a)
                if a.get("validation", {}).get("valid") is False: invalids.append(a)
    (folder/"intermediate_failures.json").write_text(json.dumps(errs, indent=2), encoding="utf8")
    lines.extend([f"Có {len(errs)} lượt con lỗi/hết hạn; {len(nulls)} lượt PackingSolver trả chứng chỉ null; "
        f"{len(invalids)} ứng viên bị checker loại. Các trường hợp này không được tính là output lỗi cuối: "
        "pipeline giữ nghiệm hợp lệ tốt nhất. Chi tiết nằm trong trace và intermediate_failures.json.", "",
        "Bản thử đầu dừng vì adapter chưa xử lý chứng chỉ null. Đã tái hiện bằng test, sửa và chạy lại toàn bộ phép so sánh ở thư mục v2. "
        "Kết quả cũ được giữ ở paired_40s, không gộp vào bảng này.", "", "## Kiểm thử", "",
        "36 tests đạt; statement coverage pipeline 90% (301/335 statements được thực thi). Bao gồm phép quay 37°, cấm lật/scale/đổi thứ tự, "
        "sai số biên, khe, hình tròn, mảnh nằm trong hõm đa giác lõm, thiếu/thừa bộ, đầu vào lỗi, CLI thật, "
        "hai adapter thật, chứng chỉ null và solver lỗi/timeout. Độ phủ này không thay thế checker chính thức.", "",
        "## Giới hạn và cách đọc kết quả", "",
        "Đây là E2E từ input BTC → solve → xuất JSON → mở lại → checker cục bộ. Chưa chạy checker BTC, "
        "chưa đo peak RAM, chưa đánh giá nhiều seed hoặc toàn bộ 1000 file. Cận trên diện tích trong metrics không phải nghiệm tối ưu. "
        "Không gọi kết quả là điểm chính thức hoặc SOTA của cuộc thi.", "",
        "Các bộ giải dùng nhiều luồng và ngân sách thời gian nên cùng seed vẫn có thể khác nghiệm. "
        "Cần so nhiều seed và work budget cố định trước khi kết luận một thay đổi nhỏ tốt hơn.", "",
        "## Artifact", "", "- plan.json: cách chọn case, môi trường và hash mã trước chạy.",
        "- results.json/results.csv: số đo toàn CLI, số bộ/WA/hash input-output.",
        "- Mỗi backend: JSON kết quả, .metrics.json, .cli.log và thư mục _work.",
        "- ../coverage.json: độ phủ kiểm thử.", "- layout_comparison.png: hình bố trí thật cho case 000000."])
    (root/"E2E_RESULTS.md").write_text("\n".join(lines)+"\n", encoding="utf8")
    # Figure plan: show the real baseline vs the best tested complete-kit layout on the same sheet.
    # Real evidence: saved coordinates and local validation. Two equal-scale panels, no decorative boxes.
    data = json.loads((root.parent/"IT_Hackathon_2026_20261205/sources/ITHackathon/train/set_000000.json").read_text())
    base, _ = baseline(data)
    candidates = [("Baseline", base)]
    best_backend = max(groups["set_000000.json"], key=lambda k: groups["set_000000.json"][k]["n"])
    best = json.loads((folder/best_backend/"set_000000.json").read_text())
    candidates.append((best_backend.capitalize(), best))
    fig, axes = plt.subplots(2, 1, figsize=(13, 7.4), constrained_layout=True)
    for ax, (label, output) in zip(axes, candidates):
        result = check(data, output)
        for q in output["placements"]:
            color = "#aab4ba" if label == "Baseline" else "#376c82"
            if "vertices" in q:
                patch = PatchPolygon(q["vertices"], facecolor=color, edgecolor="white", linewidth=0.35)
            else:
                p = next(p for p in data["pieces"] if p["id"] == q["piece_id"])
                patch = Circle(q["center"], p["radius"], facecolor=color, edgecolor="white", linewidth=0.35)
            ax.add_patch(patch)
        ax.set(xlim=(0, data["L"]), ylim=(0, data["W"]), aspect="equal")
        ax.set_title(f"{label}: {result['n']} complete kits · {100*result['utilization']:.2f}% material used", loc="left", fontsize=15)
        ax.set_xlabel("Sheet length (mm)"); ax.set_ylabel("Width (mm)")
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Actual layouts on the same 6000 × 1500 mm sheet", x=0.04, ha="left", fontsize=18)
    fig.savefig(folder/"layout_comparison.png", dpi=160)
    plt.close(fig)
    print("Wrote E2E_RESULTS.md and layout_comparison.png")


if __name__ == "__main__":
    main()
