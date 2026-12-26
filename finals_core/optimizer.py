"""Optimistic plan-and-nest search used by the `max` profile.

The fabric of an order is F = sum over markers of (plies x length), and a length is only known after nesting. So the
planner and the nester work in one loop on a shared pool "size ratio -> shortest valid layout":

1. Every ratio has a *potential* length. Never nested: a small regression learnt from this very order, minus its own
   error. Nested k times: the best length minus what one more seed can be expected to win, which shrinks with k.
2. The exact MILP solved on the potential lengths names the ratios that could still improve the plan. A free slot
   nests the one with the most fabric at stake (plies x expected shortening).
3. The exact MILP solved on the measured lengths only is the incumbent. It is always a complete, checked plan.

Nesting a ratio is a small evolution. The first nests start from scratch with different seeds, 2 threads each (measured
26/12/2026, 18 s, 4 sets, 12 threads: six such nests reach 85.0 % where one nest with all threads reaches 82.3 % on 228).
Later nests continue one of the shortest layouts instead of starting over. A layout found under the stricter "one way per
set" rule is continued with free angles when the mode allows it.
Few ratios get many nests: on 4 CPUs 240 s hold only about 40 nests, and the main marker carries most of the fabric.
Trying 7 ratios instead of 17 with shorter nests gained 0.3-0.5 points on ten orders with two seeds (docs/lab/optimizer.md).
Nothing here depends on a particular order.
"""
from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field, replace
import math
import statistics
from typing import Any, Callable

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp

from . import nesting
from .cop.column_gen import Column, generate_columns
from .cop.milp_planner import CutPlan, PlanMarker, plan_signature, solve_cop_milp, split_spreads
from .cop.surrogate import MODE_BASE_EFF, Surrogate
from .nesting import lns
from .nesting.bundle_split import balanced_splits, mixed_splits, phase_variants
from .nesting.spyrrow_engine import continuable
from .schema import Instance, Limits, ratio_key, ratio_str

THREADS_PER_NEST = 2
SECONDS_PER_PIECE = 0.12         # one nest of 90 pieces gets about 11 s ...
NEST_S = (4.0, 15.0)             # ... inside this range, for a budget of REFERENCE_BUDGET_S
REFERENCE_BUDGET_S = 240.0
PIECES_PER_MARKER = 170          # larger markers nest worse in the time available
SETS_RANGE = (6, 16)
FULL_MARKER_MM = 3000.0         # small kits: allow enough sets for a marker about this long
SEED_SPREAD = 0.009              # relative spread of the length between seeds, until measured
FIRST_SHARE = 0.12               # at most this part of the affordable nests goes to the fixed first ratios
OPTIMISM = 0.3                   # how many model errors shorter than predicted a ratio never nested may turn out
EXPLORE_UNTIL = 0.65             # share of the search time in which ratios never nested may start
MIN_PLANS = 3
STALE_NESTS = 60                 # the search may stop early after this many nests without a gain
FRESH_NESTS = 6                  # nests from scratch before a ratio starts continuing its best layouts ...
FRESH_EVERY = 6                  # ... and then one of this many still starts from scratch
FIRST_SEP_MM = 0.04              # clearance of a nest from scratch; every continuation asks for a little less
SURVIVORS = 3                    # layouts kept per ratio for continuation
FINISH_SHARE = 0.08              # part of the time kept for shortening the markers of the best plan
FINISH_MIN_FABRIC = 0.15         # markers with at least this part of the fabric are finished with the engine
BALANCED_SPLITS = False          # directions of the sets: only splits with about the same area each way (docs/lab/directions.md)
LEGS_SEEDS = 0                   # > 0: orders of long pieces are nested big pieces first, the best of this many layouts of them
LEGS_TIME = 2.0                  # ... with this many times the nest time ...
LEGS_PART = 0.4                  # ... of which this part is for the big pieces alone
LEGS_TALL = 9.0                  # ... pieces taller than this part of the fabric width go in with the big ones
LEGS_RACE = False                # one marker is nested both ways first; big pieces first stays only if it is LEGS_GAIN shorter
LEGS_GAIN = 0.006
LEGS_MIX = False                 # one_way only: nests from scratch alternate between both ways, then the better way gets 4 of 5 ...
LEGS_TRIALS = 3                  # ... after this many each way. LEGS_RACE switches it off
LEGS_SHARE = 0.5                 # "long pieces" when they hold at least this part of the area
ENGINE = {"poly_simpl_tolerance": 1e-4}      # precise outlines: a layout can be loaded again at a slightly smaller clearance


