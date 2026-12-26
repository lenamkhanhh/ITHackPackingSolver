"""Heavyweight polish of the leading plan (round 2; owner: R2-E).

Phase 3 of solve_order: the 1-2 markers that carry most of the fabric (plies * length) of the leading plan are
re-nested with a large share of the budget by racing branches (nesting.race), never losing the incumbent layout.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Mapping

from .nesting import race as _race
from .nesting.spyrrow_engine import NestCache, NestResult
from .schema import DEFAULT_SEP_MM, Instance, ratio_key


@dataclass
class PolishTarget:
    key: tuple                  # schema.ratio_key(ratio)
    ratio: dict[str, int]
    plies: int                  # H_m of this marker in the leading plan
    incumbent: NestResult       # best valid layout so far (scout); polish never returns anything worse
    weight: float               # plies * incumbent.length (fabric share)


@dataclass
class PolishResult:
    best: dict[tuple, NestResult]                 # key -> best valid layout (incumbent when not improved)
    gains_mm: dict[tuple, float]                  # key -> incumbent.length - best.length (>= 0)
    log: list[dict[str, Any]] = field(default_factory=list)  # per target: time, branches (RaceOutcome.branches)


def select_polish_targets(plan_markers: list[tuple[dict[str, int], int, NestResult]], *, max_targets: int = 2,
                          second_min_share: float = 0.15) -> list[PolishTarget]:
    """plan_markers: (ratio, plies, incumbent layout) of the leading plan. Returns the heaviest marker by
    plies * length, plus the second one when its share of the plan's fabric is >= second_min_share.

    Targets come back heaviest first (ties keep the plan order). The share is weight / total weight of every
    marker of the plan. With max_targets > 2 each further marker needs the same minimum share. A ratio listed
    twice is merged (plies added, shorter incumbent kept). Markers without plies or length are ignored."""
    merged: dict[tuple, list] = {}
    for ratio, plies, inc in plan_markers:
        key = ratio_key(ratio)
        plies = int(plies)
        if plies <= 0 or inc is None or not math.isfinite(inc.length) or inc.length <= 0:
            continue
        if key in merged:
            slot = merged[key]
            slot[1] += plies
            if inc.length < slot[2].length:
                slot[2] = inc
        else:
            merged[key] = [dict(ratio), plies, inc]
    rows = [PolishTarget(key, r, p, inc, p * inc.length) for key, (r, p, inc) in merged.items()]
    total = sum(t.weight for t in rows)
    if total <= 0 or max_targets < 1:
        return []
    rows.sort(key=lambda t: -t.weight)  # sorted() is stable: ties keep plan order
    out = rows[:1]
    for t in rows[1:max_targets]:
        if t.weight / total >= second_min_share:
            out.append(t)
    return out


def polish_gain_estimate(targets: list[PolishTarget], gains: Mapping[tuple, float]) -> float:
    """Fabric mm saved by a polish = sum over targets of plies * gain (negative or missing gains count 0)."""
    return float(sum(t.plies * max(0.0, float(gains.get(t.key, 0.0))) for t in targets))


def _split_seconds(weights: list[float], total_s: int) -> list[int]:
    """Whole seconds proportional to weights (largest remainder, heaviest first on ties); sums to total_s."""
    s = sum(weights)
    if s <= 0 or total_s <= 0:
        return [0] * len(weights)
    exact = [total_s * w / s for w in weights]
    out = [int(math.floor(x)) for x in exact]
    left = total_s - sum(out)
    order = sorted(range(len(weights)), key=lambda i: (-(exact[i] - out[i]), i))
    for i in order[:left]:
        out[i] += 1
    return out


def _winner(outcome: Any, improved: bool) -> str:
    """Label of the branch that produced the new best ("incumbent" when nothing improved)."""
    if not improved:
        return "incumbent"
    best_len = outcome.best.length
    cands = [b for b in (outcome.branches or []) if b.get("valid") and b.get("length") is not None]
    hit = [b for b in cands if abs(float(b["length"]) - best_len) <= 1e-6]
    if hit:
        return str(hit[0].get("label", "?"))
    return "unknown"


def polish_plan(instance: Instance, targets: list[PolishTarget], target_mode: str, *, deadline: float,
                time_budget_s: float, total_workers: int, seed: int = 0, deep: bool = False,
                sep_mm: float = DEFAULT_SEP_MM, max_len: float | None = None,
                custom_piece_angles: Mapping[str, int] | None = None, cache: NestCache | None = None) -> PolishResult:
    """Split time_budget_s between the targets proportionally to weight (one target gets all), race
    nesting.race.race_variants(...) branches with nesting.race.race_nests(...), all under the shared absolute
    `deadline` (time.monotonic()). Keeps the incumbent unless a strictly shorter strict-valid layout is found.
    Never raises.

    Whole seconds: floor(min(time_budget_s, deadline - now)) is split by largest remainder; targets run one after
    the other, heaviest first, each clamped again to the time left before `deadline`. A target with < 1 s is
    skipped (incumbent kept, logged). The strict validity check is race_nests' job; polish only adopts an
    outcome that is finite, feasible (<= max_len), has placements and is strictly shorter."""
    best: dict[tuple, NestResult] = {t.key: t.incumbent for t in targets}
    gains: dict[tuple, float] = {t.key: 0.0 for t in targets}
    log: list[dict[str, Any]] = []
    result = PolishResult(best=best, gains_mm=gains, log=log)
    try:
        if not targets:
            return result
        workers = max(1, int(total_workers))
        total_s = int(math.floor(max(0.0, min(float(time_budget_s), deadline - time.monotonic()))))
        alloc = _split_seconds([t.weight for t in targets], total_s)
        for t, given in zip(targets, alloc):
            entry: dict[str, Any] = {
                "key": t.key, "ratio": dict(t.ratio), "plies": t.plies, "weight": t.weight,
                "incumbent_mm": t.incumbent.length, "time_alloc_s": given, "time_s": 0.0,
                "branches": [], "winner": "incumbent", "gain_mm": 0.0, "improved": False, "error": None}
            log.append(entry)
            t0 = time.monotonic()
            run_s = min(float(given), math.floor(deadline - t0))
            if run_s < 1:
                entry["error"] = "skipped: less than 1 s left"
                continue
            entry["time_given_s"] = run_s
            try:
                branches = _race.race_variants(instance, t.ratio, target_mode, seed=seed, deep=deep,
                                               custom_piece_angles=custom_piece_angles)
                out = _race.race_nests(instance, t.ratio, target_mode, branches, time_s=run_s, deadline=deadline,
                                       total_workers=workers, sep_mm=sep_mm, max_len=max_len,
                                       custom_piece_angles=custom_piece_angles, incumbent=t.incumbent,
                                       cache=cache)
                entry["branches"] = list(out.branches or [])
                cand = out.best
                if (cand is not None and cand.placements and math.isfinite(cand.length) and cand.length > 0
                        and cand.feasible and cand.length < t.incumbent.length):
                    best[t.key] = cand
                    gains[t.key] = t.incumbent.length - cand.length
                    entry["improved"] = True
                    entry["gain_mm"] = gains[t.key]
                    entry["winner"] = _winner(out, True)
            except Exception as exc:  # a failing target keeps its incumbent
                entry["error"] = f"{type(exc).__name__}: {exc}"
            entry["time_s"] = time.monotonic() - t0
    except Exception as exc:  # never raise: whatever is in `best` is still valid (incumbents or accepted wins)
        log.append({"error": f"{type(exc).__name__}: {exc}"})
    return result
