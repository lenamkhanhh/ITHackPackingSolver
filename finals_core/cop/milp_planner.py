"""Exact cutting-plan MILP with HiGHS (scipy.optimize.milp) (owner: SA-2). SCAFFOLD STUB: keep names/signatures."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..schema import Instance, Limits
from .column_gen import Column


@dataclass
class PlanMarker:
    ratio: dict[str, int]
    plies: int                  # H_m = sum(spreads)
    spreads: list[int]          # each <= max_plies
    est_len: float              # mm (real length when the column was nested)
    column: Column | None = None


@dataclass
class CutPlan:
    """sum_m plies_m * ratio_m[s] == order[s] for every size (exact)."""

    strategy: str
    markers: list[PlanMarker]
    est_fabric_mm: float        # sum plies * est_len
    est_eff: float              # order_area / (W * est_fabric_mm)
    feasible: bool = True
    notes: dict[str, Any] = field(default_factory=dict)

    @property
    def n_spreads(self) -> int:
        return sum(len(m.spreads) for m in self.markers)


def split_spreads(H: int, max_plies: int | None) -> list[int]:
    """Split H plies into the fewest spreads <= max_plies, balanced (e.g. 130, 50 -> [44, 43, 43])."""
    raise NotImplementedError


def solve_cop_milp(instance: Instance, columns: list[Column], limits: Limits, *, marker_cost_mm: float = 0.0,
                   max_markers: int | None = None, time_limit_s: float = 2.0, strategy: str = "milp") -> CutPlan | None:
    """min sum_m H_m * L_m + marker_cost_mm * y_m  s.t.  sum_m H_m c_ms = D_s (exact), H_m <= U * y_m, integers."""
    raise NotImplementedError
