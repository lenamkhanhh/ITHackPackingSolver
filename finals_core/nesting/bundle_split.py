"""bundle_one_way exact split on top of spyrrow (owner: SA-3).

For c_s sets of size s, k_s sets are fixed at 0 degrees (spyrrow item "id#s@0", allowed [0]) and c_s - k_s at
180 degrees ("id#s@180", allowed [180]); after nesting, the copies of each orientation are grouped back into
complete sets, so every (marker_id, set_id) has one angle. Default k_s = floor(c_s / 2); `phase_variants` gives
other splits (odd sizes alternating floor / ceil, all-0, ...).

Everything here is pure (no spyrrow, no geometry).
"""
from __future__ import annotations

from functools import lru_cache
from itertools import product
from typing import Mapping

from ..schema import size_sort_key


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


def complement_k(ratio: Mapping[str, int], k: Mapping[str, int] | None) -> dict[str, int]:
    """The split with every set turned: c_s - k_s for EVERY size at once.

    Turning the whole marker by 180 degrees maps a layout of split k onto a layout of the complement with the same
    length and the same strip width, so the two splits are one problem."""
    kk = normalize_k(ratio, k)
    return {s: int(ratio[s]) - kk[s] for s in kk}


def canonical_k(ratio: Mapping[str, int], k: Mapping[str, int] | None) -> tuple:
    """Hashable class of a split under the half turn: the smaller of k_key(k) and k_key(complement)."""
    kk = normalize_k(ratio, k)
    return min(k_key(kk), k_key(complement_k(ratio, kk)))


def _candidates(ratio: Mapping[str, int]) -> list[dict[str, int]]:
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

    return [
        floor,
        alternating(True),
        alternating(False),
        ceil,
        dict(c),                                         # every set at 0
        {s: 0 for s in sizes},                           # every set at 180
        {s: c[s] // 3 for s in sizes},
        {s: (2 * c[s] + 2) // 3 for s in sizes},
    ]


def phase_variants(ratio: Mapping[str, int], n: int = 4) -> list[dict[str, int]]:
    """Up to `n` distinct splits, the engine default first.

    Order: default (floor everywhere), odd sizes alternating ceil / floor / ... (starting with ceil), the same
    starting with floor, all ceil, all at 0, all at 180, thirds. Splits that coincide (for instance when every
    c_s is even) are dropped. A split and its complement still count as two (see `symmetric_variants`).
    """
    cands = _candidates(ratio)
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


CATALOG_MAX = 40_000      # largest number of splits listed to fill the variants (prod of c_s + 1)


@lru_cache(maxsize=2048)
def _classes(counts: tuple) -> tuple:
    """Every split class (the smaller of k and its complement) of the counts, as tuples; () when too many."""
    total = 1
    for c in counts:
        total *= c + 1
    if total > CATALOG_MAX:
        return ()
    return tuple(sorted({min(k, tuple(c - x for c, x in zip(counts, k)))
                         for k in product(*(range(c + 1) for c in counts))}))


def symmetric_variants(ratio: Mapping[str, int], n: int = 4,
                       exclude: tuple[Mapping[str, int], ...] = ()) -> list[dict[str, int]]:
    """Up to `n` splits, no two of them the same problem (k and its complement c_s - k_s count as one).

    Starts from the `phase_variants` candidates in their order (default first, the all-0 split included when it is
    a new class) and drops each one whose class was taken; classes still missing are added greedily, the one farthest
    in Manhattan distance from every split taken and its complement (the same rule as docs/research/bolt-r4/orbits.py).
    Fewer than `n` come back only when the ratio has fewer classes. `exclude` lists splits whose class is not wanted
    (for instance all-0 when a one_way nest already covers it).
    """
    sizes = _sizes(ratio)
    out: list[dict[str, int]] = []
    seen: set[tuple] = {canonical_k(ratio, x) for x in exclude}
    for v in _candidates(ratio):
        cls = canonical_k(ratio, v)
        if cls in seen:
            continue
        seen.add(cls)
        out.append(dict(v))
        if len(out) >= n:
            return out
    counts = tuple(int(ratio[s]) for s in sizes)
    pool = [k for k in _classes(counts) if canonical_k(ratio, dict(zip(sizes, k))) not in seen]

    def far(k: tuple) -> int:
        return min((sum(abs(a - b) for a, b in zip(k, t)) for have in out
                    for t in (tuple(have[s] for s in sizes), tuple(int(ratio[s]) - have[s] for s in sizes))), default=0)

    while pool and len(out) < n:
        best = max(pool, key=lambda k: (far(k), k))
        pool.remove(best)
        out.append(dict(zip(sizes, best)))
    return out



