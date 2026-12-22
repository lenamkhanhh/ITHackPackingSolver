"""Hidden local collector. Publishes analysis on the experiment branch only."""
import json,os,subprocess,sys,time,traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
STORE=HERE.parents[3]/"PHASE0_25"
dest=STORE/"phase0-full-v1"
flags={"creationflags":0x08000000} if os.name=="nt" else {}

def command(args,timeout=300):
    return subprocess.run(args,cwd=ROOT,capture_output=True,text=True,encoding="utf8",
                          errors="replace",timeout=timeout,**flags)

def report():
    rows=[json.loads(l) for f in dest.glob("p*/rows.jsonl")
          for l in f.read_text().splitlines() if l.strip()]
    if len(rows)!=125:return False
    results=ROOT/"results/phase0"
    results.mkdir(exist_ok=True,parents=True)
    (results/"rows.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows),encoding="utf8")
    plan=json.loads((dest/"phase_plan.json").read_bytes())
    command([sys.executable,str(HERE/"analyze.py"),"--plan",str(HERE/"plan.json"),
             "--results",str(dest),"--output",str(results/"summary.json")]).check_returncode()
    summary=json.loads((results/"summary.json").read_bytes())
    lines=["# Phase 0 — 25 ca BTC, năm cách tìm kiếm",
           "", "Mỗi lượt có 1.800 giây, ba CPU, seed 42 và checker gốc.",
           "Đây là khảo sát trên mẫu phân tầng đã dùng dữ liệu BTC cũ để phân nhóm.",
           "Mỗi phương án chạy trên runner riêng. Tốc độ chỉ dùng tham khảo.",
           "", "| Phương án | Hợp lệ | Bộ | Phủ TB | Phủ có trọng số BTC | Thắng / hòa / thua |",
           "|---|---:|---:|---:|---:|---|"]
    for m,v in summary.items():
        lines.append(f'| {m} | {v["valid"]}/25 | {v["kits"]} | {v["coverage_pct"]:.4f}% | {v["weighted_coverage_pct"]:.4f}% | {v["wins"]}/{v["ties"]}/{v["losses"]} |')
    best=max(summary,key=lambda m:summary[m]["weighted_coverage_pct"])
    lines+=["",f"Điểm có trọng số cao nhất trong lượt này thuộc {best}.",
            "Đọc thêm từng ca và kiểm tra các ca giảm trước khi chọn hướng phát triển.",
            "Một seed trên 25 ca chưa chứng minh điểm toàn BTC1000 hoặc trần tối ưu.",
            "", "[Cấu hình và giới hạn](../../experiments/phase0/README.md)"]
    (results/"REPORT.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    # Upload log summaries, not raw layouts.
    for f in dest.glob("p*/events.jsonl"):
        target=results/"logs"/f.parent.name
        target.mkdir(parents=True,exist_ok=True)
        target.joinpath(f.name).write_bytes(f.read_bytes())
    command(["git","add","--sparse","--","results/phase0"]).check_returncode()
    command(["git","commit","-m","Phase0_results_25x5"]).check_returncode()
    command(["git","push","origin","codex/phase0"]).check_returncode()
    return True

while True:
    try:
        r=command([sys.executable,str(HERE/"monitor.py"),"phase0-full-v1"])
        (STORE/"watch_latest.log").write_text(r.stdout+"\n"+r.stderr,encoding="utf8")
        status=json.loads((dest/"STATUS.json").read_bytes()) if (dest/"STATUS.json").exists() else []
        if report():
            (STORE/"WATCH_DONE.json").write_text(json.dumps({"time":time.time(),"state":"complete"}))
            break
        if len(status)==6 and all(s["status"]=="completed" for s in status):
            (STORE/"WATCH_BLOCKED.json").write_text(json.dumps({"status":status,"reason":"Missing rows; inspect artifacts"}))
            break
    except Exception:
        (STORE/"watch_error.log").write_text(traceback.format_exc(),encoding="utf8")
    time.sleep(45)
