"""Summarize Part 1 (M1/M2) rows into M_ROWS.jsonl (enriched) and M_SUMMARY.md."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

BOOTSTRAP_ITERS = 10_000
BOOTSTRAP_SEED = 0
SHEET_LENGTH_MM = 6000.0
CONFIGS = ("A", "B", "C", "D")


def load_default_n(full1000_path: Path) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for line in full1000_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        cid = str(r.get("case_id") or r.get("id") or r.get("case"))
        mapping[cid] = int(r["n"])
    return mapping


def enrich_rows(raw_rows: list[dict[str, Any]], default_n: dict[str, int]) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []
    for r in raw_rows:
        row = dict(r)
        cid = str(row["case"])
        n_def = default_n.get(cid)
        lpk = row.get("best_len_per_kit")
        row["n_default"] = n_def
        if n_def is not None and lpk is not None and row.get("valid", True):
            excess = (n_def + 1) * float(lpk) / SHEET_LENGTH_MM - 1.0
            row["excess_n1"] = round(float(excess), 8)
            row["flip"] = 1 if excess <= 0.0 else 0
        else:
            row["excess_n1"] = None
            row["flip"] = 0
        enriched.append(row)
    cfg_ord = {c: i for i, c in enumerate(CONFIGS)}
    enriched.sort(key=lambda r: (str(r["case"]), cfg_ord.get(str(r["config"]), 99)))
    return enriched


def paired_bootstrap_ci(
    deltas: list[float] | np.ndarray,
    n_resamples: int = BOOTSTRAP_ITERS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, float | int]:
    arr = np.asarray(deltas, dtype=np.float64)
    n = int(arr.size)
    if n == 0:
        return {"n": 0, "mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan")}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_resamples, n))
    means = arr[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {"n": n, "mean": float(arr.mean()), "ci_low": float(lo), "ci_high": float(hi)}


def compute_m1m2_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_case_cfg: dict[tuple[str, str], dict[str, Any]] = {}
    cases_set: set[str] = set()
    for r in rows:
        cid = str(r["case"])
        cfg = str(r["config"])
        cases_set.add(cid)
        by_case_cfg[(cid, cfg)] = r
    cases = sorted(cases_set)

    stats: dict[str, dict[str, Any]] = {}
    for cfg in CONFIGS:
        lpks = []
        excesses = []
        flips = 0
        valid_cases = 0
        for cid in cases:
            r = by_case_cfg.get((cid, cfg))
            if r and r.get("valid") and r.get("best_len_per_kit") is not None:
                valid_cases += 1
                lpks.append(float(r["best_len_per_kit"]))
                if r.get("excess_n1") is not None:
                    excesses.append(float(r["excess_n1"]))
                flips += int(r.get("flip", 0))
        arr_lpk = np.asarray(lpks, dtype=np.float64)
        arr_exc = np.asarray(excesses, dtype=np.float64)
        stats[cfg] = {
            "n_cases": valid_cases,
            "mean_lpk": float(arr_lpk.mean()) if arr_lpk.size else float("nan"),
            "std_lpk": float(arr_lpk.std(ddof=1)) if arr_lpk.size > 1 else float("nan"),
            "total_flip": flips,
            "excess_median": float(np.median(arr_exc)) if arr_exc.size else float("nan"),
            "excess_p90": float(np.percentile(arr_exc, 90)) if arr_exc.size else float("nan"),
        }

    deltas_vs_a: dict[str, dict[str, Any]] = {}
    for cfg in ("B", "C", "D"):
        abs_deltas = []
        rel_deltas = []  # (X - A) / A; negative means X is shorter than A
        rel_gains = []   # (A - X) / A; positive means X is shorter than A
        for cid in cases:
            ra = by_case_cfg.get((cid, "A"))
            rx = by_case_cfg.get((cid, cfg))
            if (
                ra
                and rx
                and ra.get("valid")
                and rx.get("valid")
                and ra.get("best_len_per_kit") is not None
                and rx.get("best_len_per_kit") is not None
            ):
                la = float(ra["best_len_per_kit"])
                lx = float(rx["best_len_per_kit"])
                abs_deltas.append(lx - la)
                rel_deltas.append((lx - la) / la)
                rel_gains.append((la - lx) / la)
        boot_abs = paired_bootstrap_ci(abs_deltas)
        boot_rel = paired_bootstrap_ci(rel_deltas)
        boot_gain = paired_bootstrap_ci(rel_gains)
        # Rule: shorter than A by >= 0.5% AND 95% CI of reduction strictly > 0
        qualifies = bool(
            np.isfinite(boot_gain["mean"])
            and boot_gain["mean"] >= 0.005
            and boot_gain["ci_low"] > 0.0
        )
        deltas_vs_a[cfg] = {
            "n": boot_abs["n"],
            "abs": boot_abs,
            "rel": boot_rel,
            "gain": boot_gain,
            "qualifies": qualifies,
        }

    qualifying = [cfg for cfg in ("B", "C", "D") if deltas_vs_a[cfg]["qualifies"]]
    if qualifying:
        # Pick the qualifying config with shortest mean best_len_per_kit (highest mean gain)
        selected = max(qualifying, key=lambda c: float(deltas_vs_a[c]["gain"]["mean"]))
        reason = f"{selected} shorter than A by >= 0.5% with 95% CI > 0"
    else:
        selected = "B"
        reason = "no config reached >= 0.5% reduction with 95% CI > 0; fallback to B per spec"

    return {
        "n_cases": len(cases),
        "stats": stats,
        "deltas_vs_a": deltas_vs_a,
        "selected_c1": selected,
        "selection_reason": reason,
    }


def render_m1m2_markdown(summary: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Part 1 Microbench Summary (M1, M2)")
    lines.append("")
    lines.append(
        f"Cases: {summary['n_cases']} | Bootstrap: {BOOTSTRAP_ITERS:,} resamples, seed {BOOTSTRAP_SEED} (paired by case)."
    )
    lines.append("")
    lines.append("## 1. Cấu hình A, B, C, D")
    lines.append("")
    lines.append("| Cấu hình | Số ca | TB best_len_per_kit (mm) | Tổng flip (excess_n1 ≤ 0) | Trung vị excess_n1 | P90 excess_n1 |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for cfg in CONFIGS:
        s = summary["stats"][cfg]
        lines.append(
            f"| {cfg} | {s['n_cases']} | {s['mean_lpk']:.4f} | {s['total_flip']} | "
            f"{s['excess_median']*100:+.3f}% | {s['excess_p90']*100:+.3f}% |"
        )
    lines.append("")
    lines.append("## 2. Chênh lệch ghép cặp so với A (X − A)")
    lines.append("")
    lines.append("| So sánh | Số ca | Δ (X − A) mm [CI 95%] | Δ tương đối (X − A)/A [CI 95%] | Đạt ngưỡng (≤ −0.5%, CI < 0) |")
    lines.append("|---|---:|---|---|---|")
    for cfg in ("B", "C", "D"):
        d = summary["deltas_vs_a"][cfg]
        ab = d["abs"]
        rl = d["rel"]
        q = "YES" if d["qualifies"] else "NO"
        lines.append(
            f"| {cfg} − A | {d['n']} | {ab['mean']:+.4f} [{ab['ci_low']:+.4f}, {ab['ci_high']:+.4f}] | "
            f"{rl['mean']*100:+.3f}% [{rl['ci_low']*100:+.3f}%, {rl['ci_high']*100:+.3f}%] | {q} |"
        )
    lines.append("")
    lines.append(f"**Cấu hình chọn cho C1:** `{summary['selected_c1']}` ({summary['selection_reason']}).")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-rows", required=True, help="Raw JSONL rows from M1/M2 workers")
    parser.add_argument("--full1000", required=True, help="Path to results/full1000_rows.jsonl")
    parser.add_argument("--out-rows", required=True, help="Path to write enriched results/parity/M_ROWS.jsonl")
    parser.add_argument("--out-md", required=True, help="Path to write results/parity/M_SUMMARY.md")
    args = parser.parse_args()

    raw = [json.loads(l) for l in Path(args.raw_rows).read_text(encoding="utf-8").splitlines() if l.strip()]
    default_n = load_default_n(Path(args.full1000))
    enriched = enrich_rows(raw, default_n)

    out_rows = Path(args.out_rows)
    out_rows.parent.mkdir(parents=True, exist_ok=True)
    with out_rows.open("w", encoding="utf-8") as f:
        for r in enriched:
            f.write(json.dumps(r) + "\n")

    summary = compute_m1m2_summary(enriched)
    md = render_m1m2_markdown(summary)
    out_md = Path(args.out_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
