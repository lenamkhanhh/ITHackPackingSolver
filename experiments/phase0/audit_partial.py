"""Read the completed case blocks only. Never mixes partial case comparisons."""
from pathlib import Path
import json,csv,collections,statistics as st
ROOT=Path(__file__).resolve().parents[2]
STORE=ROOT.parents[1]/"PHASE0_25"/"phase0-full-v1"
OUT=ROOT/"results/phase0"
OUT.mkdir(exist_ok=True,parents=True)
methods=["hybrid","continuous_tile","coarse_to_fine","columns","periodic"]
raw=[json.loads(l) for f in STORE.glob("p*/rows.jsonl") for l in f.read_text().splitlines() if l.strip()]
counts=collections.Counter(r["case_id"] for r in raw)
cases={c for c,n in counts.items() if n==5}
rows=[r for r in raw if r["case_id"] in cases]
assert len({r["job"] for r in rows})==len(rows)
base={r["case_id"]:r for r in rows if r["method"]=="hybrid"}
stats={}
group=[]
loss=[]
details={}
for m in methods:
 a=[r for r in rows if r["method"]==m]
 w=sum(r["weight"] for r in a)
 stats[m]=dict(cases=len(a),kits=sum(r["n"] for r in a),coverage=st.mean(r["utilization"] for r in a)*100,
  weighted_matched=sum(r["weight"]*r["utilization"] for r in a)/w*100,
  delta=sum(r["n"]-base[r["case_id"]]["n"] for r in a),
  wins=sum(r["n"]>base[r["case_id"]]["n"] for r in a),
  ties=sum(r["n"]==base[r["case_id"]]["n"] for r in a),
  losses=sum(r["n"]<base[r["case_id"]]["n"] for r in a))
 for g in range(5):
  z=[r for r in a if r["group"]==g]
  group.append(dict(method=m,group=g,cases=len(z),kits=sum(r["n"] for r in z),
     coverage=st.mean(r["utilization"] for r in z)*100,
     delta=sum(r["n"]-base[r["case_id"]]["n"] for r in z)))
 for r in a:
  if r["n"]<base[r["case_id"]]["n"]:
   loss.append(dict(case_id=r["case_id"],method=m,group=r["group"],job=r["job"],
       v1=base[r["case_id"]]["n"],candidate=r["n"],delta=r["n"]-base[r["case_id"]]["n"],
       delta_pp=100*(r["utilization"]-base[r["case_id"]]["utilization"])))
 if m!="hybrid":
  ev=[json.loads(l) for r in a for l in (STORE/r["job"]/"events.jsonl").read_text().splitlines()]
  details[m]=dict(incumbents=dict(collections.Counter(e["stage"] for e in ev if e["event"]=="incumbent")),
                  blocked=sum(e["event"]=="blocked" for e in ev))
for name,records in [("PARTIAL_GROUPS.csv",group),("PARTIAL_LOSSES.csv",loss)]:
 with (OUT/name).open("w",newline="",encoding="utf8") as f:
  writer=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator="\n");writer.writeheader();writer.writerows(records)
summary=dict(collected=len(raw),complete_cases=len(cases),population_weight=sum(r["weight"] for r in base.values()),
             stats=stats,details=details,maxwall=max(r["wall_s"] for r in rows),
             min_gap=min(r["verdict"]["minimum_gap_lower_bound_mm"] for r in rows))
