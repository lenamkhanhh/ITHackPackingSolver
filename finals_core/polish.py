"""Heavyweight polish of the leading plan (round 2; owner: R2-E). STUB: keep names and signatures.

Phase 3 of solve_order: the 1-2 markers that carry most of the fabric (plies * length) of the leading plan are
re-nested with a large share of the budget by racing branches (nesting.race), never losing the incumbent layout.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .nesting.spyrrow_engine import NestCache, NestResult
from .schema import DEFAULT_SEP_MM, Instance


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
    plies * length, plus the second one when its share of the plan's fabric is >= second_min_share."""
    raise NotImplementedError


def polish_plan(instance: Instance, targets: list[PolishTarget], target_mode: str, *, deadline: float,
                time_budget_s: float, total_workers: int, seed: int = 0, deep: bool = False,
                sep_mm: float = DEFAULT_SEP_MM, max_len: float | None = None,
                custom_piece_angles: Mapping[str, int] | None = None, cache: NestCache | None = None) -> PolishResult:
    """Split time_budget_s between the targets proportionally to weight (one target gets all), race
    nesting.race.race_variants(...) branches with nesting.race.race_nests(...), all under the shared absolute
    `deadline` (time.monotonic()). Keeps the incumbent unless a strictly shorter strict-valid layout is found.
    Never raises."""
    raise NotImplementedError
