"""Layouts of trouser legs built from columns, as a second source of big-piece layouts for `lns.nest_big_first`.

In a one_way marker every leg points the same way, so legs shifted along the fabric fit into each other's taper and a
stack of 3 to 6 of them fills the fabric width. The engine meets the good stacks by chance; here they are listed:

    all stacks that fit the width, each with the period at which it could repeat and the shift it needs
    -> a beam search picks stacks that together use every leg exactly once
    -> another one orders the stacks and drops their legs, one by one, against the front of what lies already

Only the order and the y of the legs come from the stacks; x is always "as far left as it goes", computed exactly from
the outlines, so the result cannot overlap.
"""
from __future__ import annotations

from itertools import permutations
import time

import numpy as np
from scipy.optimize import linprog

from ..schema import Instance, Placement, make_placement, normalize_left
from .fallback import check_one_marker, expand_sets

STEP_X = 4.0          # mm between the samples along the fabric when legs are stacked
PERIOD_STEP = 12.0    # mm between the periods tried
REACHES = (0.0, 48.0, 120.0, 280.0, 560.0)     # mm by which neighbours in a stack may be shifted along the fabric
REACH_COST = 0.3      # mm of marker per mm of shift: a shifted stack leaves ragged ends unless its neighbours match
STACK_GAP = 0.3       # mm, at least, between stacked legs: covers what lies between two samples
CLEARANCE = 0.05      # mm kept between legs and to the fabric edges, more than the engine needs to start from it
MAX_LEGS = 7          # per stack: slim waistbands would fit by the dozen, with too many vertical orders to try
MAX_STATES = 60_000   # partial stacks kept, so that many slim pieces cannot blow up the list
POOL = 1500           # stacks offered to the choice of stacks
NOISE = 0.01          # relative noise on the cost of a stack, for other choices in the next round
COVER_BEAM = 400      # partial choices kept
COVERS = 4            # choices joined per round
ORDERS = 60           # vertical orders tried per stack
BEAM = 40             # fronts kept while the stacks are joined


def _side(v: np.ndarray, at: np.ndarray, axis: int, far: bool) -> np.ndarray:
    """Far (or near) side of the outline `v` along `axis` on the lines other coordinate = `at`; -inf (inf) outside."""
    p, q = v, np.roll(v, -1, axis=0)
    a, b = p[:, 1 - axis], q[:, 1 - axis]
    t = (at[:, None] - a) / np.where(a == b, 1.0, b - a)
    hit = (a != b) & (t >= 0) & (t <= 1)
    c = p[:, axis] + t * (q[:, axis] - p[:, axis])
    return np.where(hit, c, -np.inf).max(1) if far else np.where(hit, c, np.inf).min(1)


def _slide(fixed: np.ndarray, moving: np.ndarray) -> float:
    """Smallest x shift that puts `moving` to the right of `fixed` with CLEARANCE, both at their own y."""
    best = -np.inf
    for dy in (-CLEARANCE, 0.0, CLEARANCE):
        m = moving + [0.0, dy]
        best = max(best, (fixed[:, 0] - _side(m, fixed[:, 1], 0, False)).max(),
                   (_side(fixed, m[:, 1], 0, True) - m[:, 0]).max())
    return best + CLEARANCE


