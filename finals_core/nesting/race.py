"""Multi-seed / multi-variant racing of one marker (round 2; owner: R2-C). STUB: keep names and signatures.

The heavyweight polish (finals_core/polish.py) re-nests the 1-2 markers that carry most of the fabric with a
large budget and races independent branches in parallel, keeping the shortest layout that is strictly valid in
the TARGET mode (a bundle_one_way layout is valid in free_180 when no custom angle forbids it).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from ..schema import DEFAULT_SEP_MM, Instance
from .spyrrow_engine import NestCache, NestResult


@dataclass
class RaceBranch:
    label: str                                   # e.g. "seed+0", "seed+17", "bundle:floor", "bundle:alt0", "bundle:all0"
    mode: str                                    # nest mode used by this branch (one_way | bundle_one_way | free_180)
    seed: int
    bundle_k: dict[str, int] | None = None       # bundle_one_way: sets at 0 degrees per size
    spyrrow_kwargs: dict[str, Any] | None = None


@dataclass
class RaceOutcome:
    best: NestResult | None                      # shortest strict-valid layout in the target mode (incumbent included)
    improved: bool                               # True when best is a new layout shorter than the incumbent
    branches: list[dict[str, Any]] = field(default_factory=list)  # label, mode, seed, length, valid, time_s, error


def race_variants(instance: Instance, ratio: Mapping[str, int], target_mode: str, *, seed: int = 0, n: int = 3,
                  deep: bool = False, custom_piece_angles: Mapping[str, int] | None = None) -> list[RaceBranch]:
    """Branches to race for one marker.
    one_way: seeds (seed, seed + 17, seed + 37).
    bundle_one_way: bundle_split phase variants (floor / default, alternating True, alternating False), plus all-0
      when deep or n_sets <= 6.
    free_180: 2 free_180 seeds + 1 bundle_one_way branch (alternating); the bundle branch is skipped when
      custom_piece_angles is given (a per-set angle could break a fixed piece angle)."""
    raise NotImplementedError


def race_nests(instance: Instance, ratio: Mapping[str, int], target_mode: str, branches: list[RaceBranch], *,
               time_s: float, deadline: float, total_workers: int, max_conc: int = 3,
               sep_mm: float = DEFAULT_SEP_MM, max_len: float | None = None,
               custom_piece_angles: Mapping[str, int] | None = None, incumbent: NestResult | None = None,
               cache: NestCache | None = None) -> RaceOutcome:
    """Run the branches in parallel threads: conc = max(1, min(max_conc, total_workers // 4, len(branches))),
    spyrrow workers per branch = max(1, total_workers // conc), so threads never exceed total_workers.
    Each branch gets min(time_s, deadline - now - margin) whole seconds (skipped when < 1 s); `deadline` is an
    absolute time.monotonic() value shared by every branch. Each result is checked with the strict checker in
    `target_mode` (custom angles, max_len) before it can win. Never raises: branch errors are recorded. Returns the
    incumbent when nothing is shorter and valid. Results go to `cache` (NestCache keeps the shorter)."""
    raise NotImplementedError
