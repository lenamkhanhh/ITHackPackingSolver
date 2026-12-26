"""GCD-aware marker ratio (column) generation (owner: SA-2). SCAFFOLD STUB: keep the names and signatures."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..schema import Instance, Limits
from .surrogate import Surrogate


@dataclass
class Column:
    """A candidate marker: sets per size. est_len / est_eff from the surrogate; real_len once nested."""

    ratio: dict[str, int]
    key: tuple
    n_sets: int
    area: float                 # piece area of one marker, mm^2
    est_len: float              # mm
    est_eff: float              # 0..1
    real_len: float | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def length(self) -> float:
        """Real length when known, else the estimate (mm)."""
        return self.real_len if self.real_len is not None else self.est_len


def generate_columns(instance: Instance, limits: Limits, surrogate: Surrogate, *, max_sets_cap: int | None = None,
                     single_size_only: bool = False, max_columns: int = 5000) -> list[Column]:
    """Every useful ratio with 1 <= n_sets <= max_sets (limits or cap) and est_len <= max_table_len (if set)."""
    raise NotImplementedError
