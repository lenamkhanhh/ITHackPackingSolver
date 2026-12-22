"""Aggregate collected Oracle 88% Probe artifacts and render ORACLE88_REPORT.md."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics

HERE = Path(__file__).resolve().parent


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--run-dir", required=True, help="Collected orchestrator state dir for the run_tag.")
    p.add_argument("--cases", default=str(HERE / "cases_25.json"))
    p.add_argument("--out-md", default=str(HERE / "ORACLE88_REPORT.md"))
    p.add_argument("--out-json", default=str(HERE / "summary.json"))
    args = p.parse_args()

    run_dir = Path(args.run_dir)
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    by_case: dict[str, list[dict[str, object]]] = {c["case_id"]: [] for c in cases}
    all_rows = []

    for res_file in sorted((run_dir / "batches").glob("*/result.json")):
        row = json.loads(res_file.read_text(encoding="utf-8"))
        all_rows.append(row)
        if row["case_id"] in by_case:
            by_case[row["case_id"]].append(row)

    arms = ["direct_aligned_cont", "direct_prog_cont", "coarse_absorb", "comp_block_squeeze"]
    tot_w = sum(c["weight"] for c in cases)

    w_v1_300 = sum(c["weight"] * c["v1_300_cov_pct"] for c in cases) / tot_w
    w_v1_1800 = sum(c["weight"] * c["v1_1800_cov_pct"] for c in cases) / tot_w
    u_v1_300 = sum(c["v1_300_cov_pct"] for c in cases) / len(cases)
    u_v1_1800 = sum(c["v1_1800_cov_pct"] for c in cases) / len(cases)

    arm_stats = {}
    for arm in arms:
        w_cov = 0.0
        u_cov = 0.0
        plus1 = 0
        plus2 = 0
        kits_gain = 0
        densities = []
        for c in cases:
            cid = c["case_id"]
            hit = next((r for r in by_case[cid] if r["arm"] == arm), None)
            best_n = c["v1_1800_n"]
            if hit and int(hit["achieved_n"]) > best_n:
                best_n = int(hit["achieved_n"])
                if best_n >= c["v1_1800_n"] + 1:
                    plus1 += 1
                if best_n >= c["v1_1800_n"] + 2:
                    plus2 += 1
                kits_gain += best_n - c["v1_1800_n"]
            cov = best_n * c["w_kit_pct"]
            w_cov += c["weight"] * cov
            u_cov += cov
            if hit and hit.get("best_target_strip_density_pct") is not None:
                densities.append(float(hit["best_target_strip_density_pct"]))
        arm_stats[arm] = {
            "weighted_cov_pct": round(w_cov / tot_w, 4),
            "unweighted_cov_pct": round(u_cov / len(cases), 4),
            "cases_plus1_or_more": plus1,
            "cases_plus2_or_more": plus2,
            "kits_gained_vs_v1_1800": kits_gain,
            "mean_target_strip_density_pct": round(statistics.mean(densities), 4) if densities else None,
        }

    # Oracle Union across all 4 arms (plus V1-1800 floor)
    per_case_summary = []
    w_oracle = 0.0
    u_oracle = 0.0
    oracle_plus1 = 0
    oracle_plus2 = 0
    oracle_kits_gain = 0
    best_densities = []
    min_gaps = []
    cases_over_90 = 0

    for c in cases:
        cid = c["case_id"]
        rows = by_case[cid]
        best_n = int(c["v1_1800_n"])
        winner = "V1-1800"
        best_gap = None
        for r in rows:
            an = int(r["achieved_n"])
            if an > best_n:
                best_n = an
                winner = str(r["arm"])
                best_gap = (r.get("final_verdict") or {}).get("min_gap_lb")
        if best_gap is not None:
            min_gaps.append(float(best_gap))

        # Best (shortest) feasible width achieved for target_n across all 4 arms
        w_cands = [
            (float(r["best_target_width_mm"]), str(r["arm"]), float(r["best_target_strip_density_pct"]))
            for r in rows
            if r.get("best_target_width_mm") is not None and r.get("best_target_strip_density_pct") is not None
        ]
        best_w, best_w_arm, best_dens = min(w_cands, key=lambda x: x[0]) if w_cands else (None, "-", None)
        if best_dens is not None:
            best_densities.append(best_dens)

        cov = best_n * c["w_kit_pct"]
        if cov >= 90.0:
            cases_over_90 += 1
        w_oracle += c["weight"] * cov
        u_oracle += cov
        delta = best_n - int(c["v1_1800_n"])
        if delta >= 1:
            oracle_plus1 += 1
        if delta >= 2:
            oracle_plus2 += 1
        oracle_kits_gain += delta

        per_case_summary.append(
            {
                "case_id": cid,
                "group": c["group"],
                "weight": c["weight"],
                "v1_300_n": c["v1_300_n"],
                "v1_1800_n": c["v1_1800_n"],
                "oracle_n": best_n,
                "delta_vs_v1_1800": delta,
                "delta_vs_v1_300": best_n - int(c["v1_300_n"]),
                "oracle_cov_pct": round(cov, 4),
                "target_cov_pct": c["target_cov_pct"],
                "winner": winner,
                "best_target_width_mm": round(best_w, 2) if best_w is not None else None,
                "best_target_width_arm": best_w_arm,
                "best_target_strip_density_pct": round(best_dens, 3) if best_dens is not None else None,
                "min_gap_lb": round(float(best_gap), 6) if best_gap is not None else None,
                "arms_completed": len(rows),
            }
        )

    w_oracle /= tot_w
    u_oracle /= len(cases)

    summary = {
        "rows_collected": len(all_rows),
        "weighted_v1_300_pct": round(w_v1_300, 4),
        "weighted_v1_1800_pct": round(w_v1_1800, 4),
        "weighted_oracle_union_pct": round(w_oracle, 4),
        "unweighted_v1_300_pct": round(u_v1_300, 4),
        "unweighted_v1_1800_pct": round(u_v1_1800, 4),
        "unweighted_oracle_union_pct": round(u_oracle, 4),
        "oracle_cases_plus1_vs_v1_1800": oracle_plus1,
        "oracle_cases_plus2_vs_v1_1800": oracle_plus2,
        "oracle_kits_gain_vs_v1_1800": oracle_kits_gain,
        "oracle_cases_over_90_pct": cases_over_90,
        "mean_best_strip_density_pct": round(statistics.mean(best_densities), 4) if best_densities else None,
        "median_best_strip_density_pct": round(statistics.median(best_densities), 4) if best_densities else None,
        "max_best_strip_density_pct": round(max(best_densities), 4) if best_densities else None,
        "min_observed_gap_lb_mm": round(min(min_gaps), 6) if min_gaps else None,
        "arms": arm_stats,
        "cases": per_case_summary,
    }
    Path(args.out_json).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Oracle Probe 88% — Kiểm chứng sự tồn tại hình học trên 25 ca phân tầng BTC",
        "",
        f"- Tổng số job thu được: `{len(all_rows)}` (mỗi job 4 vCPU, checker gốc + `margin_audit >= 1,0001 mm`).",
        f"- **V1-300s (có trọng số BTC)**: `{w_v1_300:.4f}%` (TB đều `{u_v1_300:.4f}%`)",
        f"- **V1-1800s (có trọng số BTC)**: `{w_v1_1800:.4f}%` (TB đều `{u_v1_1800:.4f}%`)",
        f"- **Oracle Union (tốt nhất trong 4 nhánh + mốc V1-1800)**: **`{w_oracle:.4f}%`** (TB đều **`{u_oracle:.4f}%`**)",
        f"- Số ca tăng so với V1-1800: **`{oracle_plus1}/25`** ca tăng `>= +1` bộ (`{oracle_plus2}/25` ca tăng `>= +2` bộ), tổng **`+{oracle_kits_gain}` bộ**.",
        f"- Số ca đạt phủ `>= 90%`: **`{cases_over_90}/25`**.",
        f"- Mật độ dải tốt nhất đạt được ở `n_V1+1`: TB **`{summary['mean_best_strip_density_pct']}%`**, trung vị **`{summary['median_best_strip_density_pct']}%`**, cao nhất **`{summary['max_best_strip_density_pct']}%`** (để TB đạt 88% cần mật độ dải ~90,63% đều).",
        f"- Cận dưới khe nhỏ nhất của mọi nghiệm mới: `{summary['min_observed_gap_lb_mm']} mm`.",
        "",
        "## Tổng hợp theo từng nhánh Oracle (khi giữ sàn V1-1800)",
        "",
        "| Nhánh | Phủ có trọng số | Phủ TB đều | Ca `>= +1` vs V1-1800 | Ca `>= +2` | Tổng bộ tăng | Mật độ dải TB ở `n+1` |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for arm in arms:
        s = arm_stats[arm]
        lines.append(
            f"| `{arm}` | {s['weighted_cov_pct']:.4f}% | {s['unweighted_cov_pct']:.4f}% | "
            f"{s['cases_plus1_or_more']}/25 | {s['cases_plus2_or_more']}/25 | +{s['kits_gained_vs_v1_1800']} | "
            f"{s['mean_target_strip_density_pct']}% |"
        )

    lines.extend(
        [
            "",
            "## Chi tiết từng ca trong 25 ca phân tầng",
            "",
            "| Ca | Nhóm | Wt | V1-300 | V1-1800 | Oracle | Δ vs 1800 | Phủ Oracle | Đích `n+1` | Rộng ngắn nhất ở `n+1` (mm) | Mật độ dải `n+1` | Nhánh thắng / ngắn nhất |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for r in per_case_summary:
        w_str = f"{r['best_target_width_mm']:.1f}" if r["best_target_width_mm"] is not None else "-"
        d_str = f"{r['best_target_strip_density_pct']:.2f}%" if r["best_target_strip_density_pct"] is not None else "-"
        tag_arm = f"**{r['winner']}**" if r["delta_vs_v1_1800"] > 0 else f"({r['best_target_width_arm']})"
        lines.append(
            f"| `{r['case_id']}` | {r['group']} | {r['weight']:.3f} | {r['v1_300_n']} | {r['v1_1800_n']} | "
            f"**{r['oracle_n']}** | +{r['delta_vs_v1_1800']} | {r['oracle_cov_pct']:.2f}% | {r['target_cov_pct']:.2f}% | "
            f"{w_str} | {d_str} | {tag_arm} |"
        )

    Path(args.out_md).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {args.out_md} | Oracle weighted={w_oracle:.4f}% (V1-1800={w_v1_1800:.4f}%, +{oracle_kits_gain} kits)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