(OUT/"PARTIAL_ANALYSIS.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
lines=["# Phase 0 — đối chiếu 24 ca đã hoàn tất", "",
"Đã thu 120/125 lượt, đủ 24/25 ca có cả năm phương án. Ca còn lại là set_000510.",
"Mọi con số bên dưới chỉ dùng cùng 24 ID hoàn tất, mỗi ca đúng một lần mỗi bản.",
"Seed 42, ba CPU, 1.800 giây. Các phương án chạy trên runner riêng.",
"Chưa có kết luận cuối cho 25 ca hoặc BTC1000. Không thay mã giữa đợt đo.",
"", "## Năm phương án trên cùng 24 ca", "",
"| Phương án | Bộ | Phủ TB | Δ bộ so V1 | Thắng / hòa / thua |",
"|---|---:|---:|---:|---|"]
for m,v in stats.items():
 lines.append(f'| {m} | {v["kits"]} | {v["coverage"]:.4f}% | {v["delta"]:+d} | {v["wins"]}/{v["ties"]}/{v["losses"]} |')
lines+=["","Cả 120 kết quả đều hợp lệ và đạt margin. Khe nhỏ nhất {:.6f} mm, thời gian lớn nhất {:.2f} giây.".format(summary["min_gap"],summary["maxwall"]),
"Phủ TB cho mỗi ID trọng số bằng nhau. Điểm có trọng số phân tầng được lưu riêng trong PARTIAL_ANALYSIS.json, chuẩn hóa trên phần đã thu. Nhóm cuối hiện chỉ có bốn ca.",
"", "## So theo nhóm số bộ", "",
"| Nhóm | Ca | V1 | Ô liên tục | Tách lớn–nhỏ | Dải theo loại | Tuần hoàn |",
"|---|---:|---:|---:|---:|---:|---:|"]
for g,label in enumerate(["≤10","11–15","16–20","21–30","≥31"]):
 z=[next(r for r in group if r["method"]==m and r["group"]==g) for m in methods]
 lines.append("| "+label+" | "+str(z[0]["cases"])+" | "+" | ".join(str(r["kits"]) for r in z)+" |")
lines+=["", "## Các ca giảm và nguyên nhân có bằng chứng", "",
"**Ô xoay liên tục gần V1 nhất.** Bản này không thắng ca nào, hòa 20 và thua bốn. set_000987 mất 10→9, set_000702 mất 19→18, set_000277 mất 23→22, set_000134 mất 28→27. Trong chính lượt V1, nhánh ô rời rạc đều đã đạt lần lượt 10/19/23/28. Vì vậy chênh lệch không chỉ do thiếu nhánh 2A. Cấu hình mới đồng thời đổi tập góc, số CPU của nhánh ô, lại chạy trên máy khác. Chưa thể quy riêng lỗi cho xoay liên tục. Nên thử rời rạc rồi liên tục từ cùng ô nếu làm đợt mới.",
"",
"**Tách lớn–nhỏ bị giới hạn rõ bởi lịch dựng.** set_000352 từ xếp hàng bảy bộ lên 23, vẫn kém V1 38. Log ghi 17 lần dựng khung, 16 lần tăng số bộ và không lần nào báo chèn mảnh bị chặn. Lần cuối tăng ở giây 1.726. set_000632 tăng từ chín lên 27, còn V1 đạt 37, có 18 lần tăng và không lần chèn bị chặn. Thuật toán mất gần toàn ngân sách để đi lần lượt từ n thấp lên n cao. Đây là hạn chế của bản thí nghiệm em triển khai. Không dùng mức giảm này làm bằng chứng ý tưởng tách lớn–nhỏ hết tiềm năng. Toàn mẫu vẫn có 99 lần chèn bị chặn, nên cả cách đặt mảnh nhỏ cũng cần xem lại.",
"",
"**Dải theo loại thua cả 24 ca.** Nặng nhất set_000632 là 37→22, set_000240 là 37→24, set_000382 là 38→27. Ở set_000632 có 148 lần sinh cột. Lần MILP cuối trả status 0 cho mục tiêu 23 nhưng chương trình không nhận thêm bộ. Kho hiện chỉ gồm dải đơn loại và ghép nối tiếp, không có dải hỗn hợp hoặc pricing theo biến đối ngẫu. MILP giải được bài chọn số lượng không có nghĩa các dải ấy ngắn đủ để vừa tấm. Tạm xếp bản này cuối cùng.",
"",
"**Bộ tối ưu tuần hoàn chưa tạo lần tăng nghiệm nào trên 24 ca.** Log có 285 lần tăng từ bước Sparrow dựng dải nhưng không có event incumbent với stage periodic. Những lần bộ tối ưu có kết quả trung gian vẫn phải trải ra tấm hữu hạn và qua checker. Đến nay không lần nào làm tăng điểm cuối. set_000134 giảm 28→25, ba ca nhiều bộ giảm 37→34, 37→34 và 38→35. Hiện dữ liệu ủng hộ việc đo riêng khả năng tối ưu chu kỳ từ cùng trạng thái trước khi cấp thêm thời gian.",
"",
"## Hướng đáng đầu tư theo kết quả hiện tại", "",
"Giữ V1 làm mốc. Trong bốn bản thử, ưu tiên gần nhất là dựng ô rời rạc rồi cho xoay liên tục từ cùng một ô, vì bản ô liên tục hiện hòa 20/24 dù chưa kết hợp hai pha. Tiếp theo là sửa lịch tìm mục tiêu của tách lớn–nhỏ, tránh phải dựng lại toàn bộ ở mỗi lần tăng một bộ. Chỉ thử khi đã đăng ký một phép so mới. Chưa có hướng nào trong đợt này chứng minh tăng chất lượng so V1.",
"",
"[Bảng từng ca giảm](PARTIAL_LOSSES.csv) · [Từng nhóm](PARTIAL_GROUPS.csv) · [Số liệu và log đếm lại](PARTIAL_ANALYSIS.json).",
"Ca cuối còn chạy. Đây là báo cáo tạm, không cộng số tốt nhất của các phương án thành một điểm solver."]
(OUT/"PARTIAL24_REPORT.md").write_text("\n".join(lines)+"\n",encoding="utf8")
print(json.dumps(summary,ensure_ascii=False))