class LengthModel:
    """W * length / area = 1 / efficiency, linear in (1, end effect, number of pieces, share of each size), and never
    shorter than the longest piece in the marker.

    Ridge regression around a prior, refitted on the pool after every nest. Markers that are only as long as one piece
    say nothing about packing (tiny kits that do not fill the width), so the fit leaves them out."""

    def __init__(self, instance: Instance, mode: str):
        self.inst = instance
        self.sizes = instance.sizes()
        self.area = {s: instance.kit_area(s) for s in self.sizes}
        self.pieces = {s: instance.kit_pieces(s) for s in self.sizes}
        self.longest = {s: max(p.bbox[2] - p.bbox[0] for p in instance.pieces_of(s)) for s in self.sizes}
        self.prior = np.array([1.0 / MODE_BASE_EFF[mode] - 0.03, 0.10, 0.02] + [0.0] * len(self.sizes))
        self.ridge = np.array([2.0, 20.0, 20.0] + [20.0] * len(self.sizes)) * 1e-2
        self.coef = self.prior.copy()
        self.error = 0.02

    def features(self, key: tuple) -> np.ndarray:
        area = sum(c * self.area[s] for s, c in key)
        share = dict.fromkeys(self.sizes, 0.0)
        for s, c in key:
            share[s] = c * self.area[s] / area
        metres = area / self.inst.W / 1000.0
        pieces = sum(c * self.pieces[s] for s, c in key)
        return np.array([1.0, 1.0 / (1.0 + metres), pieces / 100.0] + [share[s] for s in self.sizes])

    def shortest(self, key: tuple) -> float:
        return max(self.longest[s] for s, _ in key)

    def fit(self, lengths: dict[tuple, float]) -> None:
        lengths = {k: L for k, L in lengths.items() if L > 1.05 * self.shortest(k)}
        if not lengths:
            return
        X = np.array([self.features(k) for k in lengths])
        y = np.array([L * self.inst.W / self.inst.ratio_area(dict(k)) for k, L in lengths.items()])
        r = y - X @ self.prior
        self.coef = self.prior + np.linalg.solve(X.T @ X + np.diag(self.ridge), X.T @ r)
        rms = float(np.sqrt(np.mean((y - X @ self.coef) ** 2)))
        n = len(y)
        self.error = min(0.03, max(0.004, (n * rms + 4 * 0.012) / (n + 4)))      # shrunk towards 1.2 %

    def length(self, key: tuple) -> float:
        packed = float(self.features(key) @ self.coef) * self.inst.ratio_area(dict(key)) / self.inst.W
        return max(packed, self.shortest(key))


@dataclass
class Entry:
    """What is known about one ratio. `best` is the shortest layout that passed the strict check."""

    key: tuple
    best: Any = None
    length: float = math.inf
    runs: int = 0                # finished engine nests
    running: int = 0
    failures: int = 0
    fresh: list[float] = field(default_factory=list)         # lengths of the nests from scratch
    alive: list["Layout"] = field(default_factory=list)      # shortest first


@dataclass
class Layout:
    """A layout that can be continued. `tries` counts continuations that brought nothing."""

    result: Any
    tries: int = 0


@dataclass
class Task:
    key: tuple
    variant: str                 # free | bundle | one: the orientation rule given to the engine
    seed: int
    time_s: float
    bundle_k: dict[str, int] | None = None
    parent: Layout | None = None
    legs: bool = False           # big pieces first


