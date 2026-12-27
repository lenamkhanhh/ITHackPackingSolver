"""bundle_one_way exact split on top of spyrrow (owner: SA-3).

For c_s sets of size s, k_s sets are fixed at 0 degrees (spyrrow item "id#s@0", allowed [0]) and c_s - k_s at
180 degrees ("id#s@180", allowed [180]); after nesting, the copies of each orientation are grouped back into
complete sets, so every (marker_id, set_id) has one angle. Default k_s = floor(c_s / 2); `phase_variants` gives
other splits (odd sizes alternating floor / ceil, all-0, ...).

Everything here is pure (no spyrrow, no geometry).
"""
from __future__ import annotations

from itertools import product
import math
from typing import Mapping

from ..schema import size_sort_key

BALANCE_SLACK = 0.1        # part of the marker's area
MAX_SPLITS = 20_000        # markers with more splits than this (15 sizes, or dozens of sets) are not searched through


def _sizes(ratio: Mapping[str, int]) -> list[str]:
    return sorted((s for s, c in ratio.items() if int(c) > 0), key=size_sort_key)


def default_k(ratio: Mapping[str, int]) -> dict[str, int]:
    """Sets at 0 degrees per size: floor(c_s / 2) (the rest, ceil(c_s / 2), go to 180)."""
    return {s: int(ratio[s]) // 2 for s in _sizes(ratio)}


def normalize_k(ratio: Mapping[str, int], k: Mapping[str, int] | None) -> dict[str, int]:
    """Validate a split: one k_s with 0 <= k_s <= c_s for every size of the ratio; missing sizes get the default."""
    base = default_k(ratio)
    if k is None:
        return base
    out = {}
    for s in _sizes(ratio):
        v = int(k[s]) if s in k else base[s]
        if not 0 <= v <= int(ratio[s]):
            raise ValueError(f"bundle_k[{s!r}] = {v} outside 0..{int(ratio[s])}")
        out[s] = v
    return out


def split_counts(ratio: Mapping[str, int], k: Mapping[str, int] | None = None) -> dict[str, tuple[int, int]]:
    """{size: (sets at 0 degrees, sets at 180 degrees)}; the two numbers add up to c_s."""
    kk = normalize_k(ratio, k)
    return {s: (kk[s], int(ratio[s]) - kk[s]) for s in kk}


def set_angles(ratio: Mapping[str, int], k: Mapping[str, int] | None = None) -> dict[str, list[int]]:
    """{size: [angle of set 0, angle of set 1, ...]}: the first k_s sets at 0, the others at 180."""
    return {s: [0] * a + [180] * b for s, (a, b) in split_counts(ratio, k).items()}


def k_key(k: Mapping[str, int] | None) -> tuple | None:
    """Hashable canonical form of a split (None stays None)."""
    return None if k is None else tuple(sorted((s, int(v)) for s, v in k.items()))


def phase_variants(ratio: Mapping[str, int], n: int = 4) -> list[dict[str, int]]:
    """Up to `n` distinct splits, the engine default first.

    Order: default (floor everywhere), odd sizes alternating ceil / floor / ... (starting with ceil), the same
    starting with floor, all ceil, all at 0, all at 180, thirds. Splits that coincide (for instance when every
    c_s is even) are dropped.
    """
    sizes = _sizes(ratio)
    c = {s: int(ratio[s]) for s in sizes}
    floor = {s: c[s] // 2 for s in sizes}
    ceil = {s: (c[s] + 1) // 2 for s in sizes}
    odd = [s for s in sizes if c[s] % 2]

    def alternating(first_ceil: bool) -> dict[str, int]:
        out = dict(floor)
        for i, s in enumerate(odd):
            out[s] = ceil[s] if (i % 2 == 0) == first_ceil else floor[s]
        return out

    cands = [
        floor,
        alternating(True),
        alternating(False),
        ceil,
        dict(c),                                         # every set at 0
        {s: 0 for s in sizes},                           # every set at 180
        {s: c[s] // 3 for s in sizes},
        {s: (2 * c[s] + 2) // 3 for s in sizes},
    ]
    out: list[dict[str, int]] = []
    seen = set()
    for v in cands:
        key = k_key(v)
        if key in seen:
            continue
        seen.add(key)
        out.append(dict(v))
        if len(out) >= n:
            break
    return out


def balanced_splits(ratio: Mapping[str, int], area: Mapping[str, float], n: int) -> list[dict[str, int]]:
    """Up to `n` splits whose two directions carry about the same pattern area, the most even one first.

    `area`: pattern area of one set per size. A split and its complement are one marker turned by 180 degrees, so only
    one of them is listed. Listed are the splits at most BALANCE_SLACK less even than the best."""
    sizes = _sizes(ratio)
    c = [int(ratio[s]) for s in sizes]
    if math.prod(m + 1 for m in c) > MAX_SPLITS:
        return [k for k in phase_variants(ratio, 8) if any(k.values()) and k != dict(zip(sizes, c))][:n]
    a = [float(area[s]) for s in sizes]
    total = sum(x * y for x, y in zip(a, c))
    found = []
    for k in product(*(range(m + 1) for m in c)):
        if k <= tuple(m - v for m, v in zip(c, k)):
            uneven = abs(2.0 * sum(x * v for x, v in zip(a, k)) / total - 1.0)
            found.append((round(uneven, 9), k))
    found.sort()
    return [dict(zip(sizes, k)) for uneven, k in found[:n] if uneven <= found[0][0] + BALANCE_SLACK]


def mixed_splits(ratio: Mapping[str, int], area: Mapping[str, float]) -> list[dict[str, int]]:
    """The three most even splits and the engine default (2 of 6 sets against 4 for 2/2/1/1), unless that puts every set
    the same way. Khanh's proposal, see docs/lab/mixed_directions.md."""
    out = balanced_splits(ratio, area, 3)
    k = default_k(ratio)
    turned = {s: int(ratio[s]) - v for s, v in k.items()}
    if any(k.values()) and any(turned.values()) and k not in out and turned not in out:
        out.append(k)
    return out