class _Stacks:
    """Every set of legs that fits above each other, with the cheapest period and shift it needs."""

    def __init__(self, legs: list[np.ndarray], width: float, deadline: float):
        self.legs, self.width = legs, width
        self.long = np.array([v[:, 0].max() for v in legs])
        self.tall = np.array([v[:, 1].max() for v in legs])
        self.steps: dict[tuple[float, float], np.ndarray] = {}
        self.cost: dict[tuple[int, ...], float] = {}
        self.how: dict[tuple[int, ...], tuple[float, float]] = {}
        periods = np.arange(np.ceil(self.long.min() / STEP_X) * STEP_X, self.long.max() + PERIOD_STEP, PERIOD_STEP)
        for reach in REACHES:
            for p in periods:
                if time.perf_counter() > deadline:         # many patterns: go on with the stacks listed so far
                    break
                for key in self._fitting(float(p), reach):
                    cost = float(p) + REACH_COST * reach
                    if cost < self.cost.get(key, np.inf):
                        self.cost[key], self.how[key] = cost, (float(p), reach)
        for i in range(len(legs)):                         # alone is dear but always possible: the cover never fails
            self.cost.setdefault((i,), float(self.long[i]))
            self.how.setdefault((i,), (float(periods[-1]), 0.0))

    def rise(self, period: float, reach: float) -> np.ndarray:
        """[lower, upper] -> smallest whole y step between two legs shifted by at most `reach` on repeating fabric."""
        if (period, reach) not in self.steps:
            m = int(round(period / STEP_X))
            x = (np.arange(m) + 0.5) * STEP_X
            top = np.array([_side(v, x, 1, True) for v in self.legs])
            low = np.array([_side(v, x, 1, False) for v in self.legs])
            g = np.full((len(self.legs),) * 2, np.inf)
            k = int(min(reach, period / 2) / STEP_X)
            for s in range(-k, k + 1, 2):
                g = np.minimum(g, (top[:, None] - np.roll(low, s, axis=1)[None]).max(2))
            self.steps[period, reach] = np.ceil(np.maximum(g, 0.0) + STACK_GAP)
        return self.steps[period, reach]

    def _fitting(self, period: float, reach: float) -> list[tuple[int, ...]]:
        """Leg sets that fit the width: stacks grow by one leg, the lowest per (set, top leg) stays."""
        n, g = len(self.legs), self.rise(period, reach)
        usable = self.long <= period
        sets = np.nonzero(usable)[0][:, None]
        top, y = sets[:, 0], np.zeros(len(sets))
        found: list[tuple[int, ...]] = []
        while len(sets):
            found += list(map(tuple, np.unique(sets, axis=0).tolist()))
            if sets.shape[1] == MAX_LEGS:
                break
            y2 = y[:, None] + g[top]
            a, b = np.nonzero((y2 + self.tall <= self.width) & usable)
            sets, y, top = np.sort(np.c_[sets[a], b], axis=1), y2[a, b], b
            if not len(sets):
                break
            code = np.zeros(len(sets), dtype=np.int64)
            for col in sets.T:
                code = code * n + col
            order = np.lexsort((y, code * n + top))
            code = (code * n + top)[order]
            order = order[np.r_[True, code[1:] != code[:-1]]]
            order = order[np.argsort(y[order], kind="stable")[:MAX_STATES]]
            sets, y, top = sets[order], y[order], top[order]
        return found

    def ways(self, key: tuple[int, ...]) -> list[list[tuple[int, int]]]:
        """[(leg, y in whole mm), ...] in the order the legs are dropped, for the lowest vertical orders of a stack."""
        g = self.rise(*self.how[key])
        fits = []
        for order in set(permutations(key)):
            ys = [0]
            for lower, upper in zip(order, order[1:]):
                ys.append(ys[-1] + int(g[lower, upper]))
            room = int(np.floor(self.width - max(y + self.tall[i] for i, y in zip(order, ys))))
            if room >= 0:
                fits.append((ys[-1], order, ys, room))
        out = []
        for _, order, ys, room in sorted(fits)[:ORDERS]:
            for up in sorted({0, room} if len(key) > 2 else {room * k // 4 for k in range(5)}):
                rows = [(i, y + up) for i, y in zip(order, ys)]
                out += [rows[0::2] + rows[1::2], rows[1::2] + rows[0::2]]     # every other row lies ahead, like bricks
                out += [rows, rows[::-1]]                                       # or a staircase
        return out


def _covers(stacks: _Stacks, demand: np.ndarray, rng: np.random.Generator) -> list[list[tuple[int, ...]]]:
    """Choices of stacks that use every leg exactly as often as demanded, cheapest first; noise varies them.

    Beam search with the prices of the linear program: a stack's cost beyond the price of its legs is what it loses
    against the best mix, so partial choices of any size compare fairly. Faster and steadier than an integer solver,
    which finds nothing good within half a second here."""
    keys = [k for k in stacks.cost if all(k.count(i) <= demand[i] for i in set(k))]
    uses = np.array([np.bincount(k, minlength=len(demand)) for k in keys], dtype=np.int16)
    cost = np.array([stacks.cost[k] for k in keys]) * (1 + rng.uniform(0, NOISE, len(keys)))
    lp = linprog(cost, A_eq=uses.T, b_eq=demand, method="highs")
    if lp.x is None:
        return []
    loss = np.maximum(cost - uses @ lp.eqlin.marginals, 0.0)
    pool = np.unique(np.r_[np.argsort(loss)[:POOL], [j for j, k in enumerate(keys) if len(k) <= 2]])
    uses, loss = uses[pool], loss[pool]
    hard = rng.permutation(len(demand))
    rest, total, picks = demand[None].astype(np.int16), np.zeros(1), [[]]
    done: list[tuple[float, list[int]]] = []
    while len(rest):
        leg = hard[(rest[:, hard] > 0).argmax(1)]
        a, j = np.nonzero((uses[None] <= rest[:, None]).all(2) & (uses[:, leg].T > 0))
        score = total[a] + loss[j]
        states: dict[bytes, int] = {}
        new_rest = rest[a] - uses[j]
        for o in np.argsort(score, kind="stable"):
            if not new_rest[o].any():
                done.append((float(score[o]), picks[a[o]] + [int(pool[j[o]])]))
            elif len(states) < COVER_BEAM:
                states.setdefault(new_rest[o].tobytes(), int(o))
            else:
                break
        keep = list(states.values())
        rest, total, picks = new_rest[keep], score[keep], [picks[a[o]] + [int(pool[j[o]])] for o in keep]
    done.sort(key=lambda d: d[0])
    return [[keys[j] for j in d[1]] for d in done[:COVERS]]


def _join(stacks: _Stacks, chosen: list[tuple[int, ...]], sides: list[tuple[np.ndarray, np.ndarray]],
          deadline: float) -> list[list[tuple[int, int]]]:
    """Orders of all legs [(leg, y), ...], best first: beam search over the front (rightmost x per mm of width)."""
    ways = {k: stacks.ways(k) for k in set(chosen)}
    area = [float((r - l).sum()) for l, r in sides]
    fronts = np.zeros((1, int(stacks.width) + 1))
    states: list[tuple[list[tuple[int, int]], list[tuple[int, ...]]]] = [([], sorted(chosen))]
    for step in range(len(chosen)):
        options = []
        for key in ways:
            rows = [s for s, (_, rest) in enumerate(states) if key in rest]
            if not rows:
                continue
            for way in ways[key]:
                if time.perf_counter() > deadline:
                    return []
                f = fronts[rows]
                for i, y in way:
                    left, right = sides[i]
                    part = f[:, y:y + len(left)]
                    part[:] = (part - left).max(1)[:, None] + right
                waste = f.max(1) if step == len(chosen) - 1 else f.mean(1) - sum(area[i] for i, _ in way) / f.shape[1]
                options += [(w, s, key, way, front) for w, s, front in zip(waste, rows, f)]
        options.sort(key=lambda o: o[0])
        best = options[:BEAM]
        fronts = np.array([o[4] for o in best])
        after = []
        for _, s, key, way, _ in best:
            rest = list(states[s][1])
            rest.remove(key)
            after.append((states[s][0] + way, rest))
        states = after
    return [legs for legs, _ in states]


def column_skeleton(instance: Instance, ratio: dict[str, int], seed: int = 0,
                    time_s: float = 3.0) -> list[Placement] | None:
    """The shortest column layout of ALL pieces of `instance` (so: give it the big pieces only) at angle 0, one_way.

    None when the columns give nothing that passes the strict check: the engine's layout is always there instead."""
    t0 = time.perf_counter()
    if any(c > 0 and not instance.pieces_of(s) for s, c in ratio.items()):
        return None
    copies = [(sid, piece) for sid, _, piece in expand_sets(instance, ratio)]
    pieces = list(dict.fromkeys(p for _, p in copies))
    if not pieces:
        return None
    legs, corner = [], []
    for p in pieces:
        v = np.array(p.vertices, dtype=float)
        corner.append(v.min(0))
        legs.append(v - v.min(0))
    width = instance.W - 2 * CLEARANCE
    if max(v[:, 1].max() for v in legs) > width:
        return None
    stacks = _Stacks(legs, width, t0 + time_s / 2)
    demand = np.array([sum(q is p for _, q in copies) for p in pieces], dtype=float)
    sides = []
    for v in legs:
        y = np.arange(int(np.ceil(v[:, 1].max()))) + 0.5
        y = np.minimum(y, v[:, 1].max() - 1e-6)
        sides.append((_side(v, y, 0, False), _side(v, y, 0, True)))
    rng = np.random.default_rng(seed)
    best: list[tuple[int, np.ndarray]] | None = None
    best_len = np.inf
    todo: list[list[tuple[int, ...]]] = []
    while time.perf_counter() - t0 < time_s:
        todo = todo or _covers(stacks, demand, rng)
        if not todo:
            break
        # the first layout may take twice the time: stopped halfway there would be nothing to show
        orders = _join(stacks, todo.pop(0), sides, t0 + time_s * (1 if best else 2))
        for order in orders[:4]:
            placed: list[np.ndarray] = []
            shifts = []
            for i, y in order:
                v = legs[i] + [0.0, y + CLEARANCE]
                x = max([_slide(o, v) for o in placed] + [0.0])
                placed.append(v + [x, 0.0])
                shifts.append((i, np.array([x, y + CLEARANCE]) - corner[i]))
            length = max(v[:, 0].max() for v in placed)
            if length < best_len:
                best, best_len = shifts, length
    if best is None:
        return None
    sets = {i: [sid for sid, q in copies if q is p] for i, p in enumerate(pieces)}
    out = normalize_left([make_placement(pieces[i], 0, float(t[0]), float(t[1]), set_id=sets[i].pop())
                          for i, t in best])
    return out if check_one_marker(instance, ratio, out, "one_way").ok else None
