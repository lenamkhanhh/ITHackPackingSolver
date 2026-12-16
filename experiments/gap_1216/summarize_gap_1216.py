"""Generate results/gap_1216/{rows.jsonl, manifest.json, SUMMARY.md} from downloaded Screen40 artifacts."""
from __future__ import annotations

import collections
import json
from pathlib import Path
import shutil
import numpy as np

WT = Path(r"D:\Code\Code\AIO\Code\ZaloAIC\_publish\wt_gemini_gap")
SCRATCH = Path(r"C:\Users\HP\.gemini\antigravity\brain\8366d86d-5549-4d7c-b877-d0b2594d31ea\scratch")
ART = SCRATCH / "gap1216_artifacts" / "screen40"
RUNS_META = json.loads((SCRATCH / "gap1216_screen40_runs.json").read_text(encoding="utf-8"))
EXP_MANIFEST = json.loads((WT / "experiments/gap_1216/manifest.json").read_text(encoding="utf-8"))
OUT_DIR = WT / "results" / "gap_1216"
OUT_DIR.mkdir(parents=True, exist_ok=True)

VARIANTS = ("C", "B", "E", "T", "L", "BL")


def bootstrap_ci(diffs: np.ndarray, n_boot: int = 10000, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(diffs)
    boots = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        boots[b] = diffs[rng.integers(0, n, size=n)].sum()
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return float(lo), float(hi)


def main() -> int:
    rows: list[dict] = []
    for rf in sorted(ART.rglob("rows.jsonl")):
        for ln in rf.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows.append(json.loads(ln))

    v_order = {v: i for i, v in enumerate(VARIANTS)}
    rows.sort(key=lambda r: (r["case_id"], v_order[r["variant"]]))
    assert len(rows) == 240, f"Expected 240 rows, got {len(rows)}"

    # Write rows.jsonl
    rows_out = OUT_DIR / "rows.jsonl"
    with rows_out.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Write manifest.json with exact run links, hashes, and decision
    res_manifest = dict(EXP_MANIFEST)
    res_manifest["research_branch"] = "research/gemini-gap-1216"
    res_manifest["code_commit"] = RUNS_META["code_sha"]
    res_manifest["geo_sweeps_branch"] = "bench/gap-1216"
    res_manifest["geo_sweeps_source_ref"] = RUNS_META["source_ref"]
    res_manifest["binaries_sha256"] = {
        "sparrow_i1": "f7cfebb1668366abbaf4b2650261445e07d7ca65adefe37a899375e9101688d7",
        "rebuilt_irregular": "f92b744b7a6ca4dd0574fc410ff025d911ba0e7c68003b36205709f34b33e0f4",
        "warm_runner": "cbdde1da43b46bec5591a72a09fda885ae1695722fe63c19190b5367861b8f5c",
    }
    res_manifest["runs"] = RUNS_META["runs"]
    res_manifest["screening_decision"] = {
        "selected_candidate": None,
        "outcome": "NEGATIVE_STOP_AFTER_SCREEN40",
        "reason": (
            "B (-3), E (-2), T (-2), BL (-2) all scored fewer kits than control C (786). "
            "L tied C on kits (786, dC=+0, W/T/L=2/36/2) but was slower (73.22s vs 72.70s), "
            "lower mean density (81.68% vs 81.73%), higher excess_n1 (3.051% vs 2.948%), "
            "and improved 0/40 blocks (total_saved_mm=0.00), so no genuine winning candidate exists."
        ),
        "confirm150_ran": False,
        "ref33_ran": False,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(res_manifest, indent=2), encoding="utf-8")

    # Compute summary metrics
    cases = sorted({r["case_id"] for r in rows})
    by_cv = {(r["case_id"], r["variant"]): r for r in rows}
    by_v = collections.defaultdict(list)
    for r in rows:
        by_v[r["variant"]].append(r)

    stats = {}
    for v in VARIANTS:
        sub = [by_cv[(c, v)] for c in cases]
        walls = np.array([r["wall_s"] for r in sub], dtype=float)
        utils = np.array([r["utilization"] for r in sub], dtype=float)
        exs = np.array([r["excess_n1_after_c2r1"] for r in sub if r.get("excess_n1_after_c2r1") is not None], dtype=float)
        diffs = np.array([by_cv[(c, v)]["n"] - by_cv[(c, "C")]["n"] for c in cases], dtype=int)
        lo, hi = (0.0, 0.0) if v == "C" else bootstrap_ci(diffs, 10000, 0)
        stats[v] = {
            "kits": int(sum(r["n"] for r in sub)),
            "delta": int(diffs.sum()),
            "ci_lo": lo,
            "ci_hi": hi,
            "w": int((diffs > 0).sum()),
            "t": int((diffs == 0).sum()),
            "l": int((diffs < 0).sum()),
            "valid": int(sum(1 for r in sub if r["valid"])),
            "crash": int(sum(1 for r in sub if r["crashed"])),
            "timeout": int(sum(1 for r in sub if r["timeout"])),
            "util_pct": float(utils.mean() * 100.0),
            "ex_pct": float(exs.mean() * 100.0) if exs.size else float("nan"),
            "wall_mean": float(walls.mean()),
            "wall_p50": float(np.percentile(walls, 50)),
            "wall_p99": float(np.percentile(walls, 99)),
            "wall_max": float(walls.max()),
        }

    # Build SUMMARY.md
    pytest_run = next(r for r in RUNS_META["runs"] if r["stage"] == "pytest")
    s40_runs = [r for r in RUNS_META["runs"] if r["stage"] == "screen40"]

    L = []
    L.append("# PackingSolver — Thử nghiệm GAP 12/16 (B, E, T, L và B+L)")
    L.append("")
    L.append("## 1. Phiên bản, hash & link chạy CI")
    L.append("")
    L.append(f"- **Base**: `be1ceda6388eb3b1d0894c7768fe947a9a1e0ea8` (musl static binaries, C1 60 s).")
    L.append(f"- **Nhánh nghiên cứu**: `research/gemini-gap-1216`, commit code đóng băng: `{RUNS_META['code_sha']}`.")
    L.append(f"- **Worktree riêng**: `D:/Code/Code/AIO/Code/ZaloAIC/_publish/wt_gemini_gap`.")
    L.append(f"- **Overlay `geo-sweeps`**: nhánh `bench/gap-1216`, commit `{RUNS_META['source_ref'][:12]}`.")
    L.append("- **Binary SHA256 (không đổi so với `be1ceda`)**:")
    L.append("  - `sparrow_i1`: `f7cfebb1668366abbaf4b2650261445e07d7ca65adefe37a899375e9101688d7`")
    L.append("  - `rebuilt_irregular`: `f92b744b7a6ca4dd0574fc410ff025d911ba0e7c68003b36205709f34b33e0f4`")
    L.append("  - `warm_runner`: `cbdde1da43b46bec5591a72a09fda885ae1695722fe63c19190b5367861b8f5c`")
    L.append(f"- **Unit test (`pytest solver/ checker/`)**: **113/113 PASSED** (Windows cục bộ + Linux Actions [{pytest_run['run_id']}]({pytest_run['url']})).")
    L.append("- **Sàng lọc 40 ca (6 nhánh ghép cặp trên cùng runner, seed 42, 3 CPU, 120 s, đảo thứ tự, 1 ca/job)**:")
    for r in s40_runs:
        L.append(f"  - `{r['repo']}` ({r['n_batches']} job): run **`{r['run_id']}`** — [{r['url']}]({r['url']}) (`{r['conclusion']}`)")
    L.append("- **Tập dữ liệu đóng băng** (từ `fe_pace/manifest.json`, loại 10 ca trùng `ref33` còn 190 dev): `screen40` = 40 ca đầu đã sắp xếp (`set_000006`..`set_000124`), `confirm150` = 150 ca còn lại (`set_000126`..`set_000774`), `ref33` = 33 ca. Không đụng `test_locked` / 210 ca khóa.")
    L.append("")

    L.append("## 2. Kết quả sàng lọc 40 ca (C vs B / E / T / L / B+L)")
    L.append("")
    L.append("| Nhánh | Cờ bổ sung trên C | Tổng bộ (`n`) | Δ vs C | CI 95% (10.000, seed 0) | W/T/L | Hợp lệ | Crash/TO | Mật độ TB | Độ dư `n+1` TB | Wall TB (s) | p50 (s) | p99 (s) | Max (s) |")
    L.append("| --- | --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    flag_desc = {
        "C": "`--early-exit-excess 0.01`",
        "B": "`+ --gap-b`",
        "E": "`+ --gap-e`",
        "T": "`+ --gap-t`",
        "L": "`+ --gap-l`",
        "BL": "`+ --gap-b --gap-l`",
    }
    for v in VARIANTS:
        s = stats[v]
        ci_s = "—" if v == "C" else f"[{s['ci_lo']:+.1f}, {s['ci_hi']:+.1f}]"
        wtl_s = "—" if v == "C" else f"{s['w']}/{s['t']}/{s['l']}"
        L.append(
            f"| **`{v}`** | {flag_desc[v]} | **{s['kits']}** | {s['delta']:+d} | {ci_s} | {wtl_s} | "
            f"{s['valid']}/40 | {s['crash']}/{s['timeout']} | {s['util_pct']:.2f}% | {s['ex_pct']:.3f}% | "
            f"{s['wall_mean']:.2f} | {s['wall_p50']:.2f} | {s['wall_p99']:.2f} | {s['wall_max']:.2f} |"
        )
    L.append("")
    L.append("- **Mọi nhánh đều 40/40 hợp lệ (`margin >= 1.0001 mm`), 0 crash, 0 timeout, max wall `101.94–104.52 s` (≤ 110 s).**")
    L.append("")

    L.append("## 3. Tín hiệu chẩn đoán theo từng hướng (mật độ, độ dư `n+1`, cơ chế)")
    L.append("")
    # B & BL diagnostics
    b_n1 = [r["gap_b_n1"] for r in by_v["B"] if r.get("gap_b_n1")]
    bl_n1 = [r["gap_b_n1"] for r in by_v["BL"] if r.get("gap_b_n1")]
    b_ad = sum(1 for x in b_n1 if x.get("adopted"))
    bl_ad = sum(1 for x in bl_n1 if x.get("adopted"))
    b_sav = [x.get("saved_mm", 0.0) for x in b_n1 if x.get("saved_mm") is not None]
    bl_sav = [x.get("saved_mm", 0.0) for x in bl_n1 if x.get("saved_mm") is not None]
    e_ev = [r["gap_e"] for r in by_v["E"] if r.get("gap_e")]
    s1_w = sum(1 for x in e_ev if x.get("won_stage") == "stage1")
    s2_tr = sum(1 for x in e_ev if x.get("stage2_triggered"))
    s2_w = sum(1 for x in e_ev if x.get("won_stage") == "stage2")
    t_decs = collections.Counter((r.get("gap_t") or {}).get("decision", {}).get("action", "none") for r in by_v["T"])
    l_ev = [r["gap_l"] for r in by_v["L"] if r.get("gap_l")]
    l_imp = sum(x.get("blocks_improved", 0) for x in l_ev)
    l_ms = float(np.mean([x.get("elapsed_s", 0.0) for x in l_ev])) if l_ev else 0.0

    L.append(
        f"- **B (đa dạng block, `gap_b.py`)**: giữ trung bình `{np.mean([x.get('total_candidates', 0) for x in b_n1]):.2f}` ứng viên/ca (`<= 3/k`). "
        f"DP chi phí ghép thực rút ngắn được dải `n+1` trên **{b_ad}/40** ca (TB `{np.mean(b_sav):.2f} mm`, tối đa `{max(b_sav):.2f} mm`; `BL`: `{bl_ad}/40` ca, tối đa `{max(bl_sav):.2f} mm`), "
        f"giảm độ dư `n+1` TB từ **`2.948%` xuống `2.778%`** (`-0.170 pp`). Tuy nhiên việc tách 20% ngân sách C1 (`~12 s`) cho đợt seed song song làm giảm chất lượng block 3-luồng chính ở vài ca nên tổng bộ giảm (`-3`, `0/37/3`)."
    )
    L.append(
        f"- **E (nén 2 giai đoạn, `gap_e.py`)**: chạy C3 trên `{len(e_ev)}` ca — Stage 1 thắng sớm `{s1_w}` ca (`~85–87 s`), Stage 2 (hình chính xác + `pad_warm` + `io_reserve=3`) kích hoạt trên `{s2_tr}` ca sát đích (`<= 0.8%`), "
        f"hợp lệ **100%** (0 lỗi rò rỉ) và **cứu thành công 1 ca** (`set_000074`, từ `6004.12 mm` xuống `<= 6000 mm`), wall max thấp nhất (`101.94 s`). "
        f"Tuy nhiên chia ngân sách Stage 1 còn 60% (`~22 s`) khiến tổng bộ giảm nhẹ (`-2`, `1/36/3`)."
    )
    L.append(
        f"- **T (chia thời gian thích nghi, `gap_t.py`)**: phân nhánh `{dict(t_decs)}`. Nhánh `focused_r2` chạy trên 4 ca sát biên (`1.53%–1.85%`) và rút giảm độ dư `n+1` trên 3/4 ca (`set_000010`: `1.67%→1.47%`, `set_000104`: `1.71%→1.25%`, `set_000114`: `1.85%→1.46%`) trong `73–79 s`, "
        f"nhưng chưa kéo xuống `<= 1.1%` để thêm bộ, trong khi co C1 xuống `54 s` ở ca `U` nhỏ làm mất 1 bộ ở `set_000030` (tổng `-2`, `2/34/4`)."
    )
    L.append(
        f"- **L (phá & tái xếp cục bộ, `gap_l.py`)**: chạy trên 40/40 ca (TB `{l_ms:.2f} s`/ca) nhưng **`blocks_improved = {l_imp}/40` (`0.00 mm` tiết kiệm)**. "
        f"Các block C1 từ Sparrow trên BTC đã nén chặt (`~82%`) nên không còn lỗ rỗng nội bộ đủ lớn để tái chèn nhóm biên bằng lưới `12 mm` + 8 góc rời rạc trong `0.65 s`/block. Kết quả `786` (`+0`, `2/36/2`, chậm hơn `C` `+0.52 s`) hoàn toàn là nhiễu chạy lại của Sparrow đa luồng."
    )
    L.append(
        f"- **B+L (`BL`)**: kết hợp chạy đúng kỹ thuật (40/40 hợp lệ, wall TB thấp nhất `72.20 s`), nhưng thừa hưởng việc tách C1 của B và `0` cải thiện từ L nên đạt `784` (`-2`, `1/36/3`)."
    )
    L.append("")

    L.append("## 4. Quyết định cổng & giới hạn")
    L.append("")
    L.append("- **Nhánh thắng**: **Không có** (kết quả âm rõ ràng sau sàng lọc 40 ca).")
    L.append("  - `B` (`-3`), `E` (`-2`), `T` (`-2`), `BL` (`-2`) đều giảm tổng bộ so với `C` (`786`).")
    L.append("  - `L` hòa tổng bộ (`786`, `Δ=+0`, `W/T/L=2/36/2`) nhưng chậm hơn `C` (`73.22 s` vs `72.70 s`), mật độ TB thấp hơn (`81.68%` vs `81.73%`), độ dư `n+1` cao hơn (`3.051%` vs `2.948%`), và thực tế **`0/40` block được cải thiện** (`0.00 mm` tiết kiệm — tương đương no-op cộng `+0.81 s` overhead).")
    L.append("- **Hành động theo đúng spec**: chốt kết quả âm và **dừng trước bước xác nhận 150 ca và `ref33 × 3`**, không sửa cờ/ngưỡng sau khi xem số, không chạy tốn 300 lượt xác nhận cho một nhánh không tạo cải thiện.")
    L.append("- **Mốc đối chiếu lịch sử** (chỉ ghi nhận tham khảo, không chạy mới đối thủ và không suy diễn vượt): `C` trên `ref33` ở lượt `fe_pace` đạt `690` bộ (`67.45 s` TB) so với mốc lịch sử Minh v16 trung bình `698.67` bộ/33 ở lượt độc lập trước đó.")
    L.append("- **Giới hạn rút ra từ số đo**:")
    L.append("  1. Cắt bớt thời gian 3-luồng của C1 (như B lấy 20% hay T cắt xuống 54 s ở `U` nhỏ) gây thiệt hại block đơn lớn hơn lợi ích ghép profile (~1 mm) hoặc r2 ngắn.")
    L.append("  2. Nén hình chính xác 2 giai đoạn (E) đạt độ an toàn 100% và cứu được ca rất sát (`0.07%` dư), nhưng cần tránh cắt quá sâu ngân sách Stage 1.")
    L.append("  3. Phá và tái xếp rời rạc trên Python/Shapely (L) không đủ tinh để cải thiện block đã qua 15 s tối ưu liên tục của Sparrow.")
    L.append("")

    L.append("## 5. Lệnh tái lập")
    L.append("")
    L.append("```bash")
    L.append("# Unit tests (113 tests, không gọi Sparrow)")
    L.append("python -m pytest -v solver/ checker/")
    L.append("")
    L.append("# Chạy 1 ca cụ thể theo từng nhánh trên Linux (3 CPU, 120s, seed 42)")
    L.append("python solver/solve.py --input <case.json> --output out_C.json --seed 42 --early-exit-excess 0.01")
    L.append("python solver/solve.py --input <case.json> --output out_B.json --seed 42 --early-exit-excess 0.01 --gap-b")
    L.append("python solver/solve.py --input <case.json> --output out_E.json --seed 42 --early-exit-excess 0.01 --gap-e")
    L.append("python solver/solve.py --input <case.json> --output out_T.json --seed 42 --early-exit-excess 0.01 --gap-t")
    L.append("python solver/solve.py --input <case.json> --output out_L.json --seed 42 --early-exit-excess 0.01 --gap-l")
    L.append("python solver/solve.py --input <case.json> --output out_BL.json --seed 42 --early-exit-excess 0.01 --gap-b --gap-l")
    L.append("```")
    L.append("")

    (OUT_DIR / "SUMMARY.md").write_text("\n".join(L), encoding="utf-8")
    print(f"Wrote {rows_out} (240 rows), manifest.json, and SUMMARY.md ({len(L)} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
