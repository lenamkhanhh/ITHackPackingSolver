"""bundle_one_way exact split on top of spyrrow (owner: SA-3). SCAFFOLD STUB: keep the names and signatures.

For c_s sets of size s, k_s sets are fixed at 0 degrees (spyrrow item "id#s@0", allowed [0]) and c_s - k_s at
180 degrees ("id#s@180", allowed [180]); after nesting, the copies of each orientation are grouped back into
complete sets, so every (marker_id, set_id) has one angle. Default k_s = floor(c_s / 2); `phase_variants` gives
other splits (odd sizes alternating floor / ceil, all-0, ...).
"""
from __future__ import annotations

from typing import Mapping


def default_k(ratio: Mapping[str, int]) -> dict[str, int]:
    raise NotImplementedError


def phase_variants(ratio: Mapping[str, int], n: int = 4) -> list[dict[str, int]]:
    raise NotImplementedError
