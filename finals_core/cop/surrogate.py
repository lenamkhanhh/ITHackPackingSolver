"""Surrogate marker length / efficiency model (owner: SA-2). SCAFFOLD STUB: keep the names and signatures."""
from __future__ import annotations

from typing import Mapping

from ..schema import Instance, ratio_key


class Surrogate:
    """Estimates the nested length of a marker ratio before nesting; learns from real nests.

    est_len(ratio) = instance.ratio_area(ratio) / (W * est_eff(ratio)). After observe(ratio, length) the estimate of
    that exact ratio is the real length, and the model of the others is refitted (n_sets, size mix, mode).
    """

    def __init__(self, instance: Instance, mode: str, base_eff: float | None = None):
        self.instance = instance
        self.mode = mode
        self.base_eff = base_eff
        self.real: dict[tuple, float] = {}

    def est_eff(self, ratio: Mapping[str, int]) -> float:
        raise NotImplementedError

    def est_len(self, ratio: Mapping[str, int]) -> float:
        raise NotImplementedError

    def observe(self, ratio: Mapping[str, int], length: float) -> None:
        self.real[ratio_key(ratio)] = float(length)
