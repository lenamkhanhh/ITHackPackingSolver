"""Diverse cutting-plan strategies, limit proposals, feedback re-planning (owner: SA-2). SCAFFOLD STUB."""
from __future__ import annotations

from typing import Mapping

from ..schema import Instance, Limits
from .column_gen import Column
from .milp_planner import CutPlan
from .surrogate import Surrogate

STRATEGY_NAMES = ("min_markers", "max_synergy_long", "high_eff_ratio", "balanced_factory", "single_size_baseline")


def propose_limits(instance: Instance, user: Limits, mode: str) -> tuple[Limits, dict[str, str]]:
    """Proposed values for the limits the user left empty (+ a short reason per value). User values are kept."""
    raise NotImplementedError


def build_plans(instance: Instance, limits: Limits, surrogate: Surrogate,
                strategies: tuple[str, ...] = STRATEGY_NAMES) -> list[CutPlan]:
    """One feasible exact plan per strategy (>= 3 distinct plans for every dataset)."""
    raise NotImplementedError


def replan_with_real(instance: Instance, strategy: str, columns: list[Column], limits: Limits,
                     real_lengths: Mapping[tuple, float]) -> CutPlan | None:
    """Re-solve one strategy with the real nested lengths (columns longer than max_table_len dropped)."""
    raise NotImplementedError


def suggest_ratio(instance: Instance, limits: Limits, surrogate: Surrogate) -> dict[str, int]:
    """Statement 1.3 'phần mềm gợi ý': sets per size for one marker."""
    raise NotImplementedError
