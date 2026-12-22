"""Finalize all 125 saved runs. Does not invoke solvers or modify their source."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import statistics as st

ROOT=Path(__file__).resolve().parents[2]
STORE=ROOT.parents[1]/"PHASE0_25"/"phase0-full-v1"
OUT=ROOT/"results/phase0"
METHODS=["hybrid","continuous_tile","coarse_to_fine","columns","periodic"]
NAMES=dict(hybrid="V1",continuous_tile="Ô xoay liên tục",coarse_to_fine="Tách lớn–nhỏ",
           columns="Dải theo loại",periodic="Tuần hoàn")
GROUPS=["≤10","11–15","16–20","21–30","≥31"]
CHECKER="532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"

def save_csv(name,records):
    with (OUT/name).open("w",newline="",encoding="utf8") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator="\n")
        w.writeheader();w.writerows(records)

def main():
    plan=json.loads((STORE/"phase_plan.json").read_bytes())
    rows=[json.loads(l) for f in sorted(STORE.glob("p*/rows.jsonl"))
          for l in f.read_text().splitlines() if l.strip()]
    assert len(rows)==len({r["job"] for r in rows})==125
    assert {r["job"] for r in rows}==set(plan)
    for r in rows:
        p=plan[r["job"]]
        for k in ["case_id","method","seed","budget_s","sha256","group","concavity_stratum","weight"]:
            assert r[k]==p[k],(r["job"],k)
        assert r["checker_sha256"]==CHECKER
        assert r["budget_s"]==1800 and r["seed"]==42 and len(set(r["cpus_actual"]))==3
        assert r["valid"]==bool(r["verdict"]["valid"] and r["verdict"]["margin_ok"] and
                                not r["timeout"] and r["exit_code"]==0 and r["wall_s"]<=1800)
        assert r["n"]==(r["verdict"]["n"] if r["valid"] else 0)
    base={r["case_id"]:r for r in rows if r["method"]=="hybrid"}
    assert len(base)==25 and abs(sum(r["weight"] for r in base.values())-1)<1e-12
    old=[dict(case_id=r["case_id"],group=GROUPS[r["group"]],old_n=plan[r["job"]]["n"],
              new_n=r["n"],delta=r["n"]-plan[r["job"]]["n"],
              old_coverage_pct=100*r["utilization"]*plan[r["job"]]["n"]/r["n"],
              new_coverage_pct=100*r["utilization"])
         for r in rows if r["method"]=="hybrid"]
    save_csv("V1_300S_1800S.csv",old)
    paired=[];groups=[];detail={};summary={}
    for m in METHODS:
        a=[r for r in rows if r["method"]==m]
        summary[m]=dict(cases=25,valid=sum(r["valid"] for r in a),kits=sum(r["n"] for r in a),
             coverage_pct=100*st.mean(r["utilization"] for r in a),
             weighted_coverage_pct=100*sum(r["weight"]*r["utilization"] for r in a),
             delta_kits=sum(r["n"]-base[r["case_id"]]["n"] for r in a),
             wins=sum(r["n"]>base[r["case_id"]]["n"] for r in a),
             ties=sum(r["n"]==base[r["case_id"]]["n"] for r in a),
             losses=sum(r["n"]<base[r["case_id"]]["n"] for r in a),
             wall_mean=st.mean(r["wall_s"] for r in a),wall_max=max(r["wall_s"] for r in a))
        for field in ["group","concavity_stratum"]:
            for g in range(5):
                z=[r for r in a if r[field]==g]
                assert len(z)==5
                groups.append(dict(axis=field,group=g,method=m,cases=5,kits=sum(r["n"] for r in z),
                     delta_kits=sum(r["n"]-base[r["case_id"]]["n"] for r in z),
                     coverage_pct=100*st.mean(r["utilization"] for r in z),
                     delta_pp=100*st.mean(r["utilization"]-base[r["case_id"]]["utilization"] for r in z)))
        events=[]
        for r in a:
            b=base[r["case_id"]]
            f=STORE/r["job"]/"events.jsonl"
            ev=[json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []
            events.extend(ev)
            improvements=[e for e in ev if e["event"]=="incumbent" and e["stage"]!="shelf"]
            initial=max((e["n"] for e in ev if e["event"]=="incumbent" and e["stage"]=="shelf"),default=0)
            paired.append(dict(case_id=r["case_id"],group=GROUPS[r["group"]],
                concavity_stratum=r["concavity_stratum"],method=m,valid=r["valid"],
                v1=b["n"],candidate=r["n"],delta=r["n"]-b["n"],
                delta_pp=100*(r["utilization"]-b["utilization"]),
                initial_shelf=initial,last_gain_s=improvements[-1]["elapsed_s"] if improvements else 0,
                guest_blocks=sum(e["event"]=="blocked" for e in ev),wall_s=r["wall_s"]))
        d=dict(incumbents=dict(Counter(e["stage"] for e in events if e["event"]=="incumbent")),
               guest_blocks=sum(e["event"]=="blocked" for e in events))
        if m=="columns":
            z=[e for e in events if e["stage"]=="milp" and e["event"]=="finish"]
            d.update(milp_calls=len(z),milp_status=dict(Counter(e["status"] for e in z)),
                     milp_mean_s=st.mean(e["elapsed"] for e in z))
        if m=="periodic":
            z=[e for e in events if e["stage"]=="periodic"]
            d.update(periodic_calls=len(z),
                     finite_length=sum(e["detail"].get("finite_length") is not None for e in z),
                     native_errors=sum("error" in run for e in z for run in e["detail"].get("runs",[])),
                     evaluations=sum(run.get("evaluations",0) for e in z for run in e["detail"].get("runs",[])))
        detail[m]=d
    save_csv("PAIRS.csv",paired)
    save_csv("GROUPS.csv",groups)
    losses=sorted([r for r in paired if r["delta"]<0],key=lambda r:(r["method"],r["delta"]))
    save_csv("LOSSES.csv",losses)
    (OUT/"summary.json").write_bytes((json.dumps(summary,indent=2)+"\n").encode())
    (OUT/"DETAILS.json").write_bytes((json.dumps(detail,indent=2)+"\n").encode())
    (OUT/"rows.jsonl").write_bytes("".join(json.dumps(r)+"\n" for r in rows).encode())
    lines=["# Phase 0 — đủ 125 lượt trên 25 ca BTC", "",
           "## Kết quả và cách đọc", "",
           "Mỗi ca chạy năm phương án, 1.800 giây mỗi phương án, ba CPU, seed 42. Giữ checker và margin gốc.",
           "Mẫu lấy một ca trong mỗi ô của năm nhóm số bộ và năm phân vị độ lõm. Đủ 25 ID, không chọn lại theo kết quả.",
           "Các phương án chạy trên runner riêng. Đây là khảo sát chất lượng trên cùng ID, chưa phải so tốc độ cùng máy.",
           "Cột phủ trung bình cho mỗi ca trọng số bằng nhau. Cột có trọng số điều chỉnh theo tỷ lệ phân tầng trong BTC1000.",
           "", "| Phương án | Hợp lệ | Bộ | Δ V1 | Phủ TB | Phủ có trọng số | Thắng / hòa / thua |",
           "|---|---:|---:|---:|---:|---:|---|"]
    for m,v in summary.items():
        lines.append(f'| {NAMES[m]} | {v["valid"]}/25 | {v["kits"]} | {v["delta_kits"]:+d} | {v["coverage_pct"]:.4f}% | {v["weighted_coverage_pct"]:.4f}% | {v["wins"]}/{v["ties"]}/{v["losses"]} |')
    lines+=["",f'Đã đối chiếu metadata của 125 rows với plan. Thời gian lớn nhất {max(r["wall_s"] for r in rows):.3f} giây. '
            f'Cận dưới khe nhỏ nhất {min(r["verdict"]["minimum_gap_lower_bound_mm"] for r in rows):.6f} mm.',
            "",f'Trên đúng 25 ID này, V1 ở lượt 300 giây cũ có {sum(r["old_n"] for r in old)} bộ. '
            f'Lượt 1.800 giây có {sum(r["new_n"] for r in old)}, chênh {sum(r["delta"] for r in old):+d}. '
            f'Thắng/hòa/thua theo số bộ là {sum(r["delta"]>0 for r in old)}/'
            f'{sum(r["delta"]==0 for r in old)}/{sum(r["delta"]<0 for r in old)}. '
            f'Phủ TB của cùng mẫu từ {st.mean(r["old_coverage_pct"] for r in old):.4f}% '
            f'lên {st.mean(r["new_coverage_pct"] for r in old):.4f}%. '
            'Đây là đối chiếu lịch sử trên máy khác. Không dùng độ phủ toàn BTC1000 ở 300 giây làm '
            'đối chứng trực tiếp cho mẫu 25 ca. [Chi tiết](V1_300S_1800S.csv).',
            "", "## Chênh số bộ theo nhóm", "",
            "| Nhóm số bộ của mẫu gốc | Ca | V1 | Ô liên tục | Tách lớn–nhỏ | Dải theo loại | Tuần hoàn |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for g in range(5):
        z=[next(r for r in groups if r["axis"]=="group" and r["group"]==g and r["method"]==m) for m in METHODS]
        lines.append("| "+GROUPS[g]+" | 5 | "+str(z[0]["kits"])+" | "+" | ".join(f'{r["delta_kits"]:+d}' for r in z[1:])+" |")
    lines+=["", "Bốn cột cuối là chênh so với V1 trên cùng năm ca. [Bảng cả độ phủ từng nhóm](GROUPS.csv).",
            "", "## Kiểm tra theo độ lõm", "",
            "Năm mức lõm được chia riêng bên trong mỗi nhóm số bộ, từ thấp tới cao. Mỗi mức gộp năm ca.",
            "", "| Mức lõm tương đối | V1 | Ô liên tục | Tách lớn–nhỏ | Dải theo loại | Tuần hoàn |",
            "|---|---:|---:|---:|---:|---:|"]
    for g in range(5):
        z=[next(r for r in groups if r["axis"]=="concavity_stratum" and r["group"]==g and r["method"]==m) for m in METHODS]
        lines.append("| "+str(g+1)+" | "+str(z[0]["kits"])+" | "+" | ".join(f'{r["delta_kits"]:+d}' for r in z[1:])+" |")
    lines+=["", "## Đọc log các ca giảm", "",
            "**Ô liên tục.** So với V1, bản thử thay cả tập góc và số CPU dành cho nhánh ô. "
            "Trên bốn ca đã giảm ở 24 ca đầu, nhánh ô rời rạc của chính V1 cũng đều đạt số bộ cao hơn. "
            "Vì thế thiếu nhánh 2A không giải thích hết chênh lệch. Muốn kiểm tác dụng góc, giữ cùng một ô rồi "
            "so nén rời rạc và liên tục trong phần thời gian còn lại. Chưa có bằng chứng chỉ mở xoay tự do sẽ tăng điểm.",
            "", "**Tách lớn–nhỏ.** Lịch hiện tại bắt đầu từ xếp hàng, tăng từng bộ và dựng lại khung trong tối đa 90 giây mỗi lần. "
            "set_000352 đi từ 7 lên 23 qua 16 lần tăng, lần cuối ở giây 1.726, vẫn dưới V1 38 bộ. "
            "set_000632 từ 9 lên 27, dưới V1 37, lần cuối ở giây 1.776. Cả hai không báo chèn mảnh nhỏ bị chặn. "
            "Đây là hạn chế rõ của lịch em triển khai. Cần dùng dải sẵn có hoặc thu hẹp khoảng mục tiêu để tránh phí "
            "ngân sách vào các mức thấp. Điều này chưa chứng minh bố cục ở 38 bộ có thể tạo được.",
            "",f'Trên cả mẫu, có {detail["coarse_to_fine"]["guest_blocks"]} lần không chèn đủ mảnh nhỏ. '
            "Lỗi lịch và khó khăn lấp hốc cùng tồn tại. Một số lần cuối dừng do sát deadline. "
            "Không gán mọi ca giảm cho một nguyên nhân.",
            "", "**Dải theo loại.** Bản thử chỉ sinh dải đơn loại rồi ghép nối tiếp. "
            f'Có {detail["columns"]["milp_calls"]} lần chọn cột, thời gian MILP trung bình '
            f'{detail["columns"]["milp_mean_s"]:.4f} giây. '
            "Ở set_000632, MILP cuối trả lời giải cho 23 bộ nhưng nghiệm cuối vẫn chỉ có 22. "
            "Log chưa ghi giá trị mục tiêu và lý do loại sau mỗi lần giải, nên chưa phân biệt được lần ấy "
            "bị loại do chiều dài, kiểm tra hình học hay sát hạn. "
            "Kho dải và cách ghép đang bị giới hạn, trong khi chi phí MILP rất nhỏ. "
            "Muốn thử tiếp cần dải hỗn hợp và tính đường nối thật. Không lặp lại nguyên cách dựng đơn loại.",
            "", "**Tuần hoàn.** "
            f'Có {detail["periodic"]["periodic_calls"]} lần gọi, {detail["periodic"]["evaluations"]:,} lượt đánh giá native, '
            f'{detail["periodic"]["finite_length"]} lần có chiều dài hữu hạn và {detail["periodic"]["native_errors"]} lỗi native được ghi. '
            f'Số lần trực tiếp tăng nghiệm qua stage periodic là {detail["periodic"]["incumbents"].get("periodic",0)}. '
            "Một kết quả rút ngắn chu kỳ có thể mất lợi ích khi trải đủ số mảnh và tính hai đầu tấm. "
            "Cần kiểm từ cùng trạng thái và đúng số bộ V1+1 trước khi đầu tư thêm thời gian tối ưu chu kỳ.",
            "", "### Những ca mất nhiều bộ nhất ở từng phương án", "",
            "| Phương án | Ca | Nhóm | V1 → bản thử | Δ phủ, điểm % |",
            "|---|---|---|---:|---:|"]
    for m in METHODS[1:]:
        for r in sorted([r for r in losses if r["method"]==m],key=lambda r:r["delta"])[:5]:
            lines.append(f'| {NAMES[m]} | {r["case_id"]} | {r["group"]} | {r["v1"]} → {r["candidate"]} | {r["delta_pp"]:+.3f} |')
    lines+=["", "[Danh sách toàn bộ ca giảm](LOSSES.csv) · [Mọi cặp](PAIRS.csv) · [Thống kê log](DETAILS.json).",
            "", "## Chốt hướng sửa tiếp", "",
            "1. **Giữ V1 làm mốc.** Chọn ô liên tục làm hướng gần nhất để sửa tiếp về chất lượng, bằng phép thử hai pha "
            "rời rạc rồi liên tục trên cùng ô. Giữ riêng ảnh hưởng của số CPU và thời gian.",
            "2. **Sửa lịch tìm mục tiêu của tách lớn–nhỏ trước khi đánh giá lại ý tưởng.** "
            "Đây là sửa thiết kế thí nghiệm có bằng chứng rõ nhất từ các ca vẫn tăng bộ sát hạn. "
            "Nếu cần nghiệm V1 làm điểm đầu, phải chạy và tính thời gian tạo nghiệm ấy trong cùng ngân sách.",
            "3. **Tạm dừng tăng quy mô dải đơn loại và tuần hoàn hiện tại.** Chỉ thử lại khi có thay đổi rõ về kho mẫu "
            "hoặc khi chứng minh được chiều dài hữu hạn đủ bộ tốt hơn từ cùng đầu vào.",
            "", "Các bản khảo sát này chưa triển khai đủ toàn bộ đề xuất trong E2E_GAP_ANALYSIS. "
            "Dải theo loại chưa có pricing theo biến đối ngẫu, tách lớn–nhỏ chưa có nén sau khi chèn, "
            "tuần hoàn chưa có đối xứng p2. Kết quả dùng để chọn bước sửa cụ thể, không bác bỏ toàn bộ các họ phương pháp.",
            "Một seed trên 25 ca đã được phân tích không chứng minh trần tối ưu hoặc điểm BTC1000. "
            "Không ghép best-of giữa các lượt thành một kết quả solver mới.",
            "", "## Tái lập phần phân tích", "",
            "Chỉ đọc artifact đã lưu. Đối chiếu đủ 125 job duy nhất, input SHA, seed, budget, CPU, checker, trạng thái, "
            "số bộ được chấm và tổng trọng số 1. Không chạy lại solver hay sửa mặc định.",
            "[Cấu hình](../../experiments/phase0/README.md) · [Kế hoạch](../../experiments/phase0/plan.json) · "
            "[Mã tính](../../experiments/phase0/final_audit.py) · [Rows](rows.jsonl) · [Tổng hợp JSON](summary.json)."]
    (OUT/"REPORT.md").write_bytes(("\n".join(lines)+"\n").encode())
    audit=dict(rows=125,cases=25,valid=sum(r["valid"] for r in rows),checker_sha256=CHECKER,
               plan_sha256=hashlib.sha256((STORE/"phase_plan.json").read_bytes()).hexdigest(),
               rows_sha256=hashlib.sha256((OUT/"rows.jsonl").read_bytes()).hexdigest())
    (OUT/"VERIFICATION.json").write_bytes((json.dumps(audit,indent=2)+"\n").encode())
    print(json.dumps(summary))

if __name__=="__main__":
    main()
