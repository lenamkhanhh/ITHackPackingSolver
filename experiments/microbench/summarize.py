"""Aggregate results/microbench/rows.jsonl into results/microbench/SUMMARY.md."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from typing import Any

import numpy as np

BOOTSTRAP_ITERS = 10_000
BOOTSTRAP_SEED = 0
K_VALUES = (1, 2, 4, 8)
EXPS = ("E1-fixed", "E1-scaled", "E2-pair")


def load_rows(rows_path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in rows_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def paired_bootstrap_ci(
    deltas: list[float] | np.ndarray,
    n_resamples: int = BOOTSTRAP_ITERS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, float | int]:
    """Compute mean, median, positive count, and 95% paired bootstrap CI (percentile)."""
    arr = np.asarray(deltas, dtype=np.float64)
    n = int(arr.size)
    if n == 0:
        return {
            "n": 0,
            "mean": float("nan"),
            "median": float("nan"),
            "ci_low": float("nan"),
            "ci_high": float("nan"),
            "n_pos": 0,
            "n_neg": 0,
        }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_resamples, n))
    boot_means = arr[idx].mean(axis=1)
    ci_low, ci_high = np.percentile(boot_means, [2.5, 97.5])
    return {
        "n": n,
        "mean": float(arr.mean()),
        "median": float(np.median(arr)),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "n_pos": int(np.sum(arr > 0.0)),
        "n_neg": int(np.sum(arr < 0.0)),
    }


def compute_summary(rows: list[dict[str, Any]], expected_cases: int = 40) -> dict[str, Any]:
    """Compute all 5 summary sections from rows.jsonl records."""
    # Group valid densities by (exp, k, case, seed)
    by_exp_k: dict[tuple[str, int], list[float]] = defaultdict(list)
    by_case_exp_k: dict[tuple[str, str, int], dict[int, float]] = defaultdict(dict)
    counts_by_exp: dict[str, dict[str, int]] = {
        exp: {"present": 0, "valid": 0, "invalid_geom": 0, "sparrow_error": 0} for exp in EXPS
    }
    cases_seen: set[str] = set()

    for r in rows:
        case = str(r["case"])
        exp = str(r["exp"])
        k = int(r["k"])
        seed = int(r["seed"])
        valid = bool(r["valid"])
        rc = int(r["sparrow_exit"])
        dens = r.get("density")
        cases_seen.add(case)

        if exp not in counts_by_exp:
            counts_by_exp[exp] = {"present": 0, "valid": 0, "invalid_geom": 0, "sparrow_error": 0}
        counts_by_exp[exp]["present"] += 1

        if rc != 0:
            counts_by_exp[exp]["sparrow_error"] += 1
        elif not valid or dens is None:
            counts_by_exp[exp]["invalid_geom"] += 1
        else:
            counts_by_exp[exp]["valid"] += 1
            d_val = float(dens)
            by_exp_k[(exp, k)].append(d_val)
            by_case_exp_k[(case, exp, k)][seed] = d_val

    all_cases = sorted(cases_seen)

    # 1. E1 mean density by k for E1-fixed and E1-scaled
    e1_table: dict[str, dict[int, dict[str, float | int]]] = {}
    for exp in ("E1-fixed", "E1-scaled"):
        e1_table[exp] = {}
        for k in K_VALUES:
            vals = by_exp_k.get((exp, k), [])
            arr = np.asarray(vals, dtype=np.float64)
            e1_table[exp][k] = {
                "n_valid": int(arr.size),
                "mean": float(arr.mean()) if arr.size else float("nan"),
                "std": float(arr.std(ddof=1)) if arr.size > 1 else float("nan"),
            }

    # 2. E1 paired delta d(8) - max(d(1), d(2), d(4)) by case (seed-averaged per case & k)
    e1_deltas: dict[str, dict[str, float | int]] = {}
    for exp in ("E1-fixed", "E1-scaled"):
        deltas: list[float] = []
        for case in all_cases:
            k_means: dict[int, float] = {}
            for k in K_VALUES:
                seed_map = by_case_exp_k.get((case, exp, k), {})
                if seed_map:
                    k_means[k] = float(np.mean(list(seed_map.values())))
            if len(k_means) == 4:
                delta = k_means[8] - max(k_means[1], k_means[2], k_means[4])
                deltas.append(delta)
        e1_deltas[exp] = paired_bootstrap_ci(deltas)

    # 3. Seed noise: mean |d(seed1) - d(seed2)| at the same (case, exp, k)
    seed_diffs_all: list[float] = []
    seed_diffs_by_exp: dict[str, list[float]] = defaultdict(list)
    seed_diffs_by_exp_k: dict[tuple[str, int], list[float]] = defaultdict(list)

    for (case, exp, k), seed_map in sorted(by_case_exp_k.items()):
        if 1 in seed_map and 2 in seed_map:
            diff = abs(seed_map[1] - seed_map[2])
            seed_diffs_all.append(diff)
            seed_diffs_by_exp[exp].append(diff)
            seed_diffs_by_exp_k[(exp, k)].append(diff)

    seed_noise = {
        "overall": {
            "n_pairs": len(seed_diffs_all),
            "mean": float(np.mean(seed_diffs_all)) if seed_diffs_all else float("nan"),
            "median": float(np.median(seed_diffs_all)) if seed_diffs_all else float("nan"),
        },
        "by_exp": {
            exp: {
                "n_pairs": len(seed_diffs_by_exp[exp]),
                "mean": float(np.mean(seed_diffs_by_exp[exp])) if seed_diffs_by_exp[exp] else float("nan"),
                "median": float(np.median(seed_diffs_by_exp[exp])) if seed_diffs_by_exp[exp] else float("nan"),
            }
            for exp in EXPS
        },
        "by_exp_k": {
            f"{exp}:k={k}": {
                "n_pairs": len(seed_diffs_by_exp_k[(exp, k)]),
                "mean": float(np.mean(seed_diffs_by_exp_k[(exp, k)])) if seed_diffs_by_exp_k[(exp, k)] else float("nan"),
            }
            for exp in EXPS
            for k in (K_VALUES if exp != "E2-pair" else (4,))
        },
    }

    # 4. E2: d(pair) - d(base) per case (base = E1-fixed k=4)
    e2_base_vals: list[float] = []
    e2_pair_vals: list[float] = []
    e2_deltas_list: list[float] = []
    for case in all_cases:
        base_map = by_case_exp_k.get((case, "E1-fixed", 4), {})
        pair_map = by_case_exp_k.get((case, "E2-pair", 4), {})
        if base_map and pair_map:
            b_mean = float(np.mean(list(base_map.values())))
            p_mean = float(np.mean(list(pair_map.values())))
            e2_base_vals.append(b_mean)
            e2_pair_vals.append(p_mean)
            e2_deltas_list.append(p_mean - b_mean)

    e2_summary = paired_bootstrap_ci(e2_deltas_list)
    e2_summary["mean_base"] = float(np.mean(e2_base_vals)) if e2_base_vals else float("nan")
    e2_summary["mean_pair"] = float(np.mean(e2_pair_vals)) if e2_pair_vals else float("nan")

    # 5. Validity / error table
    expected_map = {
        "E1-fixed": expected_cases * 4 * 2,
        "E1-scaled": expected_cases * 4 * 2,
        "E2-pair": expected_cases * 2,
    }
    validity_table: dict[str, dict[str, int | float]] = {}
    tot_expected = tot_present = tot_valid = tot_inv_geom = tot_err = 0
    for exp in EXPS:
        c = counts_by_exp[exp]
        exp_n = expected_map[exp]
        missing = max(0, exp_n - c["present"])
        tot_expected += exp_n
        tot_present += c["present"]
        tot_valid += c["valid"]
        tot_inv_geom += c["invalid_geom"]
        tot_err += c["sparrow_error"]
        validity_table[exp] = {
            "expected": exp_n,
            "present": c["present"],
            "missing": missing,
            "valid": c["valid"],
            "invalid_geom": c["invalid_geom"],
            "sparrow_error": c["sparrow_error"],
            "total_bad": c["invalid_geom"] + c["sparrow_error"],
            "valid_pct": (100.0 * c["valid"] / c["present"]) if c["present"] else 0.0,
        }
    validity_table["TOTAL"] = {
        "expected": tot_expected,
        "present": tot_present,
        "missing": max(0, tot_expected - tot_present),
        "valid": tot_valid,
        "invalid_geom": tot_inv_geom,
        "sparrow_error": tot_err,
        "total_bad": tot_inv_geom + tot_err,
        "valid_pct": (100.0 * tot_valid / tot_present) if tot_present else 0.0,
    }

    return {
        "n_cases_seen": len(all_cases),
        "expected_cases": expected_cases,
        "e1_table": e1_table,
        "e1_deltas": e1_deltas,
        "seed_noise": seed_noise,
        "e2": e2_summary,
        "validity": validity_table,
    }


def _fmt_pct(val: float, signed: bool = False) -> str:
    if not np.isfinite(val):
        return "N/A"
    return f"{val * 100.0:+.4f} pp" if signed else f"{val * 100.0:.4f}%"


def _fmt_num(val: float, signed: bool = False) -> str:
    if not np.isfinite(val):
        return "N/A"
    return f"{val:+.6f}" if signed else f"{val:.6f}"


def render_markdown(summary: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Microbench Summary (E1, E2)")
    lines.append("")
    lines.append(
        f"Cases observed: {summary['n_cases_seen']} / {summary['expected_cases']} | "
        f"Bootstrap: {BOOTSTRAP_ITERS:,} resamples, seed {BOOTSTRAP_SEED} (paired by case)."
    )
    lines.append("")

    # Section 1
    lines.append("## 1. E1: Mật độ khối trung bình theo k")
    lines.append("")
    lines.append("| Cấu hình | k | Số lượt hợp lệ | Mật độ trung bình | Độ lệch chuẩn |")
    lines.append("|---|---:|---:|---:|---:|")
    for exp in ("E1-fixed", "E1-scaled"):
        for k in K_VALUES:
            s = summary["e1_table"][exp][k]
            lines.append(
                f"| {exp} | {k} | {s['n_valid']} | {_fmt_num(s['mean'])} ({_fmt_pct(s['mean'])}) | {_fmt_num(s['std'])} |"
            )
    lines.append("")

    # Section 2
    lines.append("## 2. E1: Chênh mật độ d(8) − max(d(1), d(2), d(4)) theo từng ca")
    lines.append("")
    lines.append("| Cấu hình | Số ca | Trung bình Δ | Trung vị Δ | CI 95% bootstrap (10.000, seed 0) | Ca > 0 / Ca < 0 |")
    lines.append("|---|---:|---:|---:|---|---:|")
    for exp in ("E1-fixed", "E1-scaled"):
        d = summary["e1_deltas"][exp]
        lines.append(
            f"| {exp} | {d['n']} | {_fmt_num(d['mean'], signed=True)} ({_fmt_pct(d['mean'], signed=True)}) | "
            f"{_fmt_num(d['median'], signed=True)} | [{_fmt_num(d['ci_low'], signed=True)}, {_fmt_num(d['ci_high'], signed=True)}] "
            f"([{_fmt_pct(d['ci_low'], signed=True)}, {_fmt_pct(d['ci_high'], signed=True)}]) | {d['n_pos']} / {d['n_neg']} |"
        )
    lines.append("")

    # Section 3
    lines.append("## 3. Nhiễu theo seed: trung bình |d(seed1) − d(seed2)|")
    lines.append("")
    lines.append("| Phạm vi | Số cặp hợp lệ | Trung bình |d(s1)−d(s2)| | Trung vị |")
    lines.append("|---|---:|---:|---:|")
    ov = summary["seed_noise"]["overall"]
    lines.append(
        f"| Toàn bộ | {ov['n_pairs']} | {_fmt_num(ov['mean'])} ({_fmt_pct(ov['mean'])}) | {_fmt_num(ov['median'])} |"
    )
    for exp in EXPS:
        s = summary["seed_noise"]["by_exp"][exp]
        lines.append(
            f"| {exp} | {s['n_pairs']} | {_fmt_num(s['mean'])} ({_fmt_pct(s['mean'])}) | {_fmt_num(s['median'])} |"
        )
    lines.append("")
    lines.append("| Cấu hình & k | Số cặp | Trung bình |d(s1)−d(s2)| |")
    lines.append("|---|---:|---:|")
    for key, s in summary["seed_noise"]["by_exp_k"].items():
        lines.append(f"| {key} | {s['n_pairs']} | {_fmt_num(s['mean'])} ({_fmt_pct(s['mean'])}) |")
    lines.append("")

    # Section 4
    lines.append("## 4. E2: Chênh mật độ d(pair) − d(base) theo từng ca (k = 4, T = 30 s)")
    lines.append("")
    e2 = summary["e2"]
    lines.append("| Số ca | d(base) TB | d(pair) TB | Trung bình Δ | Trung vị Δ | CI 95% bootstrap (10.000, seed 0) | Ca > 0 / Ca < 0 |")
    lines.append("|---:|---:|---:|---:|---:|---|---:|")
    lines.append(
        f"| {e2['n']} | {_fmt_num(e2['mean_base'])} ({_fmt_pct(e2['mean_base'])}) | "
        f"{_fmt_num(e2['mean_pair'])} ({_fmt_pct(e2['mean_pair'])}) | "
        f"{_fmt_num(e2['mean'], signed=True)} ({_fmt_pct(e2['mean'], signed=True)}) | "
        f"{_fmt_num(e2['median'], signed=True)} | "
        f"[{_fmt_num(e2['ci_low'], signed=True)}, {_fmt_num(e2['ci_high'], signed=True)}] "
        f"([{_fmt_pct(e2['ci_low'], signed=True)}, {_fmt_pct(e2['ci_high'], signed=True)}]) | "
        f"{e2['n_pos']} / {e2['n_neg']} |"
    )
    lines.append("")

    # Section 5
    lines.append("## 5. Số lượt hợp lệ, không hợp lệ và lỗi theo từng cấu hình")
    lines.append("")
    lines.append("| Cấu hình | Kỳ vọng | Có trong rows | Thiếu | Hợp lệ | Không hợp lệ (hình học) | Lỗi Sparrow (exit ≠ 0) | Tỷ lệ hợp lệ |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for key in (*EXPS, "TOTAL"):
        v = summary["validity"][key]
        lines.append(
            f"| {key} | {v['expected']} | {v['present']} | {v['missing']} | {v['valid']} | "
            f"{v['invalid_geom']} | {v['sparrow_error']} | {v['valid_pct']:.2f}% |"
        )
    lines.append("")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", required=True, help="Path to results/microbench/rows.jsonl")
    parser.add_argument("--out", required=True, help="Path to write SUMMARY.md")
    parser.add_argument("--cases-file", default=None, help="Optional CASES.txt to determine expected case count")
    args = parser.parse_args()

    expected_cases = 40
    if args.cases_file:
        expected_cases = len(
            [line.strip() for line in Path(args.cases_file).read_text(encoding="utf-8").splitlines() if line.strip()]
        )

    rows = load_rows(Path(args.rows))
    summary = compute_summary(rows, expected_cases=expected_cases)
    md = render_markdown(summary)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
