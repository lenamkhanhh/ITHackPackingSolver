"""spyrrow (sparrow / jagua-rs) marker nesting (owner: SA-3). SCAFFOLD STUB: keep the names and signatures.

Auto-detects the engine: PyPI spyrrow==0.10.0 by default; the patched build (has `set_tuning`, overrides such as
`pin_first_n`) when importable (env FINALS_SPYRROW_DIR may point at its folder, inserted first on sys.path).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from ..schema import DEFAULT_SEP_MM, Instance, Placement


class NestError(RuntimeError):
    """The engine could not produce a layout (the caller falls back to `fallback.shelf_nest`)."""


@dataclass
class NestRequest:
    ratio: dict[str, int]                          # sets per size on this marker
    mode: str                                      # one_way | bundle_one_way | free_180
    time_s: float                                  # wall budget for this nest
    seed: int = 0
    sep_mm: float = DEFAULT_SEP_MM                 # clearance between pieces (and from the fabric edges)
    workers: int = 2
    max_len: float | None = None                   # max_table_len; result.feasible = length <= max_len
    custom_piece_angles: dict[str, int] | None = None  # free_180 only: "piece_id" or "size:piece_id" -> 0 | 180
    bundle_k: dict[str, int] | None = None         # bundle_one_way: sets at 0 degrees per size (None = engine choice)
    warm_start: list[Placement] | None = None      # optional initial layout of the same pieces


@dataclass
class NestResult:
    ratio: dict[str, int]
    mode: str
    length: float                  # mm, max x (left edge at x = 0)
    efficiency: float              # 0..1 = ratio_area / (length * W)
    placements: list[Placement]    # marker_id = 0; set_id 1..n_sets, one size per set, complete sets
    feasible: bool                 # length <= max_len (True when no max_len)
    time_s: float
    engine: str                    # "spyrrow-pypi-0.10.0" | "spyrrow-patched" | "shelf-fallback" | ...
    meta: dict[str, Any] = field(default_factory=dict)


def engine_info() -> dict[str, Any]:
    """{"module": path, "version": str, "patched": bool, "set_tuning": bool, "pin_first_n": bool}."""
    raise NotImplementedError


def nest_marker(instance: Instance, req: NestRequest) -> NestResult:
    """Nest one marker. The returned placements must pass finals_core.checker in strict mode (as one marker)."""
    raise NotImplementedError


class NestCache:
    """Thread-safe cache shared by all strategies: key (ratio_key, mode, sep_mm, budget_bucket, angles, bundle_k).

    get_best(ratio, mode, ...) returns the shortest result already computed for that ratio (any budget >= asked).
    """

    def __init__(self) -> None:
        self._d: dict[tuple, NestResult] = {}

    def get(self, key: tuple) -> NestResult | None:
        raise NotImplementedError

    def put(self, key: tuple, result: NestResult) -> None:
        raise NotImplementedError

    def get_best(self, ratio: Mapping[str, int], mode: str, **kw: Any) -> NestResult | None:
        raise NotImplementedError
