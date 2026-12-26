"""Residual pairs and 2-for-2 exchanges: proposals of marker ratios that complete an order exactly (owner: W1-B).

Ported from the plan level of BOLT 2.6 (`bolt_final_26/hybrid.py`: residual_pairs, exchange_targets).
Everything works on integer vectors over the sizes of the order (same order as `Instance.sizes()`).

Residual pair. For a marker ratio `a` run on `k` plies the rest of the order is R = D - k a. When R = g u with an
integer g and a ratio u of few sets, the order is covered exactly by `a` x k and `u` x g (or `q u` x g/q for q | g).
The signal is structural: gcd(R) is large enough that u fits in the sets per marker. A generic remainder has gcd 1, then u
has as many sets as R and no pair exists. The remainder is small when D and a obey the same linear relation w . x = 0
(for instance D_S = D_M and a_S = a_M, w = (1, -1, 0, 0)): then w . R = 0 for every k, R stays in a subspace of the
sizes, and gcd(R) often exceeds 1. No check of w is needed: the gcd of the remainder tests the consequence directly.
The bolt_final_26 code has no explicit w . a = 0 test either; it takes the gcd of R.

2-for-2 exchange. Two markers a, b of a plan on h common plies may be replaced by c, d with c + d = a + b: the same
sets per size on the same plies. It saves h (L_a + L_b - L_c - L_d); the interesting c, d are the ones not nested yet.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import reduce
from itertools import combinations_with_replacement
from math import gcd
from typing import Callable, Iterable, Mapping, Sequence

Vec = tuple[int, ...]
MAX_TRIALS = 512                  # plies tried per main ratio; an order with more plies is sampled


@dataclass(frozen=True)
class Pair:
    """k plies of `a` and h plies of `b` cover the order exactly: k a + h b = D."""

    a: Vec
    k: int
    b: Vec
    h: int


def _trials(kmax: int) -> Iterable[int]:
    if kmax <= MAX_TRIALS:
        return range(kmax, 0, -1)
    near = set(range(max(1, kmax - 50), kmax + 1))
    near |= {max(1, kmax * i // 120) for i in range(1, 121)}
    return sorted(near, reverse=True)


def residual_pairs(D: Sequence[int], mains: Iterable[Vec], max_sets: int) -> list[Pair]:
    """Every exact pair (a, k, b, h) with a in `mains`, a != b, 1 <= sum(b) <= max_sets and k a + h b = D.

    Pure function of the order: deterministic, no measured length. Ranking is left to the caller."""
    D = tuple(int(x) for x in D)
    out: dict[tuple, Pair] = {}
    for a in dict.fromkeys(tuple(int(x) for x in m) for m in mains):
        if len(a) != len(D) or not any(a):
            continue
        kmax = min(d // x for d, x in zip(D, a) if x)
        for k in _trials(kmax):
            R = tuple(d - k * x for d, x in zip(D, a))
            g = reduce(gcd, R)
            if g == 0:
                continue
            base = tuple(r // g for r in R)
            n = sum(base)
            for q in range(1, min(g, max_sets // n) + 1):
                if g % q:
                    continue
                b = tuple(q * x for x in base)
                if b != a:
                    out[(a, k, b)] = Pair(a, k, b, g // q)
    return list(out.values())


@dataclass(frozen=True)
class Exchange:
    """h plies of a + b become h plies of c + d."""

    a: Vec
    b: Vec
    c: Vec
    d: Vec
    plies: int
    gain: float                   # predicted saving, mm of fabric


def exchange_targets(plan: Mapping[Vec, int], measured: Mapping[Vec, float], potential: Callable[[Vec], float],
                     allowed: Callable[[Vec], bool], budget: int) -> list[Exchange]:
    """The best `budget` exchanges a + b -> c + d of a plan (ratio -> plies) with c measured and d free to nest.

    gain = plies (L_a + L_b - L_c - potential(d)); only positive predicted gains are returned, best first. Plies of
    an exchange: min(plies_a, plies_b), and plies_a // 2 when a == b."""
    best: dict[Vec, Exchange] = {}
    for a, b in combinations_with_replacement(sorted(plan), 2):
        if a not in measured or b not in measured:
            continue
        h = plan[a] // 2 if a == b else min(plan[a], plan[b])
        if h < 1:
            continue
        for c, Lc in measured.items():
            if c == a or c == b:
                continue
            d = tuple(x + y - z for x, y, z in zip(a, b, c))
            if min(d) < 0 or not any(d) or d in measured or d == c or not allowed(d):
                continue
            gain = h * (measured[a] + measured[b] - Lc - potential(d))
            if gain > 0 and (d not in best or gain > best[d].gain):
                best[d] = Exchange(a, b, c, d, h, gain)
    return sorted(best.values(), key=lambda e: (-e.gain, e.d))[:max(0, budget)]
