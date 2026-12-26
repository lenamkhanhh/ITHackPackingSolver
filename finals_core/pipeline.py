"""End-to-end solver (owner: SA-5). SCAFFOLD STUB: keep the names and signatures.

    python -m finals_core.pipeline INPUT.json --mode free_180 --profile demo_fast --out OUT.json --report REPORT.json
        [--max-plies N] [--max-sets N] [--max-table-len MM] [--seed S] [--time-budget S]

OUT.json is exactly the statement's output (2 root keys); REPORT.json has the 8 KPIs, every plan (>= 3), the
proposed / effective limits, timings and the transparency metadata.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .schema import Instance, Limits, Marker, Solution

PROFILES: dict[str, dict[str, Any]] = {
    "demo_fast": {"time_budget_s": 20.0},
    "deep": {"time_budget_s": 90.0},
}


@dataclass
class PlanResult:
    strategy: str
    solution: Solution
    metrics: dict[str, Any]          # finals_core.checker.compute_metrics
    efficiency_pct: float
    valid: bool                      # strict checker
    check: dict[str, Any] = field(default_factory=dict)


@dataclass
class SolveResult:
    best: PlanResult
    plans: list[PlanResult]          # every feasible plan found (>= 3 when the data allows)
    proposed_limits: Limits
    effective_limits: Limits
    timings: dict[str, float]
    transparency: dict[str, Any]
    engine: dict[str, Any]


def solve_order(instance: Instance, mode: str, limits: Limits | None = None, *, profile: str = "demo_fast",
                seed: int = 0, custom_piece_angles: dict[str, int] | None = None, time_budget_s: float | None = None,
                progress: Callable[[dict[str, Any]], None] | None = None,
                options: dict[str, Any] | None = None) -> SolveResult:
    """Full cutting plan for one order. Always returns a strictly valid best plan (fallback when needed).

    `options` (ablation / benchmark knobs, all optional): sep_mm (float, default 0.02), workers (int, default
    os.cpu_count()), strategies (list of cop.STRATEGY_NAMES), feedback (bool, default True: re-MILP with real
    lengths), bundle_split ("balanced" | "phase", default "phase"), slp (bool, default True: SLP finisher),
    single_size_only (bool), max_sets_cap (int), log_path (str: JSONL events).
    """
    raise NotImplementedError


def nest_single_marker(instance: Instance, ratio: dict[str, int] | None, mode: str, limits: Limits | None = None, *,
                       time_s: float = 15.0, seed: int = 0,
                       custom_piece_angles: dict[str, int] | None = None) -> tuple[Marker, dict[str, Any]]:
    """Statement 1.3: nest one marker for a user ratio (or a suggested one when ratio is None); returns the marker
    and {length_m, efficiency_pct, ratio, suggested}."""
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