def least_fabric(instance: Instance, cols: list[Column], limits: Limits, *, seconds: float, gap: float,
                 name: str, known: set[tuple] = frozenset()) -> CutPlan | None:
    """min sum(plies x length) with the exact order, whole plies only. `solve_cop_milp` also has a yes/no variable per
    marker; without a cost per marker those only make the problem hard: in 0.4 s it often stopped at plans twice as
    long as the one already known. When there are many columns, those far from the LP optimum are dropped first, but
    never a `known` one, and a few of every marker size stay: the last plies need small markers the LP does not ask for."""
    sizes = instance.sizes()
    D = np.array([instance.order[s] for s in sizes], dtype=float)
    cols = [c for c in cols if (not limits.max_table_len or c.length <= limits.max_table_len + 1e-9)
            and (not limits.max_sets or c.n_sets <= limits.max_sets)]
    if not cols:
        return None
    A = np.array([[c.ratio.get(s, 0) for c in cols] for s in sizes], dtype=float)
    L = np.array([c.length for c in cols])
    use = np.arange(len(cols))
    if len(cols) > 200:
        lp = linprog(L, A_eq=A, b_eq=D, bounds=(0, None), method="highs")
        if lp.status != 0:
            return None
        order = np.argsort(L - A.T @ lp.eqlin.marginals)
        chosen, per_size = set(order[:60].tolist()), dict.fromkeys(range(1, 41), 3)
        for j in order.tolist():
            c = cols[j]
            if c.key in known or c.n_sets == 1:
                chosen.add(j)
            elif per_size.get(c.n_sets, 0):
                per_size[c.n_sets] -= 1
                chosen.add(j)
        use = np.array(sorted(chosen))
    most = np.min(np.where(A[:, use] > 0, D[:, None] // np.maximum(A[:, use], 1), np.inf), axis=0)
    res = milp(L[use], constraints=LinearConstraint(A[:, use], D, D), integrality=np.ones(len(use)), bounds=Bounds(0, most),
               options={"time_limit": seconds, "mip_rel_gap": gap})
    if res.x is None:
        return None
    plies = np.rint(res.x).astype(int)
    if not np.array_equal(A[:, use] @ plies, D):
        return None
    markers = [PlanMarker(dict(cols[j].ratio), int(h), split_spreads(int(h), limits.max_plies), cols[j].length, cols[j])
               for j, h in zip(use, plies) if h > 0]
    markers.sort(key=lambda m: -m.plies * m.est_len)
    fabric = sum(m.plies * m.est_len for m in markers)
    return CutPlan(name, markers, fabric, instance.order_area / (instance.W * fabric), True, {"status": int(res.status)})


class Search:
    """One optimisation. `run` is the pipeline's _Run: clock, limits, events, strict marker check."""

    def __init__(self, run: Any, deadline: float):
        self.run, self.inst, self.mode = run, run.inst, run.mode
        self.start, self.deadline = run.elapsed(), deadline
        self.table = run.eff.max_table_len
        self.sizes = self.inst.sizes()
        self.ideal = self.inst.ideal_length_mm()
        self.model = LengthModel(self.inst, self.mode)
        self.pool: dict[tuple, Entry] = {}
        self.slots = max(1, run.opts.workers // THREADS_PER_NEST)
        self.threads = max(1, run.opts.workers // self.slots)
        self.scale = min(1.5, max(0.1, run.budget / REFERENCE_BUDGET_S))
        self.spread = SEED_SPREAD
        self.counter = 0
        self.legs = bool(LEGS_SEEDS) and self.mode != "free_180" and lns.long_share(self.inst) >= LEGS_SHARE
        lns.BIG_TALL = LEGS_TALL
        self.fallbacks = 0                                   # nests meant to be big pieces first that were made without
        self.mix = self.legs and LEGS_MIX and not LEGS_RACE and self.mode == "one_way"
        self.way_started, self.way_results = [0, 0], ([], [])          # LEGS_MIX: engine alone, big pieces first
        self.way_failed = [0, 0]
        self.phase_next: dict[tuple, int] = {}
        self.variant_scores: dict[str, list[float]] = {v: [] for v in self.variants()}
        self.incumbent: CutPlan | None = None
        self.incumbent_mm = math.inf
        self.last_gain, self.nests_at_gain = self.start, 0
        self.columns = self._columns()
        self.trace: list[dict[str, float]] = []

    # ----- ratios -----
    def _columns(self) -> dict[tuple, Column]:
        most_pieces = max(self.inst.kit_pieces(s) for s in self.sizes)
        kit_area = self.inst.order_area / self.inst.total_products
        wanted = max(SETS_RANGE[1], math.ceil(FULL_MARKER_MM * self.inst.W / kit_area))
        cap = max(SETS_RANGE[0], min(wanted, PIECES_PER_MARKER // max(1, most_pieces)))
        if self.run.user.max_sets:
            cap = min(cap, int(self.run.user.max_sets))
        cap = min(cap, self.inst.total_products)
        cols = generate_columns(self.inst, Limits(None, cap, None), Surrogate(self.inst, self.mode))
        self.max_sets = cap
        return {c.key: c for c in cols}

    def proportional(self, n: int) -> tuple:
        """The ratio of n sets closest to the order."""
        D = {s: self.inst.order[s] for s in self.sizes}
        total = sum(D.values())
        out = {s: min(D[s], n * D[s] // total) for s in self.sizes}
        while sum(out.values()) < min(n, total):
            s = max((s for s in self.sizes if out[s] < D[s]), key=lambda s: n * D[s] / total - out[s])
            out[s] += 1
        return ratio_key(out)

    def first_ratios(self) -> list[tuple]:
        """Ratios that teach the model the end effect, the effect of the marker size and each size's own shape."""
        cap = self.max_sets
        # Tiny kits need huge markers to fill the width, and small ones for the pieces of the order left over.
        sizes = (cap, 4, cap // 2, 3, cap // 3, 6, 2, 5, 8) if cap > SETS_RANGE[1] else (4, 3, 6, 2, 5, 8)
        keys = [self.proportional(n) for n in sizes if n <= cap]
        keys += [ratio_key({s: 2}) for s in self.sizes if cap >= 2 and self.inst.order[s] >= 2]
        keys += [ratio_key({s: 1}) for s in self.sizes]
        keys = [k for k in dict.fromkeys(keys) if k in self.columns]
        affordable = self.slots * (self.deadline - self.start) / self.nest_seconds(keys[0])
        if self.mix:                                         # half of the first nests take LEGS_TIME times as long
            affordable /= (1.0 + LEGS_TIME) / 2.0
        return keys[:max(3, int(FIRST_SHARE * affordable))]

    # ----- engine variants -----
    def variants(self) -> tuple[str, ...]:
        """A layout made under a stricter rule is valid in a looser mode and is sometimes shorter."""
        if self.mode == "free_180":
            return ("free",) if self.run.custom_check else ("free", "bundle")
        return ("bundle",) if self.mode == "bundle_one_way" else ("one",)

    def choose_variant(self) -> str:
        """Two rounds over every variant, then the best average gets 3 of 4 nests."""
        names = list(self.variant_scores)
        if self.counter < 2 * len(names):
            return names[self.counter % len(names)]
        ranked = sorted(names, key=lambda v: statistics.fmean(self.variant_scores[v] or [1.0]))
        return ranked[-1] if self.counter % 4 == 3 else ranked[0]

    def nest_seconds(self, key: tuple) -> float:
        pieces = sum(c * self.inst.kit_pieces(s) for s, c in key)
        return max(1.0, min(NEST_S[1], max(NEST_S[0], SECONDS_PER_PIECE * pieces)) * self.scale)

    def make_task(self, key: tuple) -> Task | None:
        left = self.deadline - self.run.elapsed()
        t = self.nest_seconds(key)
        if left < max(1.0, 0.5 * t):
            return None
        self.counter += 1
        task = Task(key, self.choose_variant(), self.run.seed * 1000 + self.counter, math.floor(min(t, left)))
        e = self.entry(key)
        started = e.runs + e.running
        if e.alive and started >= FRESH_NESTS and started % FRESH_EVERY:
            task.parent = min(e.alive, key=lambda a: a.result.length * (1.0 + 0.002 * a.tries))
            task.parent.tries += 1                           # taken back when the continuation helps
            task.bundle_k = task.parent.result.meta.get("bundle_k")
            task.variant = self.variants()[0]                # the loosest rule of the mode
        elif task.variant == "bundle" or self.variants() == ("free", "bundle"):
            area = {s: self.inst.ratio_area({s: 1}) for s, _ in key}
            options = (mixed_splits(dict(key), area) if BALANCED_SPLITS == "mixed" else
                       balanced_splits(dict(key), area, 4) if BALANCED_SPLITS else phase_variants(dict(key), 4))
            i = self.phase_next.get(key, 0)
            self.phase_next[key] = i + 1
            task.bundle_k = options[i % len(options)]
        if task.parent is None and self.legs and (not self.mix or self.legs_first()):
            task.legs = True
            task.time_s = math.floor(min(LEGS_TIME * t, left))
        return task

    def legs_first(self) -> bool:
        """LEGS_MIX: big pieces first for the next nest from scratch? Both ways are tried on this very order."""
        begun = self.way_started
        good = [n - f for n, f in zip(begun, self.way_failed)]                 # finished or still running
        given_up = [f >= max(LEGS_TRIALS, len(r)) for f, r in zip(self.way_failed, self.way_results)]
        if any(given_up):
            way = given_up[0] and not given_up[1]
        elif min(len(r) for r in self.way_results) < LEGS_TRIALS:
            way = good[1] < good[0]
        else:
            plain, big = (statistics.fmean(L / self.model.length(k) for k, L in r) for r in self.way_results)
            way = (big < plain) != (sum(begun) % 5 == 4)
        if self.fallbacks >= max(LEGS_TRIALS, len(self.way_results[True])):
            way = False                                      # this order does not take big pieces first
        self.way_started[way] += 1
        return way

    def judge(self, task: Task, result: Any) -> None:
        """LEGS_MIX: remember how well a nest from scratch did."""
        if task.legs and "why" in result.meta.get("big_first", {}):
            self.fallbacks += 1                              # an engine nest with other seconds: a sample of neither way
            return
        results = self.way_results[task.legs]
        results.append((task.key, result.length))            # raw: the model is refitted after every nest

    def nest(self, instance: Instance, key: tuple, time_s: float, seed: int, variant: str | None = None,
             bundle_k: dict[str, int] | None = None, parent: Layout | None = None,
             legs: bool = False) -> Any:
        mode = {"free": "free_180", "bundle": "bundle_one_way", "one": "one_way"}[variant or self.variants()[0]]
        req = nesting.NestRequest(
            ratio=dict(key), mode=mode, time_s=max(1.0, time_s), seed=seed,
            sep_mm=max(FIRST_SEP_MM, self.run.opts.sep_mm), workers=self.threads, max_len=self.table,
            custom_piece_angles=self.run.custom_check if mode == "free_180" else None, bundle_k=bundle_k,
            continue_from=parent.result if parent else None, spyrrow_kwargs=ENGINE)
        if legs:
            return lns.nest_big_first(instance, req, seeds=LEGS_SEEDS, part=LEGS_PART)
        return nesting.nest_marker(instance, req)

    def execute(self, task: Task) -> Any:
        return self.nest(self.inst, task.key, task.time_s, task.seed, task.variant, task.bundle_k, task.parent, task.legs)

    # ----- pool -----
    def entry(self, key: tuple) -> Entry:
        return self.pool.setdefault(key, Entry(key))

    def valid(self, key: tuple, result: Any) -> bool:
        ok, _why, codes = self.run.check_marker(dict(key), result.placements)
        return ok or codes == {"limit_length"}               # too long for the table: kept, a later seed may fit

    def offer(self, key: tuple, result: Any) -> bool:
        """Keep `result` when it is shorter and passes the strict check of this order's own mode."""
        e = self.entry(key)
        if not result.placements or result.length >= e.length:
            return False
        if not self.valid(key, result):
            return False
        e.best, e.length = result, result.length
        return True

    def finished(self, task: Task, future: Future) -> bool:
        e = self.entry(task.key)
        e.running -= 1
        try:
            result = future.result()
        except Exception as exc:  # noqa: BLE001 - one failed nest never stops the search
            if task.parent is None:
                e.failures += 1
                self.way_failed[task.legs] += 1
            else:
                e.alive = [a for a in e.alive if a is not task.parent]
            self.run.err(f"nest {ratio_str(dict(task.key))}", exc)
            return False
        self.run.n_nests += 1
        if task.parent is None:
            self.variant_scores[task.variant].append(result.length / self.model.length(task.key))
            if self.mix and self.valid(task.key, result):
                self.judge(task, result)
            elif self.mix:
                self.way_failed[task.legs] += 1
        elif result.length < task.parent.result.length * (1.0 - 1e-4):
            task.parent.tries -= 1
        return self.learn(task.key, result, fresh=task.parent is None)

    def learn(self, key: tuple, result: Any, *, fresh: bool) -> bool:
        """Add one engine layout to the pool. True when it is the new best of its ratio."""
        e = self.entry(key)
        e.runs += 1
        if fresh:
            e.fresh.append(result.length)
        if continuable(result) and all(abs(a.result.length - result.length) > 1e-3 for a in e.alive):
            e.alive = sorted([*e.alive, Layout(result)], key=lambda a: a.result.length)[:SURVIVORS]
        better = self.offer(key, result)
        self.model.fit({k: v.length for k, v in self.pool.items() if v.runs and math.isfinite(v.length)})
        spreads = [statistics.stdev(v.fresh) / statistics.fmean(v.fresh) for v in self.pool.values() if len(v.fresh) > 2]
        if spreads:
            self.spread = min(0.02, max(0.003, (statistics.fmean(spreads) * len(spreads) + 3 * SEED_SPREAD) / (len(spreads) + 3)))
        return better

    # ----- planning -----
    def expected_gain(self, e: Entry | None) -> float:
        """Relative shortening one more nest can be expected to bring."""
        k = (e.runs + e.running) if e else 0
        return 1.2 * self.spread / (1.0 + k / 3.0) if k else 1.6 * self.spread

    def potential(self, key: tuple) -> float:
        e = self.pool.get(key)
        if e is None or not e.runs or not math.isfinite(e.length):
            guess = self.model.length(key) * (1.0 - OPTIMISM * self.model.error)
            if e and e.running:                              # already being nested: no extra optimism
                guess = self.model.length(key)
            guess = max(guess, self.model.shortest(key))
            return min(guess, e.length) if e else guess
        return e.length * (1.0 - self.expected_gain(e))

    def plan(self, lengths: dict[tuple, float], *, marker_cost: float = 0.0, name: str = "max_efficiency",
             seconds: float = 0.6, gap: float = 1e-4) -> CutPlan | None:
        cols = [replace(self.columns[k], real_len=L) for k, L in lengths.items() if k in self.columns]
        if not cols:
            return None
        if marker_cost == 0.0:
            return least_fabric(self.inst, cols, self.run.eff, seconds=seconds, gap=gap, name=name, known=set(self.pool))
        return solve_cop_milp(self.inst, cols, self.run.eff, marker_cost_mm=marker_cost, time_limit_s=seconds,
                              strategy=name, mip_rel_gap=gap, prune=80)

    def measured(self) -> dict[tuple, float]:
        return {k: e.length for k, e in self.pool.items()
                if e.best is not None and (self.table is None or e.length <= self.table)}

    def update_incumbent(self, seconds: float = 0.6) -> None:
        plan = self.plan(self.measured(), seconds=seconds)
        if plan is None or plan.est_fabric_mm >= self.incumbent_mm - 1e-6:
            return
        if plan.est_fabric_mm < self.incumbent_mm * (1.0 - 2e-4):
            self.last_gain, self.nests_at_gain = self.run.elapsed(), self.run.n_nests
        self.incumbent, self.incumbent_mm = plan, plan.est_fabric_mm
        self.trace.append({"t": round(self.run.elapsed(), 1), "fabric_m": round(plan.est_fabric_mm / 1000, 3)})
        self.run.incumbent(plan, {k: self.pool[k].best for k in {m.column.key for m in plan.markers}})

    def next_key(self) -> tuple | None:
        """The ratio with the most fabric at stake in the optimistic plan or in the incumbent."""
        now = self.run.elapsed()
        share = (now - self.start) / max(1e-9, self.deadline - self.start)
        stakes: dict[tuple, float] = {}
        if self.incumbent is not None:
            for m in self.incumbent.markers:
                k = m.column.key
                stakes[k] = m.plies * self.pool[k].length * self.expected_gain(self.pool[k])
        if share < EXPLORE_UNTIL or self.incumbent is None:
            candidates = self.columns
        else:
            candidates = {k: c for k, c in self.columns.items() if k in self.pool and self.pool[k].runs}
        plan = self.plan({k: self.potential(k) for k in candidates}, seconds=0.4, gap=5e-4)
        fresh, saving = [], self.incumbent_mm - plan.est_fabric_mm if plan and self.incumbent else 0.0
        for m in plan.markers if plan else ():
            k = m.column.key
            e = self.pool.get(k)
            if e and e.failures > 2:
                continue
            gain = m.plies * m.est_len * self.expected_gain(e)
            if e and (e.runs or e.running):
                saving -= m.plies * m.est_len * self.expected_gain(e) if e.runs else 0.0
            else:                                            # the plan cannot use a ratio before its first nest
                gain *= 1.5
                fresh.append(k)
            stakes[k] = max(stakes.get(k, 0.0), gain)
        # A small marker can matter far beyond its own fabric: it may replace several wasteful leftovers. What the whole
        # plan would save, less what better nests of the known ratios would, is at stake in the ratios it still lacks.
        for k in fresh:
            stakes[k] = max(stakes[k], saving / len(fresh))
        return max(stakes, key=lambda k: (stakes[k], k)) if stakes else None

    # ----- main loop -----
    def seed_pool(self) -> None:
        """Shelf layouts of one set per size: an exact plan exists within the first seconds."""
        for s in self.sizes:
            key = ratio_key({s: 1})
            if key in self.columns:
                self.offer(key, self.run._shelf({s: 1}, "first plan"))
        self.update_incumbent()

    def race(self) -> None:
        """Which orders gain from big pieces first cannot be told from their shapes (+2 points on one, -1 on another), so
        one marker is nested both ways: same ratio, directions, time and seed, at the same moment."""
        key = self.proportional(min(4, self.max_sets))
        t = math.floor(min(LEGS_TIME * self.nest_seconds(key), 0.2 * (self.deadline - self.run.elapsed())))
        variant, k = self.variants()[0], None
        if variant == "bundle":
            k = balanced_splits(dict(key), {s: self.inst.ratio_area({s: 1}) for s, _ in key}, 1)[0]

        def one(legs: bool) -> Any:
            try:
                return self.nest(self.inst, key, t, self.run.seed * 1000 + 990, variant, k, None, legs)
            except Exception as exc:  # noqa: BLE001 - a way that fails cannot win
                self.run.err(f"race, big pieces first: {legs}", exc)
                return None

        with ThreadPoolExecutor(max_workers=self.slots) as pool:
            plain, big = pool.map(one, (False, True))
        for result in (plain, big):
            if result is not None:
                self.run.n_nests += 1
                self.learn(key, result, fresh=True)
        self.legs = big is not None and (plain is None or big.length < plain.length * (1.0 - LEGS_GAIN))
        self.run.emit("race", legs=self.legs, plain_mm=plain and round(plain.length, 1), legs_mm=big and round(big.length, 1))

    def optimise(self) -> None:
        self.seed_pool()
        for result in self.run.start:                        # layouts made while choosing the base angle
            self.learn(ratio_key(result.ratio), result, fresh=True)
        if self.legs and LEGS_RACE:
            self.race()
        queue = [k for k in self.first_ratios() if not self.entry(k).runs]
        self.update_incumbent()
        self.loop(lambda: queue.pop(0) if queue else self.next_key(), self.update_incumbent)
        self.update_incumbent(seconds=2.0)                   # the last plan deserves a proper solve

    def focus(self, key: tuple) -> Entry:
        """All the time on one ratio (statement 1.3): two rounds of parallel seeds."""
        self.scale = 1.0
        self.scale = max(0.05, min(1.5, 0.5 * (self.deadline - self.start) / self.nest_seconds(key)))
        self.loop(lambda: key, lambda: None)
        return self.entry(key)

    def loop(self, pick: Callable[[], tuple | None], on_better: Callable[[], None]) -> None:
        """Keep every slot busy with the ratio `pick` names until the deadline."""
        running: dict[Future, Task] = {}
        pool = ThreadPoolExecutor(max_workers=self.slots)
        try:
            while not self.run.stop.is_set():
                while len(running) < self.slots and not self.converged():
                    key = pick()
                    task = self.make_task(key) if key is not None else None
                    if task is None:
                        break
                    self.entry(key).running += 1
                    self.run.emit("nest_start", ratio=ratio_str(dict(key)), time_s=task.time_s, variant=task.variant)
                    running[pool.submit(self.execute, task)] = task
                if not running:
                    break
                done, _ = wait(running, timeout=0.3, return_when=FIRST_COMPLETED)      # wakes up to look at `stop`
                improved = False
                for f in done:
                    task = running.pop(f)
                    improved |= self.finished(task, f)
                    e = self.pool[task.key]
                    self.run.emit("nest_done", ratio=ratio_str(dict(task.key)), variant=task.variant, runs=e.runs,
                                  length_mm=round(e.length, 1) if e.best else None,
                                  efficiency=round(self.inst.ratio_area(dict(task.key)) / (e.length * self.inst.W), 4)
                                  if e.best else None)
                if improved:
                    on_better()
        finally:
            pool.shutdown(wait=False, cancel_futures=True)   # after `stop` the engine's threads run out on their own

    def converged(self) -> bool:
        """Small orders are solved long before the time is up. "No gain for a while" only counts once many nests have
        failed to bring one: on a slow machine a third of the time may hold just a handful of nests."""
        return (self.incumbent is not None and self.run.n_nests - self.nests_at_gain >= STALE_NESTS
                and self.run.elapsed() - self.last_gain > 0.35 * (self.deadline - self.start))

    # ----- result -----
    def plans(self) -> list[tuple[CutPlan, str]]:
        """The incumbent first, then different plans from the same measured pool (at least three when they exist)."""
        have = self.measured()
        out: list[tuple[CutPlan, str]] = []
        seen: set[tuple] = set()

        def add(plan: CutPlan | None, name: str) -> None:
            if plan is not None and plan_signature(plan) not in seen:
                seen.add(plan_signature(plan))
                plan.strategy = name
                out.append((plan, name))

        add(self.incumbent, "max_efficiency")
        add(self.plan(have, marker_cost=0.012 * self.ideal, gap=2e-3), "min_markers")
        add(self.plan({k: L for k, L in have.items() if sum(c for _, c in k) <= 4}, marker_cost=0.003 * self.ideal,
                      gap=2e-3), "balanced_factory")
        add(self.plan({k: L for k, L in have.items() if len(k) == 1}), "single_size_baseline")
        rest = dict(have)
        while len(out) < MIN_PLANS and self.incumbent is not None:
            plan = self.plan(rest, name="alternative")
            if plan is None:
                break
            add(plan, f"alternative_{len(out)}")
            rest.pop(max(plan.markers, key=lambda m: m.plies * m.est_len).column.key, None)
        return out
