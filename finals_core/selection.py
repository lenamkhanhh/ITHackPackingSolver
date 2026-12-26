"""Final plan selection and no-solution classification (round 2; owner: R2-F). STUB: keep names and signatures."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .checker import CheckReport
from .schema import Instance, Limits, Solution

TIE_MM = 10.0   # statement section 7: |dF| <= 10 mm is a tie


@dataclass
class Ranked:
    label: str
    solution: Solution
    fabric_mm: float            # real total fabric sum_m H_m * L_m
    n_spreads: int
    n_markers: int
    report: CheckReport | None  # full strict check (None = not checked)

    @property
    def valid(self) -> bool:
        return self.report is not None and self.report.ok


@dataclass
class SelectionResult:
    best: Ranked | None
    ranked: list[Ranked] = field(default_factory=list)   # valid first, by real fabric
    n_checked: int = 0
    n_valid: int = 0
    n_distinct: int = 0


def plan_fabric_mm(solution: Solution) -> float:
    """sum_m plies_m * length_m (mm) of a solution."""
    raise NotImplementedError


def plan_signature(solution: Solution) -> tuple:
    """Distinctness key: sorted (ratio_key, plies, round(length, 1)) of the markers."""
    raise NotImplementedError


def select_best(instance: Instance, candidates: list[tuple[str, Solution]], mode: str, limits: Limits | None,
                custom_piece_angles: Mapping[str, int] | None = None, *, min_checked: int = 3,
                time_left_s: float | None = None) -> SelectionResult:
    """Full strict check (checker.check_solution) of the candidates, cheapest real fabric first, at least
    `min_checked` DISTINCT ones (more while time_left_s allows). Rank valid ones by real fabric; a tie
    (|dF| <= TIE_MM) goes to fewer spreads, then fewer markers. Marker penalties of the planner never enter the
    final choice. best = None when no candidate is valid."""
    raise NotImplementedError


def classify_no_solution(instance: Instance, limits: Limits | None, mode: str,
                         custom_piece_angles: Mapping[str, int] | None = None, *,
                         timed_out: bool = False) -> tuple[str, str]:
    """("INFEASIBLE", reason) when provably impossible (a piece taller than W in every allowed angle, a piece longer
    than max_table_len in every allowed angle, max_sets < 1, max_plies < 1, an ordered size without pieces, ...),
    else ("UNKNOWN", reason) (search failed or time ran out). Reasons in Vietnamese for the UI."""
    raise NotImplementedError
