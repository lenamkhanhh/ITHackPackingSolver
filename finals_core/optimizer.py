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
Nothing here depends on a particular order.
"""
from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field, replace
import math
import statistics
from types import SimpleNamespace
from typing import Any, Callable

import numpy as np

from . import nesting
from .cop.column_gen import Column, column_fits_table, generate_columns
from .cop.milp_planner import CutPlan, plan_signature, solve_cop_milp
from .cop.pairs import exchange_targets, residual_pairs
from .cop.surrogate import MODE_BASE_EFF, Surrogate
from .nesting.bundle_split import phase_variants, symmetric_variants
from .nesting.spyrrow_engine import continuable
from .schema import Instance, Limits, ratio_key, ratio_str

THREADS_PER_NEST = 2
SECONDS_PER_PIECE = 0.2          # one nest of 90 pieces gets about 18 s ...
NEST_S = (5.0, 26.0)             # ... inside this range, for a budget of REFERENCE_BUDGET_S
REFERENCE_BUDGET_S = 240.0
PIECES_PER_MARKER = 170          # larger markers nest worse in the time available
SETS_RANGE = (6, 16)
FULL_MARKER_MM = 3000.0         # small kits: allow enough sets for a marker about this long
SEED_SPREAD = 0.009              # relative spread of the length between seeds, until measured
FIRST_SHARE = 1.0                # at most this part of the affordable nests goes to the fixed first ratios
OPTIMISM = 0.7                   # how many model errors shorter than predicted a ratio never nested may turn out
EXPLORE_UNTIL = 0.65             # share of the search time in which ratios never nested may start
MIN_PLANS = 3
STALE_NESTS = 60                 # the search may stop early after this many nests without a gain
FRESH_NESTS = 6                  # nests from scratch before a ratio starts continuing its best layouts ...
FRESH_EVERY = 6                  # ... and then one of this many still starts from scratch
FIRST_SEP_MM = 0.04              # clearance of a nest from scratch; every continuation asks for a little less
SURVIVORS = 3                    # layouts kept per ratio for continuation
FINISH_SHARE = 0.08              # part of the time kept for shortening the markers of the best plan
FINISH_MIN_FABRIC = 0.15         # markers with at least this part of the fabric are finished with the engine
TUNABLE = ("THREADS_PER_NEST", "SECONDS_PER_PIECE", "NEST_S", "PIECES_PER_MARKER", "SEED_SPREAD", "OPTIMISM",
           "EXPLORE_UNTIL", "STALE_NESTS", "FRESH_NESTS", "FRESH_EVERY", "FIRST_SEP_MM", "SURVIVORS")
BUNDLE_SYM = True                # bundle_one_way: never nest a split and its complement (one problem turned by 180 degrees)
BUNDLE_ONE_VARIANT = False       # bundle_one_way: also nest every set at 0 as one_way (variant "one"); run option bundle_one_variant
FREE_ONE_VARIANT = False         # free_180 (no custom angles): the same variant "one"; run option free_one_variant
PAIR_LIMIT = 6                   # pairs kept (cheapest first) and exchange targets kept per refresh
PAIR_COLUMNS = 48                # columns above the usual marker size that pairs and exchanges may add
PAIR_MIN_GAIN = 1e-3             # auto: an exchange counts when it is predicted to save this share of the incumbent
ENGINE = {"poly_simpl_tolerance": 1e-4}      # precise outlines: a layout can be loaded again at a slightly smaller clearance


class LengthModel:
    """W * length / area = 1 / efficiency, linear in (1, end effect, number of pieces, share of each size).

    Ridge regression around a prior, refitted on the pool after every nest."""

    def __init__(self, instance: Instance, mode: str):
        self.inst = instance
        self.sizes = instance.sizes()
        self.area = {s: instance.kit_area(s) for s in self.sizes}
        self.pieces = {s: instance.kit_pieces(s) for s in self.sizes}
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

    def fit(self, lengths: dict[tuple, float]) -> None:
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
        return float(self.features(key) @ self.coef) * self.inst.ratio_area(dict(key)) / self.inst.W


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


class Search:
    """One optimisation. `run` is the pipeline's _Run: clock, limits, events, strict marker check."""

    def __init__(self, run: Any, deadline: float):
        self.run, self.inst, self.mode = run, run.inst, run.mode
        # R4: search constants, overridable per run for A/B sweeps (run option tune = {NAME: value})
        tune = dict(getattr(run.opts, "tune", None) or {})
        self.c = SimpleNamespace(**{n: (tuple(tune[n]) if isinstance(tune.get(n), list) else tune.get(n, globals()[n]))
                                    for n in TUNABLE})
        self.start, self.deadline = run.elapsed(), deadline
        self.table = run.eff.max_table_len
        self.sizes = self.inst.sizes()
        self.ideal = self.inst.ideal_length_mm()
        self.model = LengthModel(self.inst, self.mode)
        self.pool: dict[tuple, Entry] = {}
        self.slots = max(1, run.opts.workers // int(self.c.THREADS_PER_NEST))
        self.threads = max(1, run.opts.workers // self.slots)
        self.scale = min(1.5, max(0.1, run.budget / REFERENCE_BUDGET_S))
        self.spread = self.c.SEED_SPREAD
        self.counter = 0
        self.phase_next: dict[tuple, int] = {}
        self.variant_scores: dict[str, list[float]] = {v: [] for v in self.variants()}
        self.incumbent: CutPlan | None = None
        self.incumbent_mm = math.inf
        self.last_gain, self.nests_at_gain = self.start, 0
        self.pairs_mode = self._pairs_mode(run.opts.pairs)
        self.pair_margin = float(run.opts.pair_margin)
        self.pair_extra = max(0, int(run.opts.pair_extra_sets))
        self.pair_keep: frozenset = frozenset()              # keys the optimistic MILP must see (see refresh_pairs)
        self.pair_stakes: dict[tuple, float] = {}
        self.pair_added: list[tuple] = []                    # columns that pairs / exchanges added to self.columns
        self.pair_seen: tuple = ()
        self.pair_mains: set[tuple] = set()                  # ratios already tried as the main marker of a pair
        self.pair_all: list = []                             # their residual pairs, ranked afresh at every refresh
        self.columns = self._columns()
        self.trace: list[dict[str, float]] = []

    # ----- ratios -----
    def _columns(self) -> dict[tuple, Column]:
        most_pieces = max(self.inst.kit_pieces(s) for s in self.sizes)
        kit_area = self.inst.order_area / self.inst.total_products
        wanted = max(SETS_RANGE[1], math.ceil(FULL_MARKER_MM * self.inst.W / kit_area))
        cap = max(SETS_RANGE[0], min(wanted, int(self.c.PIECES_PER_MARKER) // max(1, most_pieces)))
        if self.run.user.max_sets:
            cap = min(cap, int(self.run.user.max_sets))
        cap = min(cap, self.inst.total_products)
        self.surrogate = Surrogate(self.inst, self.mode)
        cols = generate_columns(self.inst, Limits(None, cap, None), self.surrogate)
        self.max_sets = cap
        self.demand = tuple(int(self.inst.order[s]) for s in self.sizes)
        self.pair_cap = cap                                  # sets of the largest column a pair may add
        if self.pairs_mode != "off":
            self.pair_cap = min(cap + self.pair_extra, int(self.run.user.max_sets or 10 ** 9), self.inst.total_products)
        return {c.key: c for c in cols}

    @staticmethod
    def _pairs_mode(value: Any) -> str:
        if value is True:
            return "auto"
        mode = str(value).strip().lower() if value else "off"
        return mode if mode in ("auto", "always") else "off"

    # ----- residual pairs and exchanges (cop/pairs.py) -----
    def vec(self, key: tuple) -> tuple[int, ...]:
        have = dict(key)
        return tuple(have.get(s, 0) for s in self.sizes)

    def key_of(self, vec: tuple[int, ...]) -> tuple:
        return ratio_key({s: c for s, c in zip(self.sizes, vec) if c})

    def allowed(self, vec: tuple[int, ...]) -> bool:
        return 0 < sum(vec) <= self.pair_cap and all(0 <= x <= d for x, d in zip(vec, self.demand))

    def add_column(self, vec: tuple[int, ...]) -> bool:
        """Make `vec` a candidate ratio (a pair or an exchange may need a ratio larger than the usual marker)."""
        key = self.key_of(vec)
        if key in self.columns:
            return True
        if not self.allowed(vec) or len(self.pair_added) >= PAIR_COLUMNS:
            return False
        ratio = dict(key)
        area = self.surrogate.ratio_area(ratio)
        eff = self.surrogate.est_eff(ratio)
        col = Column(ratio, key, sum(vec), area, area / (self.inst.W * eff), eff, None)
        col.meta["tag"] = "pair"
        if not column_fits_table(col, self.table):
            return False
        self.columns[key] = col
        self.pair_added.append(key)
        self.run.emit("pair_column", ratio=ratio_str(ratio), sets=sum(vec))
        return True

    def refresh_pairs(self, pot: dict[tuple, float], plan: CutPlan | None) -> None:
        """Propose ratios that complete the order exactly, from the potentials `pot` of this round.

        residual pair: a main ratio a on k plies and a tail b on h plies with k a + h b = D (cop/pairs.py). Taken when
          the pair costs at most (1 + pair_margin) of the optimistic plan: the order has the remainder structure.
        exchange: two markers of the incumbent a + b replaced by c + d with c measured and d not nested yet, when the
          predicted saving is at least PAIR_MIN_GAIN of the incumbent.
        `always` skips both tests (blind selection). Result: `pair_keep` (kept by the MILP pruning) and `pair_stakes`
        (fabric at stake of nesting those ratios, like the markers of the optimistic plan)."""
        ideal = self.ideal
        always = self.pairs_mode == "always"
        P = lambda v: pot.get(self.key_of(v)) or self.potential(self.key_of(v))          # noqa: E731
        fresh = [k for k in self.columns if k not in self.pair_mains]                      # first call: every column
        if fresh:
            self.pair_mains.update(fresh)
            self.pair_all += residual_pairs(self.demand, [self.vec(k) for k in fresh], self.pair_cap)
        extra = 2 * 5e-4 * ideal
        costed = sorted(((p.k * P(p.a) + p.h * P(p.b) + extra, p) for p in self.pair_all),
                        key=lambda t: (t[0], t[1].a, t[1].b))[:PAIR_LIMIT]
        ref = plan.est_fabric_mm if plan else math.inf
        chosen = [(c, p) for c, p in costed if always or c <= ref * (1.0 + self.pair_margin)]
        chosen = chosen[:3] if always else chosen
        exchanges = []
        if self.incumbent is not None:
            held = {self.vec(m.column.key): m.plies for m in self.incumbent.markers}
            measured = {self.vec(k): L for k, L in self.measured().items()}
            floor = 0.0 if always else PAIR_MIN_GAIN * self.incumbent_mm
            exchanges = [e for e in exchange_targets(held, measured, P, self.allowed, PAIR_LIMIT) if e.gain > floor]
        stakes: dict[tuple, float] = {}

        def stake(vec: tuple[int, ...], plies: int) -> None:
            if not self.add_column(vec):
                return
            key = self.key_of(vec)
            e = self.pool.get(key)
            if e and e.failures > 2:
                return
            gain = plies * P(vec) * self.expected_gain(e)
            stakes[key] = max(stakes.get(key, 0.0), gain * (1.0 if e and (e.runs or e.running) else 1.5))

        for _, p in chosen:
            stake(p.a, p.k)
            stake(p.b, p.h)
        for e in exchanges:
            stake(e.d, e.plies)
        keep = frozenset(stakes)
        self.pair_keep, self.pair_stakes = keep, stakes
        seen = tuple(sorted(keep))
        if seen != self.pair_seen:
            self.pair_seen = seen
            self.run.emit("pairs", mode=self.pairs_mode, pairs=[[ratio_str(dict(self.key_of(p.a))), p.k,
                                                                 ratio_str(dict(self.key_of(p.b))), p.h, round(c)]
                                                                for c, p in chosen],
                          exchanges=[[ratio_str(dict(self.key_of(e.a))), ratio_str(dict(self.key_of(e.b))),
                                      ratio_str(dict(self.key_of(e.c))), ratio_str(dict(self.key_of(e.d))), e.plies,
                                      round(e.gain)] for e in exchanges],
                          plan_mm=round(ref) if math.isfinite(ref) else None)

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
        large = (cap, cap // 2, cap // 3) if cap > SETS_RANGE[1] else ()
        keys = [self.proportional(n) for n in (*large, 4, 3, 6, 2, 5, 8) if n <= cap]
        keys += [ratio_key({s: 2}) for s in self.sizes if cap >= 2 and self.inst.order[s] >= 2]
        keys += [ratio_key({s: 1}) for s in self.sizes]
        keys = [k for k in dict.fromkeys(keys) if k in self.columns]
        affordable = self.slots * (self.deadline - self.start) / self.nest_seconds(keys[0])
        return keys[:max(3, int(FIRST_SHARE * affordable))]

    # ----- engine variants -----
    def variants(self) -> tuple[str, ...]:
        """A layout made under a stricter rule is valid in a looser mode and is sometimes shorter."""
        if self.mode == "free_180":
            if self.run.custom_check:
                return ("free",)
            return ("free", "bundle", "one") if self.opt("free_one_variant", FREE_ONE_VARIANT) else ("free", "bundle")
        if self.mode == "bundle_one_way":
            return ("bundle", "one") if self.opt("bundle_one_variant", BUNDLE_ONE_VARIANT) else ("bundle",)
        return ("one",)

    def opt(self, name: str, default: Any) -> Any:
        """A run option of the optimizer; the module constant when the run does not set it."""
        return getattr(self.run.opts, name, default)

    def splits(self, key: tuple) -> list[dict[str, int]]:
        """The 0 / 180 splits a ratio cycles through. In bundle_one_way a split and its complement are one problem."""
        ratio = dict(key)
        if self.mode == "bundle_one_way" and self.opt("bundle_sym", BUNDLE_SYM):
            covered = (dict(ratio),) if "one" in self.variants() else ()      # every set at 0 is nested as one_way
            # a ratio whose only class is "every set at 0" (one set, or one size) has nothing left after the
            # exclusion: nest that split itself (A/B1: 9968 bundle crashed the search with a modulo by zero)
            return symmetric_variants(ratio, 4, exclude=covered) or [dict(ratio)]
        return phase_variants(ratio, 4) or [dict(ratio)]

    def choose_variant(self) -> str:
        """Two rounds over every variant, then the best average gets 3 of 4 nests."""
        names = list(self.variant_scores)
        if self.counter < 2 * len(names):
            return names[self.counter % len(names)]
        ranked = sorted(names, key=lambda v: statistics.fmean(self.variant_scores[v] or [1.0]))
        return ranked[-1] if self.counter % 4 == 3 else ranked[0]

    def nest_seconds(self, key: tuple) -> float:
        pieces = sum(c * self.inst.kit_pieces(s) for s, c in key)
        lo, hi = self.c.NEST_S
        return max(1.0, min(hi, max(lo, self.c.SECONDS_PER_PIECE * pieces)) * self.scale)

    def make_task(self, key: tuple) -> Task | None:
        left = self.deadline - self.run.elapsed()
        t = self.nest_seconds(key)
        if left < max(1.0, 0.5 * t):
            return None
        self.counter += 1
        task = Task(key, self.choose_variant(), self.run.seed * 1000 + self.counter, math.floor(min(t, left)))
        e = self.entry(key)
        started = e.runs + e.running
        if e.alive and started >= self.c.FRESH_NESTS and started % self.c.FRESH_EVERY:
            task.parent = min(e.alive, key=lambda a: a.result.length * (1.0 + 0.002 * a.tries))
            task.parent.tries += 1                           # taken back when the continuation helps
            task.bundle_k = task.parent.result.meta.get("bundle_k")
            task.variant = self.variants()[0]                # the loosest rule of the mode
            if task.bundle_k is None and task.variant == "bundle":
                task.bundle_k = dict(key)                    # a one_way layout is the split with every set at 0
        elif task.variant == "bundle" or (self.mode == "free_180" and not self.run.custom_check and task.variant == "free"):
            options = self.splits(key)
            i = self.phase_next.get(key, 0)
            self.phase_next[key] = i + 1
            task.bundle_k = options[i % len(options)]
        return task

    def nest(self, instance: Instance, key: tuple, time_s: float, seed: int, variant: str | None = None,
             bundle_k: dict[str, int] | None = None, parent: Layout | None = None) -> Any:
        mode = {"free": "free_180", "bundle": "bundle_one_way", "one": "one_way"}[variant or self.variants()[0]]
        return nesting.nest_marker(instance, nesting.NestRequest(
            ratio=dict(key), mode=mode, time_s=max(1.0, time_s), seed=seed,
            sep_mm=max(self.c.FIRST_SEP_MM, self.run.opts.sep_mm), workers=self.threads, max_len=self.table,
            custom_piece_angles=self.run.custom_check if mode == "free_180" else None, bundle_k=bundle_k,
            one_way_ids=mode == "bundle_one_way" and "one" in self.variants(),
            continue_from=parent.result if parent else None, spyrrow_kwargs=ENGINE))

    def execute(self, task: Task) -> Any:
        return self.nest(self.inst, task.key, task.time_s, task.seed, task.variant, task.bundle_k, task.parent)

    # ----- pool -----
    def entry(self, key: tuple) -> Entry:
        return self.pool.setdefault(key, Entry(key))

    def offer(self, key: tuple, result: Any) -> bool:
        """Keep `result` when it is shorter and passes the strict check of this order's own mode."""
        e = self.entry(key)
        if not result.placements or result.length >= e.length:
            return False
        ok, _why, codes = self.run.check_marker(dict(key), result.placements)
        if not ok and codes != {"limit_length"}:             # too long for the table: kept, a later seed may fit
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
            else:
                e.alive = [a for a in e.alive if a is not task.parent]
            self.run.err(f"nest {ratio_str(dict(task.key))}", exc)
            return False
        self.run.n_nests += 1
        if task.parent is None:
            self.variant_scores[task.variant].append(result.length / self.model.length(task.key))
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
            e.alive = sorted([*e.alive, Layout(result)], key=lambda a: a.result.length)[:int(self.c.SURVIVORS)]
        better = self.offer(key, result)
        self.model.fit({k: v.length for k, v in self.pool.items() if v.runs and math.isfinite(v.length)})
        spreads = [statistics.stdev(v.fresh) / statistics.fmean(v.fresh) for v in self.pool.values() if len(v.fresh) > 2]
        if spreads:
            self.spread = min(0.02, max(0.003, (statistics.fmean(spreads) * len(spreads) + 3 * self.c.SEED_SPREAD)
                                        / (len(spreads) + 3)))
        return better

    # ----- planning -----
    def expected_gain(self, e: Entry | None) -> float:
        """Relative shortening one more nest can be expected to bring."""
        k = (e.runs + e.running) if e else 0
        return 1.2 * self.spread / (1.0 + k / 3.0) if k else 1.6 * self.spread

    def potential(self, key: tuple) -> float:
        e = self.pool.get(key)
        if e is None or not e.runs or not math.isfinite(e.length):
            guess = self.model.length(key) * (1.0 - self.c.OPTIMISM * self.model.error)
            if e and e.running:                              # already being nested: no extra optimism
                guess = self.model.length(key)
            return min(guess, e.length) if e else guess
        return e.length * (1.0 - self.expected_gain(e))

    def plan(self, lengths: dict[tuple, float], *, marker_cost: float = 0.0, name: str = "max_efficiency",
             seconds: float = 0.6, gap: float = 1e-4, keep: Any = ()) -> CutPlan | None:
        cols = [replace(self.columns[k], real_len=L) for k, L in lengths.items() if k in self.columns]
        if not cols:
            return None
        return solve_cop_milp(self.inst, cols, self.run.eff, marker_cost_mm=marker_cost, time_limit_s=seconds,
                              strategy=name, mip_rel_gap=gap, prune=80, keep_keys=keep)

    def measured(self) -> dict[tuple, float]:
        return {k: e.length for k, e in self.pool.items()
                if e.best is not None and (self.table is None or e.length <= self.table)}

    def update_incumbent(self) -> None:
        plan = self.plan(self.measured())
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
        if share < self.c.EXPLORE_UNTIL or self.incumbent is None:
            candidates = self.columns
        else:
            candidates = {k: c for k, c in self.columns.items() if k in self.pool and self.pool[k].runs}
        pot = {k: self.potential(k) for k in candidates}
        plan = self.plan(pot, marker_cost=5e-4 * self.ideal, seconds=0.4, gap=5e-4, keep=self.pair_keep)
        if self.pairs_mode != "off":
            self.refresh_pairs(pot, plan)
            for k, gain in self.pair_stakes.items():
                if k in pot:
                    stakes[k] = max(stakes.get(k, 0.0), gain)
        for m in plan.markers if plan else ():
            k = m.column.key
            e = self.pool.get(k)
            if e and e.failures > 2:
                continue
            gain = m.plies * m.est_len * self.expected_gain(e)
            if not (e and (e.runs or e.running)):            # the plan cannot use a ratio before its first nest
                gain *= 1.5
            stakes[k] = max(stakes.get(k, 0.0), gain)
        return max(stakes, key=lambda k: (stakes[k], k)) if stakes else None

    # ----- main loop -----
    def seed_pool(self) -> None:
        """Shelf layouts of one set per size: an exact plan exists within the first seconds."""
        for s in self.sizes:
            key = ratio_key({s: 1})
            if key in self.columns:
                self.offer(key, self.run._shelf({s: 1}, "first plan"))
        self.update_incumbent()

    def optimise(self) -> None:
        self.seed_pool()
        for result in self.run.start:                        # layouts made while choosing the base angle
            self.learn(ratio_key(result.ratio), result, fresh=True)
        queue = [k for k in self.first_ratios() if not self.entry(k).runs]
        self.update_incumbent()
        self.loop(lambda: queue.pop(0) if queue else self.next_key(), self.update_incumbent)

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
        return (self.incumbent is not None and self.run.n_nests - self.nests_at_gain >= self.c.STALE_NESTS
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

