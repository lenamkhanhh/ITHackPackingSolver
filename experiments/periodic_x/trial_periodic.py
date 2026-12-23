"""BOLT-Z-PER — Hybrid Exact 3-Copy Periodic-X + Pinned-Core End-Cap Flattening + BOLT-Z Dual-Track Solver.

Usage:
    python trial_periodic.py <input.json> <output.json> <events.jsonl> <budget_s> <seed>

300s x 3-CPU architecture:
  * Quick 3s 1-kit safety baseline.
  * Phase 1A (65s x 3 CPUs): Hybrid Scout — 2 Flat sizes [guess, k_alt] + 1 Periodic-X [k_per]
    (falls back cleanly to 3 Flat sizes if geometry makes Periodic-X ineligible).
  * Phase 1B (28s x 3 CPUs): Post-Squeeze Screening — 2 Flat continuous squeezes + 1 Periodic-X
    continuous 360-deg micro-squeeze.
  * Phase 2 (80s x 3 CPUs): Adaptive Champion Allocation:
      - If Periodic-X is competitive/winning (rho_per >= rho_flat - 0.20 pp):
          CPUs 0+1 (2 CPUs): 56s deep Periodic-X discrete + 23s deep Periodic-X continuous squeeze.
          CPU 2 (1 CPU):     Flat remainder tile (if needed) + deep Flat champion tile.
      - Else: original BOLT-Z Final Phase 2 (2-CPU deep Flat k1 + 1-CPU Fused 2k / Tail).
  * Phase 3 (114s x 3 CPUs): Triple-Track Completion:
      - Track P: Exact minimax-overhang unroll + Parallel Pinned-Core End-Cap Flattening (26s,
        hard free_x_min barrier, 0.000 mm core drift) -> feeds directly into best_strip_all!
      - Track B: Seam-melt + whole_fwd + 180-deg whole_rev on whichever of [Periodic+PinCap, Flat DP] is shorter!
      - Track A: Unlocked cumulative group squeeze on 100% pure-discrete lib_disc!
      - Deep Exploration Rescue (<= 18s) + Reroll wave.
  * Phase 4 (<= 4.2s): HiGHS Coupled Rigid-Body (dx, dy, dtheta) SLP finisher.
"""
from __future__ import annotations

import time

T0 = time.monotonic()

import copy
import json
import math
import os
from pathlib import Path
import random
import sys
from threading import Lock
from typing import Any

from shapely.geometry import Polygon

SCRIPT_DIR = Path(__file__).resolve().parent
BOLT_DIR = SCRIPT_DIR.parent / "bolt_z300"
FROZEN_DIR = SCRIPT_DIR / "frozen"
PATCHED_DIR = SCRIPT_DIR / "patched"
if not FROZEN_DIR.is_dir():
    FROZEN_DIR = SCRIPT_DIR.parent / "hybrid_v1" / "frozen"
if PATCHED_DIR.is_dir():
    sys.path.insert(0, str(PATCHED_DIR))
for _p in (SCRIPT_DIR, BOLT_DIR, FROZEN_DIR / "checker", FROZEN_DIR / "solver", FROZEN_DIR / "vinh"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from checker import check as checker_check, load_json_text  # noqa: E402
import safety  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

from orientation import OrientationPolicy  # noqa: E402
import slp_compact as slp  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402

SQUEEZE_REACH_ALL = 1.045
SQUEEZE_REACH_DISC = 1.055
PERIODIC_REACH = 1.015

SQUEEZE_OVERRIDES_RAZOR = dict(
    expl_step=0.0018,
    cmpr_strikes=2,
    cmpr_iters=16,
    cmpr_step0=0.0005,
    cmpr_step1=0.00001,
    cmpr_decay=0.80,
    cmpr_recover=2,
)

VARIANT_PROFILES: dict[str, dict[str, Any]] = {
    "v2a_safe": {
        "p2_gate_pp": 0.0075,       # Periodic must beat Flat by >= +0.75 pp AND flat_next > 6020 mm
        "p2_flat_guard_mm": 20.0,
        "p2_per_mode": "2cpu",      # 1x2-CPU deep Periodic + 1-CPU Flat support
        "p3_core_margin_mm": 15.0,  # Track P runs only if raw_core_est < flat_len - 15 mm
        "p3_pin_sec": 26,
        "p3_wider_cap_thresh_mm": 18.0,
        "p3_wider_cap_sec": 18,
    },
    "v2b_multiper": {
        "p2_gate_pp": 0.0060,       # Slightly wider gate + 2x1-CPU multi-seed/multi-size Periodic in P2
        "p2_flat_guard_mm": 20.0,
        "p2_per_mode": "2x1cpu",    # CPU0: k_per seed2, CPU1: k_per2 (or seed3), CPU2: Flat support
        "p3_core_margin_mm": 15.0,
        "p3_pin_sec": 26,
        "p3_wider_cap_thresh_mm": 20.0,
        "p3_wider_cap_sec": 18,
    },
    "v2c_deep_pin": {
        "p2_gate_pp": 0.0075,       # 3-CPU deep Periodic champion + Two-Stage Pinned-Cap up to +45 mm!
        "p2_flat_guard_mm": 20.0,
        "p2_per_mode": "3cpu",      # Full 3 CPUs on Periodic champion when clearly leading
        "p3_core_margin_mm": 12.0,
        "p3_pin_sec": 24,
        "p3_wider_cap_thresh_mm": 45.0,
        "p3_wider_cap_sec": 20,
    },
    "v2d_conservative": {
        "p2_gate_pp": 0.0120,       # Strict +1.20 pp gate: pure additive Periodic turbo on top of BOLT-Z!
        "p2_flat_guard_mm": 25.0,
        "p2_per_mode": "2cpu",
        "p3_core_margin_mm": 20.0,
        "p3_pin_sec": 26,
        "p3_wider_cap_thresh_mm": 18.0,
        "p3_wider_cap_sec": 18,
    },
}


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def rotate_instance_w_gt_l(data: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(data)
    out["L"], out["W"] = data["W"], data["L"]
    for p in out["pieces"]:
        if "vertices" in p:
            p["vertices"] = [[float(y), -float(x)] for x, y in p["vertices"]]
    return out


def unrotate_output_w_gt_l(output: dict[str, Any], orig_l: float) -> dict[str, Any]:
    L = float(orig_l)
    out = copy.deepcopy(output)
    for pl in out.get("placements", []):
        if "center" in pl:
            u, v = float(pl["center"][0]), float(pl["center"][1])
            pl["center"] = [round(L - v, 9), round(u, 9)]
        elif "vertices" in pl:
            pl["vertices"] = [[round(L - float(v), 9), round(float(u), 9)] for u, v in pl["vertices"]]
    return out


def choose_periodic_k(
    pieces: dict[str, Any],
    width: float,
    set_area: float,
    per_set: int,
    ub: int,
) -> int | None:
    """Choose optimal Periodic-X tile size `k_per` in the empirically verified sweet spot:
      - Period wide enough for rotational freedom: P_k >= max(max_min_w + 20, 0.65 * max_max_w)
      - Enough pieces to interlock richly: k_per * per_set >= 22 (when feasible)
      - Fast enough for 3-copy CDE: k_per * per_set <= 68
      - Enough repeats to amortize end-caps: ub // k_per >= 4
    Returns None if the instance is outside the Periodic-X sweet spot (falls back to pure BOLT-Z).
    """
    if ub < 4 or per_set < 1:
        return None
    max_min_w = 0.0
    max_max_w = 0.0
    for p in pieces.values():
        if p.radius:
            d = 2.0 * float(p.radius)
            max_min_w = max(max_min_w, d)
            max_max_w = max(max_max_w, d)
        else:
            g = Polygon(p.vertices)
            mrr = list(g.minimum_rotated_rectangle.exterior.coords)
            e1 = math.hypot(mrr[1][0] - mrr[0][0], mrr[1][1] - mrr[0][1])
            e2 = math.hypot(mrr[2][0] - mrr[1][0], mrr[2][1] - mrr[1][1])
            max_min_w = max(max_min_w, min(e1, e2))
            max_max_w = max(max_max_w, max(e1, e2))

    p1_est = set_area / (float(width) * 0.89)
    min_period_target = max(max_min_w + 20.0, 0.65 * max_max_w)
    k_geom = max(1, int(math.ceil(min_period_target / max(1.0, p1_est))))
    k_pcs = max(1, int(math.ceil(22.0 / max(1, per_set))))
    k_per = max(k_geom, k_pcs)
    if k_per * per_set > 68:
        # Try k_geom alone if k_pcs pushed it over 68
        if k_geom * per_set <= 68 and (ub // k_geom) >= 4:
            k_per = k_geom
        else:
            return None
    if (ub // k_per) < 4:
        return None
    return int(k_per)


class EventLogger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def log(self, event: str, **fields: Any) -> None:
        rec = {"t": round(time.monotonic() - T0, 3), "event": event, **fields}
        line = json.dumps(rec, default=str) + "\n"
        with self._lock:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(line)


class IncumbentManager:
    """Thread-safe exact checker + margin_audit(>= 1.0001) + atomic OUTPUT writer."""

    def __init__(
        self,
        orig_data: dict[str, Any],
        output_path: Path,
        logger: EventLogger,
        *,
        rotated: bool,
        seed: int,
        hard_deadline: float,
    ) -> None:
        self.orig_data = orig_data
        self.orig_l = float(orig_data["L"])
        self.output_path = output_path
        self.logger = logger
        self.rotated = rotated
        self.seed = int(seed)
        self.hard_deadline = float(hard_deadline)
        self.best_n = 0
        self.best_source = "none"
        self.best_gap_lb: float | None = None
        self._lock = Lock()

    def try_adopt(self, layout_in_work_space: dict[str, Any], source: str) -> bool:
        doc = unrotate_output_w_gt_l(layout_in_work_space, self.orig_l) if self.rotated else layout_in_work_space
        verdict = checker_check(self.orig_data, doc)
        if not verdict.get("valid"):
            self.logger.log("reject_checker", source=source, errors=verdict.get("errors", [])[:3])
            return False
        cand_n = int(verdict.get("n", 0))
        with self._lock:
            if cand_n <= self.best_n and self.best_n > 0:
                return False
            if cand_n == 0 and self.output_path.is_file():
                return False

        audit = safety.margin_audit(self.orig_data, doc, required=1.0001)
        jittered = False
        if not audit.get("margin_ok"):
            rem = self.hard_deadline - time.monotonic()
            if rem > 1.0:
                try:
                    j_doc, j_info = safety.micro_jitter(
                        self.orig_data,
                        doc,
                        seed=self.seed + cand_n,
                        deadline=time.perf_counter() + min(2.0, rem - 0.5),
                    )
                    if j_info.get("applied"):
                        doc = j_doc
                        audit = j_info["margin"]
                        jittered = True
                except Exception:
                    pass
        if not audit.get("margin_ok"):
            self.logger.log(
                "reject_margin",
                source=source,
                n=cand_n,
                gap_lb=audit.get("minimum_gap_lower_bound_mm"),
            )
            return False

        with self._lock:
            if cand_n > self.best_n or (cand_n == 0 and not self.output_path.is_file()):
                atomic_write_json(self.output_path, doc)
                self.best_n = cand_n
                self.best_source = source
                lb = audit.get("minimum_gap_lower_bound_mm")
                self.best_gap_lb = None if lb is None else round(float(lb), 6)
                self.logger.log(
                    "incumbent",
                    n=cand_n,
                    u=round(float(verdict.get("utilization", 0.0)), 6),
                    source=source,
                    gap_lb=self.best_gap_lb,
                    jittered=jittered,
                )
                return True
        return False


def make_seed_iter(outer_seed: int):
    rng = random.Random(int(outer_seed) ^ 0x5A3C9E17)
    idx = 0
    while True:
        idx += 1
        yield (rng.randint(1, 2**31 - 1) ^ (idx * 2654435761)) & 0x7FFFFFFF


def solve_bolt_z_periodic(
    orig_data: dict[str, Any],
    output_path: Path,
    logger: EventLogger,
    *,
    budget_s: float,
    seed: int,
    mode: str = "Z",
    variant: str = "v2a_safe",
) -> None:
    prof = VARIANT_PROFILES.get(variant, VARIANT_PROFILES["v2a_safe"])
    hard_deadline = T0 + float(budget_s) - 3.5
    work_deadline = T0 + float(budget_s) - 5.5
    slp_reserve = 5.0
    squeeze_deadline = work_deadline - slp_reserve
    mono_to_perf = time.perf_counter() - time.monotonic()

    policy = OrientationPolicy(mode=mode)
    rotated = float(orig_data["W"]) > float(orig_data["L"])
    data = rotate_instance_w_gt_l(orig_data) if rotated else orig_data
    length, width, pieces = read_problem(data)
    set_area = sum(p.area * p.quantity for p in pieces.values())
    per_set = sum(p.quantity for p in pieces.values())
    ub = math.floor(length * width / set_area + tv2.EPSILON)
    guess = max(1, min(ub, round(tv2.ITEMS_PER_TILE / max(1, per_set))))
    workers = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 3)
    workers = max(1, min(3, workers))

    spyrrow_mod, can_squeeze = tv2.init_spyrrow()
    k_per = choose_periodic_k(pieces, width, set_area, per_set, ub) if can_squeeze else None

    logger.log(
        "start",
        version=f"bolt_z_periodic_{variant}",
        variant=variant,
        mode=mode,
        budget_s=budget_s,
        seed=seed,
        workers=workers,
        L=length,
        W=width,
        rotated=rotated,
        types=len(pieces),
        per_set=per_set,
        ub=ub,
        guess=guess,
        k_per=k_per,
        can_squeeze=can_squeeze,
    )

    inc = IncumbentManager(
        orig_data,
        output_path,
        logger,
        rotated=rotated,
        seed=seed,
        hard_deadline=hard_deadline,
    )
    inc.try_adopt({"placements": []}, "empty_fallback")
    if ub < 1:
        logger.log("done", reason="ub_zero", best_n=0)
        return

    seeds = make_seed_iter(seed)
    chain = tv2.ChainEngine(seam=tv2.SEAM)
    lib_disc = tv2.TileLibrary(chain, set_area, width, max_per_sets=4)
    lib_all = tv2.TileLibrary(chain, set_area, width, max_per_sets=5)

    best_strip_all: dict[int, tuple[float, list[tv2.Tile], list[float], list[int], str]] = {}
    best_strip_disc: dict[int, tuple[float, list[tv2.Tile], list[float], list[int], str]] = {}
    per_tiles: list[up.PeriodicTile] = []

    def _whole_counts(k: int) -> dict[str, int]:
        return {pid: int(p.quantity) * int(k) for pid, p in pieces.items()}

    def rem_s(dl: float = work_deadline) -> float:
        return dl - time.monotonic()

    def add_discrete(tile: tv2.Tile | None) -> None:
        if tile is not None:
            lib_disc.add(tile)
            lib_all.add(tile)

    def add_continuous(tile: tv2.Tile | None) -> None:
        if tile is not None:
            lib_all.add(tile)

    def add_periodic(pt: up.PeriodicTile | None) -> None:
        if pt is not None:
            per_tiles.append(pt)
            per_tiles.sort(key=lambda t: t.period / max(1, t.sets))

    def best_periodic() -> up.PeriodicTile | None:
        return per_tiles[0] if per_tiles else None

    def periodic_rho(pt: up.PeriodicTile) -> float:
        return (pt.sets * set_area) / (max(1e-6, pt.period) * width)

    def best_flat_rho() -> float:
        top = lib_all.top_tiles(1, distinct_sets_first=False)
        if not top:
            return 0.0
        t = top[0]
        return (t.sets * set_area) / (max(1e-6, chain.self_pitch(t)) * width)

    def pick_rem_candidates(t_best: tv2.Tile, exclude: set[int] | None = None) -> list[int]:
        ex = exclude or set()
        k_b = t_best.sets
        pitch_m = chain.self_pitch(t_best)
        q_fit = max(0, int((length - t_best.extent) // max(1e-6, pitch_m)) + 1)
        target_n = inc.best_n + 1
        out: list[int] = []
        for reps in (q_fit, q_fit - 1, q_fit - 2):
            need = target_n - reps * k_b
            if 1 <= need <= ub and need * per_set <= 155 and need not in ex and need not in out:
                out.append(need)
        return out

    def best_overall_entry(target_n: int) -> tuple[float, list[tv2.Tile], list[float], list[int], str] | None:
        cands = [x for x in (best_strip_all.get(target_n), best_strip_disc.get(target_n)) if x is not None]
        return min(cands, key=lambda x: x[0]) if cands else None

    def evaluate_periodic_direct(stage_tag: str) -> None:
        """Check if raw unrolled Periodic-X already fits <= L for inc.best_n + 1."""
        bp = best_periodic()
        if bp is None:
            return
        while inc.best_n < ub:
            tn = inc.best_n + 1
            q = tn // bp.sets
            rem = tn % bp.sets
            if q < 2:
                break
            rem_t = lib_all.best_for(rem) if rem > 0 else None
            if rem > 0 and rem_t is None:
                break
            unr_tile, info = up.unroll_to_target_tile(bp, pieces, target_n=tn, policy=policy, rem_tile=rem_t)
            info.pop("copies", None)
            if unr_tile.extent <= length - tv2.EPSILON:
                if inc.try_adopt(unr_tile.variants[0], f"per_direct_{stage_tag}"):
                    continue
            prev = best_strip_all.get(tn)
            if prev is None or unr_tile.extent < prev[0] - 1e-3:
                best_strip_all[tn] = (unr_tile.extent, [unr_tile], [0.0], [0], f"per_unr_{stage_tag}")
            break

    def evaluate_dp(stage_tag: str) -> None:
        pool_all = lib_all.active_pool(max_total=16)
        dp_all = chain.dp_global(pool_all, ub)
        for m in sorted(dp_all.keys(), reverse=True):
            used, seq_t, seq_o, seq_v = dp_all[m]
            if m > inc.best_n and used <= length - tv2.EPSILON:
                doc = tv2.combine_chain_to_contest(seq_t, seq_o, seq_v, pieces)
                if inc.try_adopt(doc, f"dp_{stage_tag}"):
                    break

        pool_disc = lib_disc.active_pool(max_total=12)
        dp_disc = chain.dp_global(pool_disc, ub)
        for m in sorted(dp_disc.keys(), reverse=True):
            used, seq_t, seq_o, seq_v = dp_disc[m]
            if m > inc.best_n and used <= length - tv2.EPSILON:
                doc = tv2.combine_chain_to_contest(seq_t, seq_o, seq_v, pieces)
                if inc.try_adopt(doc, f"dpd_{stage_tag}"):
                    break

        for m in (inc.best_n + 1, inc.best_n + 2):
            if m in dp_all:
                used, seq_t, seq_o, seq_v = dp_all[m]
                prev = best_strip_all.get(m)
                if prev is None or used < prev[0] - 1e-3:
                    best_strip_all[m] = (used, seq_t, seq_o, seq_v, f"all_{stage_tag}")
            if m in dp_disc:
                used, seq_t, seq_o, seq_v = dp_disc[m]
                prev = best_strip_disc.get(m)
                if prev is None or used < prev[0] - 1e-3:
                    best_strip_disc[m] = (used, seq_t, seq_o, seq_v, f"disc_{stage_tag}")

        evaluate_periodic_direct(stage_tag)

        nxt_a = best_strip_all.get(inc.best_n + 1)
        nxt_d = best_strip_disc.get(inc.best_n + 1)
        nxt_best = min(
            [v for v in (nxt_a[0] if nxt_a else None, nxt_d[0] if nxt_d else None) if v is not None],
            default=None,
        )
        bp = best_periodic()
        logger.log(
            "dp_eval",
            stage=stage_tag,
            best_n=inc.best_n,
            pool_all=len(pool_all),
            pool_disc=len(pool_disc),
            per_rho=round(periodic_rho(bp), 5) if bp else None,
            flat_rho=round(best_flat_rho(), 5),
            next_n=inc.best_n + 1,
            next_len=round(nxt_best, 2) if nxt_best is not None else None,
            next_src=nxt_a[4] if (nxt_a and nxt_a[0] == nxt_best) else (nxt_d[4] if nxt_d else None),
        )

    # ------------------------------------------------------------------
    # Quick 1-kit safety baseline (<= 3s)
    # ------------------------------------------------------------------
    if rem_s() > 10.0:
        t_quick = tv2.build_tile_spyrrow(
            spyrrow_mod,
            data,
            pieces,
            _whole_counts(1),
            sets=1,
            seconds=min(3, max(1, int(rem_s() * 0.04))),
            seed=next(seeds),
            workers=workers,
            policy=policy,
            validate_fn=validate_layout,
            separation=tv2.SEPARATION_BUILD,
            tag="quick1",
        )
        if t_quick is not None:
            add_discrete(t_quick)
            evaluate_dp("quick1")
            if inc.best_n >= ub:
                logger.log("done", reason="reached_ub_quick1", best_n=inc.best_n)
                return

    # ------------------------------------------------------------------
    # Phase 1A (~3-68s, 65s x 3 CPUs): Hybrid Scout!
    #   When k_per is eligible: [Flat guess, Flat k_alt, Periodic-X k_per].
    #   Otherwise: original 3-size Flat [guess, k_hi, k_lo].
    # ------------------------------------------------------------------
    p1a_sec = min(65, max(15, int(budget_s * 0.217)))
    p1a_built: list[tv2.Tile] = []
    if rem_s(squeeze_deadline) >= p1a_sec + 30.0:
        k_hi = min(ub, guess + 1)
        k_lo = max(1, guess - 1) if guess > 1 else min(ub, guess + 2)
        if k_per is not None and workers >= 3:
            k_alt = k_lo if k_lo != guess else k_hi
            flat_sizes = [guess, k_alt]
            jobs_p1a = [
                (
                    lambda k=k_sz, s=next(seeds), i=idx: (
                        "flat",
                        tv2.build_tile_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            _whole_counts(k),
                            sets=k,
                            seconds=p1a_sec,
                            seed=s,
                            workers=1,
                            policy=policy,
                            validate_fn=validate_layout,
                            separation=tv2.SEPARATION_BUILD,
                            tag=f"p1a_k{k}_c{i}",
                        ),
                    )
                )
                for idx, k_sz in enumerate(flat_sizes)
            ]
            sv_per = next(seeds)
            jobs_p1a.append(
                lambda k=k_per, s=sv_per: (
                    "per",
                    up.build_periodic_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(k),
                        sets=k,
                        seconds=p1a_sec,
                        seed=s,
                        workers=1,
                        policy=policy,
                        tag=f"p1a_per_k{k}",
                    ),
                )
            )
            for kind, res in tv2.run_parallel_jobs(jobs_p1a):
                if res is None:
                    continue
                if kind == "flat":
                    p1a_built.append(res)
                    add_discrete(res)
                else:
                    add_periodic(res)
        else:
            p1a_sizes = [guess]
            if workers >= 2:
                p1a_sizes.append(k_hi if k_hi != guess else guess)
            if workers >= 3:
                p1a_sizes.append(k_lo if k_lo not in p1a_sizes else guess)
            jobs_p1a = [
                (
                    lambda k=k_sz, s=next(seeds), i=idx: tv2.build_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(k),
                        sets=k,
                        seconds=p1a_sec,
                        seed=s,
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        separation=tv2.SEPARATION_BUILD,
                        tag=f"p1a_k{k}_c{i}",
                    )
                )
                for idx, k_sz in enumerate(p1a_sizes)
            ]
            for t in tv2.run_parallel_jobs(jobs_p1a):
                if t is not None:
                    p1a_built.append(t)
                    add_discrete(t)

        bp = best_periodic()
        logger.log(
            "phase1a_done",
            sec=p1a_sec,
            built_flat=len(p1a_built),
            per_period=round(bp.period, 2) if bp else None,
            per_rho=round(periodic_rho(bp), 5) if bp else None,
            lib_disc=lib_disc.summary(),
        )
        evaluate_dp("p1a")
        if inc.best_n >= ub:
            logger.log("done", reason="reached_ub_p1a", best_n=inc.best_n)
            return

    # ------------------------------------------------------------------
    # Phase 1B (~68-96s, 28s x 3 CPUs): Hybrid Post-Squeeze Screening!
    # ------------------------------------------------------------------
    p1b_sec = min(28, max(8, int(budget_s * 0.093)))
    if can_squeeze and (p1a_built or per_tiles) and rem_s(squeeze_deadline) >= p1b_sec + 30.0:
        bp1 = best_periodic()
        n_flat_1b = workers - (1 if bp1 is not None and workers >= 2 else 0)
        targets_1b = lib_disc.top_tiles(n_flat_1b, distinct_sets_first=True)
        jobs_p1b = []
        for idx, tile in enumerate(targets_1b):
            sv = next(seeds)
            jobs_p1b.append(
                lambda t=tile, s=sv, i=idx: (
                    "flat",
                    tv2.squeeze_placed_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        t.placed[0],
                        t.extent,
                        t.counts,
                        sets=t.sets,
                        seconds=p1b_sec,
                        seed=s,
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        start_relief=t.relief,
                        exploration_s=2,
                        tag=f"p1b_sq_k{t.sets}_i{i}",
                    ),
                )
            )
        if bp1 is not None:
            sv_p = next(seeds)
            jobs_p1b.append(
                lambda pt=bp1, s=sv_p: (
                    "per",
                    up.squeeze_periodic_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        pt,
                        seconds=p1b_sec,
                        seed=s,
                        workers=1,
                        policy=policy,
                        exploration_s=2,
                        tag=f"p1b_per_sq_k{pt.sets}",
                    ),
                )
            )
        for kind, res in tv2.run_parallel_jobs(jobs_p1b):
            if res is None:
                continue
            if kind == "flat":
                add_continuous(res)
            else:
                add_periodic(res)

        bp = best_periodic()
        logger.log(
            "phase1b_done",
            sec=p1b_sec,
            per_period=round(bp.period, 2) if bp else None,
            per_rho=round(periodic_rho(bp), 5) if bp else None,
            flat_rho=round(best_flat_rho(), 5),
            lib_all=lib_all.summary(),
        )
        evaluate_dp("p1b")
        if inc.best_n >= ub:
            logger.log("done", reason="reached_ub_p1b", best_n=inc.best_n)
            return

    # ------------------------------------------------------------------
    # Phase 2 (~96-176s, 80s x 3 CPUs): Gated Adaptive Champion Allocation!
    # ------------------------------------------------------------------
    p2_sec = min(80, max(24, int(budget_s * 0.267)))
    top_a = lib_all.top_tiles(3, distinct_sets_first=True)
    bp = best_periodic()
    flat_next_entry = best_strip_all.get(inc.best_n + 1)
    flat_next_len = flat_next_entry[0] if flat_next_entry is not None else math.inf
    per_competitive = (
        k_per is not None
        and bp is not None
        and periodic_rho(bp) >= best_flat_rho() + float(prof["p2_gate_pp"])
        and flat_next_len > length + float(prof["p2_flat_guard_mm"])
    )

    if top_a and rem_s(squeeze_deadline) >= p2_sec + 36.0:
        t1 = top_a[0]
        t2 = top_a[1] if len(top_a) >= 2 else t1
        k1 = t1.sets

        if per_competitive and workers >= 3:
            rem_per = (inc.best_n + 1) % k_per
            need_per_rem = rem_per > 0 and (lib_all.best_for(rem_per) is None)
            p2_per_mode = str(prof["p2_per_mode"])

            if p2_per_mode == "3cpu":
                # V2C: Full 3-CPU Periodic-X Champion (just like POC-1 set_000850 89.64%!)
                rem_t_budget = 0
                if need_per_rem:
                    rem_t_budget = 14
                    tr = tv2.build_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(rem_per),
                        sets=rem_per,
                        seconds=rem_t_budget,
                        seed=next(seeds),
                        workers=workers,
                        policy=policy,
                        validate_fn=validate_layout,
                        separation=tv2.SEPARATION_BUILD,
                        tag=f"p2_3cpu_rem_k{rem_per}",
                    )
                    add_discrete(tr)
                per_tot = max(24, p2_sec - rem_t_budget)
                b_sec = int(per_tot * 0.68)
                sq_sec = max(8, per_tot - b_sec - 1)
                pd = up.build_periodic_tile_spyrrow(
                    spyrrow_mod,
                    data,
                    pieces,
                    _whole_counts(k_per),
                    sets=k_per,
                    seconds=b_sec,
                    seed=next(seeds),
                    workers=workers,
                    policy=policy,
                    tag=f"p2_3cpu_per_d_k{k_per}",
                )
                add_periodic(pd)
                sq_target = pd if (pd is not None and (bp is None or pd.period <= bp.period * 1.015)) else bp
                if sq_target is not None:
                    psq = up.squeeze_periodic_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        sq_target,
                        seconds=sq_sec,
                        seed=next(seeds),
                        workers=workers,
                        policy=policy,
                        exploration_s=3,
                        tag=f"p2_3cpu_per_sq_k{k_per}",
                    )
                    add_periodic(psq)
            elif p2_per_mode == "2x1cpu":
                # V2B: 2 parallel 1-CPU Periodic-X workers (seed2 of k_per + alternate k_per2/seed3) + 1-CPU Flat support!
                k_per2 = k_per + 1 if ((k_per + 1) * per_set <= 68 and (ub // (k_per + 1)) >= 4) else k_per

                def _p2_1cpu_per(k_sz: int, tag_suffix: str) -> list[up.PeriodicTile]:
                    out_p: list[up.PeriodicTile] = []
                    b_sec = int(p2_sec * 0.68)
                    sq_sec = max(8, p2_sec - b_sec - 1)
                    pd = up.build_periodic_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(k_sz),
                        sets=k_sz,
                        seconds=b_sec,
                        seed=next(seeds),
                        workers=1,
                        policy=policy,
                        tag=f"p2_per_{tag_suffix}_d_k{k_sz}",
                    )
                    if pd is not None:
                        out_p.append(pd)
                        psq = up.squeeze_periodic_tile_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            pd,
                            seconds=sq_sec,
                            seed=next(seeds),
                            workers=1,
                            policy=policy,
                            exploration_s=3,
                            tag=f"p2_per_{tag_suffix}_sq_k{k_sz}",
                        )
                        if psq is not None:
                            out_p.append(psq)
                    return out_p

                def _p2_1cpu_flat_sup_b() -> tuple[list[tv2.Tile], list[tv2.Tile]]:
                    d_out: list[tv2.Tile] = []
                    c_out: list[tv2.Tile] = []
                    rk = rem_per if need_per_rem else k1
                    b_f = int(p2_sec * 0.68)
                    s_f = max(5, p2_sec - b_f - 1)
                    tf = tv2.build_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(rk),
                        sets=rk,
                        seconds=b_f,
                        seed=next(seeds),
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        separation=tv2.SEPARATION_BUILD,
                        tag=f"p2b_flat_d_k{rk}",
                    )
                    if tf is not None:
                        d_out.append(tf)
                        tsf = tv2.squeeze_placed_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            tf.placed[0],
                            tf.extent,
                            tf.counts,
                            sets=rk,
                            seconds=s_f,
                            seed=next(seeds),
                            workers=1,
                            policy=policy,
                            validate_fn=validate_layout,
                            start_relief=tf.relief,
                            exploration_s=2,
                            tag=f"p2b_flat_sq_k{rk}",
                        )
                        if tsf is not None:
                            c_out.append(tsf)
                    return d_out, c_out

                res_b = tv2.run_parallel_jobs([
                    lambda: _p2_1cpu_per(k_per, "s2"),
                    lambda: _p2_1cpu_per(k_per2, "alt"),
                    _p2_1cpu_flat_sup_b,
                ])
                for r_p in (res_b[0], res_b[1]):
                    if r_p:
                        for pt in r_p:
                            add_periodic(pt)
                if res_b[2]:
                    for td in res_b[2][0]:
                        add_discrete(td)
                    for tc in res_b[2][1]:
                        add_continuous(tc)
            else:
                # V2A / V2D: 1x2-CPU deep Periodic-X + 1-CPU Flat remainder & champion backup!
                def _p2_2cpu_deep_periodic() -> list[up.PeriodicTile]:
                    out_p: list[up.PeriodicTile] = []
                    b_sec = int(p2_sec * 0.70)
                    sq_sec = max(8, p2_sec - b_sec - 1)
                    pd = up.build_periodic_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(k_per),
                        sets=k_per,
                        seconds=b_sec,
                        seed=next(seeds),
                        workers=min(2, workers),
                        policy=policy,
                        tag=f"p2_2cpu_per_d_k{k_per}",
                    )
                    if pd is not None:
                        out_p.append(pd)
                    sq_target = pd if (pd is not None and (bp is None or pd.period <= bp.period * 1.015)) else bp
                    if sq_target is not None:
                        psq = up.squeeze_periodic_tile_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            sq_target,
                            seconds=sq_sec,
                            seed=next(seeds),
                            workers=min(2, workers),
                            policy=policy,
                            exploration_s=3,
                            tag=f"p2_2cpu_per_sq_k{k_per}",
                        )
                        if psq is not None:
                            out_p.append(psq)
                    return out_p

                def _p2_1cpu_flat_support() -> tuple[list[tv2.Tile], list[tv2.Tile]]:
                    d_out: list[tv2.Tile] = []
                    c_out: list[tv2.Tile] = []
                    rem_budget = p2_sec
                    if need_per_rem:
                        r_sec = min(28, int(p2_sec * 0.35))
                        b_r = int(r_sec * 0.65)
                        tr = tv2.build_tile_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            _whole_counts(rem_per),
                            sets=rem_per,
                            seconds=b_r,
                            seed=next(seeds),
                            workers=1,
                            policy=policy,
                            validate_fn=validate_layout,
                            separation=tv2.SEPARATION_BUILD,
                            tag=f"p2_per_rem_d_k{rem_per}",
                        )
                        if tr is not None:
                            d_out.append(tr)
                            if r_sec - b_r - 1 >= 5:
                                tsr = tv2.squeeze_placed_spyrrow(
                                    spyrrow_mod,
                                    data,
                                    pieces,
                                    tr.placed[0],
                                    tr.extent,
                                    tr.counts,
                                    sets=rem_per,
                                    seconds=r_sec - b_r - 1,
                                    seed=next(seeds),
                                    workers=1,
                                    policy=policy,
                                    validate_fn=validate_layout,
                                    start_relief=tr.relief,
                                    exploration_s=2,
                                    tag=f"p2_per_rem_sq_k{rem_per}",
                                )
                                if tsr is not None:
                                    c_out.append(tsr)
                        rem_budget = max(12, p2_sec - r_sec - 1)

                    b_f = int(rem_budget * 0.68)
                    s_f = max(5, rem_budget - b_f - 1)
                    tf = tv2.build_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(k1),
                        sets=k1,
                        seconds=b_f,
                        seed=next(seeds),
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        separation=tv2.SEPARATION_BUILD,
                        tag=f"p2_flat_sup_d_k{k1}",
                    )
                    if tf is not None:
                        d_out.append(tf)
                        tsf = tv2.squeeze_placed_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            tf.placed[0],
                            tf.extent,
                            tf.counts,
                            sets=k1,
                            seconds=s_f,
                            seed=next(seeds),
                            workers=1,
                            policy=policy,
                            validate_fn=validate_layout,
                            start_relief=tf.relief,
                            exploration_s=2,
                            tag=f"p2_flat_sup_sq_k{k1}",
                        )
                        if tsf is not None:
                            c_out.append(tsf)
                    return d_out, c_out

                res_p2 = tv2.run_parallel_jobs([_p2_2cpu_deep_periodic, _p2_1cpu_flat_support])
                if res_p2[0]:
                    for pt in res_p2[0]:
                        add_periodic(pt)
                if res_p2[1]:
                    for td in res_p2[1][0]:
                        add_discrete(td)
                    for tc in res_p2[1][1]:
                        add_continuous(tc)

            bp = best_periodic()
            logger.log(
                "phase2_done",
                mode=f"periodic_champion_{p2_per_mode}",
                sec=p2_sec,
                k_per=k_per,
                per_period=round(bp.period, 2) if bp else None,
                per_rho=round(periodic_rho(bp), 5) if bp else None,
                flat_rho=round(best_flat_rho(), 5),
                lib_all=lib_all.summary(),
            )
        else:
            # Flat-Wall Champion Mode (exact BOLT-Z Final Phase 2 — zero regression!)
            rems = pick_rem_candidates(t1, exclude=set())
            rem_missing = [r for r in rems if lib_all.best_for(r) is None]
            rem_k = rems[0] if rems else t2.sets
            t_rem = lib_all.best_for(rem_k) or t2
            rem_k = t_rem.sets

            k_fused = 2 * k1
            can_fuse_2k = can_squeeze and (k_fused <= ub and k_fused * per_set <= 185)
            k_tail = k1 + rem_k
            can_fuse_tail = can_squeeze and (k_tail <= ub and k_tail != k_fused and k_tail * per_set <= 185)

            def _p2_2cpu_deep_k1() -> tuple[list[tv2.Tile], list[tv2.Tile]]:
                d_out: list[tv2.Tile] = []
                c_out: list[tv2.Tile] = []
                b_sec = int(p2_sec * 0.74) if can_squeeze else p2_sec
                sq_sec = max(0, p2_sec - b_sec - 1)
                td = tv2.build_tile_spyrrow(
                    spyrrow_mod,
                    data,
                    pieces,
                    _whole_counts(k1),
                    sets=k1,
                    seconds=b_sec,
                    seed=next(seeds),
                    workers=min(2, workers),
                    policy=policy,
                    validate_fn=validate_layout,
                    separation=tv2.SEPARATION_BUILD,
                    tag=f"p2_2cpu_d_k{k1}",
                )
                if td is not None:
                    d_out.append(td)
                    if can_squeeze and sq_sec >= 6:
                        tsq = tv2.squeeze_placed_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            td.placed[0],
                            td.extent,
                            td.counts,
                            sets=k1,
                            seconds=sq_sec,
                            seed=next(seeds),
                            workers=min(2, workers),
                            policy=policy,
                            validate_fn=validate_layout,
                            start_relief=td.relief,
                            exploration_s=3,
                            tag=f"p2_2cpu_sq_k{k1}",
                        )
                        if tsq is not None:
                            c_out.append(tsq)
                return d_out, c_out

            def _p2_1cpu_fused_and_tail() -> tuple[list[tv2.Tile], list[tv2.Tile]]:
                d_out: list[tv2.Tile] = []
                c_out: list[tv2.Tile] = []
                f_sec = int(p2_sec * 0.59)
                t_sec = max(10, p2_sec - f_sec - 1)

                if can_fuse_2k:
                    cands = lib_all.by_sets.get(k1, [t1])[:3]
                    fused = tv2.best_pair_fusion(cands, cands, pieces, width, policy, total_sets=k_fused, tag=f"f2k_{k_fused}")
                    sq_f = tv2.squeeze_placed_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        fused.placed[0],
                        fused.extent,
                        fused.counts,
                        sets=k_fused,
                        seconds=f_sec,
                        seed=next(seeds),
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        start_relief=fused.relief,
                        exploration_s=3,
                        tag=f"fused_sq_{k_fused}",
                    )
                    if sq_f is not None:
                        c_out.append(sq_f)
                elif can_squeeze:
                    sq_ex = tv2.squeeze_placed_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        t1.placed[0],
                        t1.extent,
                        t1.counts,
                        sets=k1,
                        seconds=f_sec,
                        seed=next(seeds),
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        start_relief=t1.relief,
                        exploration_s=4,
                        custom_overrides=tv2.SQUEEZE_OVERRIDES_EXPLORE,
                        tag=f"p2_exsq_k{k1}",
                    )
                    if sq_ex is not None:
                        c_out.append(sq_ex)

                if rem_missing:
                    rk = rem_missing[0]
                    b_r = int(t_sec * 0.65) if can_squeeze else t_sec
                    tr = tv2.build_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(rk),
                        sets=rk,
                        seconds=b_r,
                        seed=next(seeds),
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        separation=tv2.SEPARATION_BUILD,
                        tag=f"p2_rem_d_k{rk}",
                    )
                    if tr is not None:
                        d_out.append(tr)
                        if can_squeeze and t_sec - b_r - 1 >= 5:
                            tsr = tv2.squeeze_placed_spyrrow(
                                spyrrow_mod,
                                data,
                                pieces,
                                tr.placed[0],
                                tr.extent,
                                tr.counts,
                                sets=rk,
                                seconds=t_sec - b_r - 1,
                                seed=next(seeds),
                                workers=1,
                                policy=policy,
                                validate_fn=validate_layout,
                                start_relief=tr.relief,
                                exploration_s=2,
                                tag=f"p2_rem_sq_k{rk}",
                            )
                            if tsr is not None:
                                c_out.append(tsr)
                elif can_fuse_tail:
                    c1 = lib_all.by_sets.get(k1, [t1])[:2]
                    cr = lib_all.by_sets.get(rem_k, [t_rem])[:2]
                    ft = tv2.best_pair_fusion(c1, cr, pieces, width, policy, total_sets=k_tail, tag=f"ftail_{k_tail}")
                    sq_t = tv2.squeeze_placed_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        ft.placed[0],
                        ft.extent,
                        ft.counts,
                        sets=k_tail,
                        seconds=t_sec,
                        seed=next(seeds),
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        start_relief=ft.relief,
                        exploration_s=2,
                        tag=f"tail_sq_{k_tail}",
                    )
                    if sq_t is not None:
                        c_out.append(sq_t)
                return d_out, c_out

            jobs_p2 = [_p2_2cpu_deep_k1, _p2_1cpu_fused_and_tail] if workers >= 3 else [_p2_2cpu_deep_k1]
            for pair in tv2.run_parallel_jobs(jobs_p2):
                if not pair:
                    continue
                for td in pair[0]:
                    add_discrete(td)
                for tc in pair[1]:
                    add_continuous(tc)

            logger.log(
                "phase2_done",
                mode="flat_champion",
                sec=p2_sec,
                k1=k1,
                lib_all=lib_all.summary(),
            )

        evaluate_dp("p2")
        if inc.best_n >= ub:
            logger.log("done", reason="reached_ub_p2", best_n=inc.best_n)
            return

    # ------------------------------------------------------------------
    # Phase 3 (~176-290s, 114 FULL SECONDS, 3 CPUs): TRIPLE-TRACK COMPLETION!
    #   Track P (Periodic-X + Pinned-Core End-Cap Flattening) -> Track B -> Track A -> Rescue!
    # ------------------------------------------------------------------
    tried_per: dict[int, float] = {}
    tried_all: dict[int, float] = {}
    tried_disc: dict[int, float] = {}
    rescue_cnt: dict[int, int] = {}
    p3_iter = 0

    while rem_s(squeeze_deadline) >= 11.0 and inc.best_n < ub:
        p3_iter += 1
        target_n = inc.best_n + 1

        # Step 3.0: Track P — Gated Periodic-X Unroll + Parallel Pinned-Core End-Cap Flattening (+ Wider 2nd Pass!)
        bp = best_periodic()
        cur_best_flat = best_strip_all.get(target_n)
        cur_flat_len = cur_best_flat[0] if cur_best_flat is not None else math.inf
        if (
            can_squeeze
            and bp is not None
            and (target_n // bp.sets) >= 4
            and bp.period < tried_per.get(target_n, math.inf) - 0.05
            and rem_s(squeeze_deadline) >= 22.0
        ):
            q_p = target_n // bp.sets
            r_p = target_n % bp.sets
            rem_t = lib_all.best_for(r_p) if r_p > 0 else None
            est_rem = (r_p * set_area) / (width * max(0.80, periodic_rho(bp) - 0.03)) if r_p > 0 else 0.0
            raw_core_est = q_p * bp.period + (rem_t.extent if rem_t is not None else est_rem)
            tried_per[target_n] = bp.period
            core_margin = float(prof["p3_core_margin_mm"])
            if raw_core_est <= length * PERIODIC_REACH and raw_core_est < cur_flat_len - core_margin:
                if r_p > 0 and rem_t is None and rem_s(squeeze_deadline) >= 34.0:
                    rt_b = tv2.build_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(r_p),
                        sets=r_p,
                        seconds=12,
                        seed=next(seeds),
                        workers=workers,
                        policy=policy,
                        validate_fn=validate_layout,
                        tag=f"p3_per_rem_k{r_p}",
                    )
                    if rt_b is not None:
                        add_discrete(rt_b)
                        rem_t = rt_b

                if r_p == 0 or rem_t is not None:
                    unr_tile, unr_info = up.unroll_to_target_tile(
                        bp, pieces, target_n=target_n, policy=policy, rem_tile=rem_t
                    )
                    copies = unr_info.pop("copies", None)
                    pin_sec = int(min(int(prof["p3_pin_sec"]), max(14, rem_s(squeeze_deadline) * 0.25)))
                    pin_tile, pin_info = (
                        up.pinned_core_endcap_flatten(
                            spyrrow_mod,
                            data,
                            pieces,
                            bp,
                            copies,
                            target_n=target_n,
                            seconds=pin_sec,
                            workers=workers,
                            seed=next(seeds),
                            policy=policy,
                            validate_fn=validate_layout,
                            rem_tile=rem_t,
                            cap_bump=0,
                        )
                        if copies is not None
                        else (None, {"ok": False})
                    )
                    best_p_tile = pin_tile if (pin_tile is not None and pin_tile.extent < unr_tile.extent) else unr_tile

                    # 2nd Wider Pinned-Cap Pass (`cap_bump=1`) when razor-close to 6000 mm!
                    pin2_len = None
                    if (
                        copies is not None
                        and len(copies) >= 6
                        and length < best_p_tile.extent <= length + float(prof["p3_wider_cap_thresh_mm"])
                        and rem_s(squeeze_deadline) >= int(prof["p3_wider_cap_sec"]) + 16.0
                    ):
                        pin2_sec = int(prof["p3_wider_cap_sec"])
                        pin2_tile, _ = up.pinned_core_endcap_flatten(
                            spyrrow_mod,
                            data,
                            pieces,
                            bp,
                            copies,
                            target_n=target_n,
                            seconds=pin2_sec,
                            workers=workers,
                            seed=next(seeds),
                            policy=policy,
                            validate_fn=validate_layout,
                            rem_tile=rem_t,
                            cap_bump=1,
                        )
                        if pin2_tile is not None:
                            pin2_len = round(pin2_tile.extent, 2)
                            if pin2_tile.extent < best_p_tile.extent - 0.02:
                                best_p_tile = pin2_tile

                    logger.log(
                        "phase3_track_p",
                        iter=p3_iter,
                        target_n=target_n,
                        k_per=bp.sets,
                        period=round(bp.period, 2),
                        per_rho=round(periodic_rho(bp), 5),
                        unroll_len=round(unr_tile.extent, 2),
                        pincap_len=round(pin_tile.extent, 2) if pin_tile is not None else None,
                        pincap2_len=pin2_len,
                        pincap_ok=bool(pin_info.get("ok")),
                        pin_sec=pin_sec,
                    )
                    if best_p_tile.extent <= length - tv2.EPSILON:
                        if inc.try_adopt(best_p_tile.variants[0], f"p3_track_p_{p3_iter}"):
                            if inc.best_n >= ub:
                                logger.log("done", reason="reached_ub_p3p", best_n=inc.best_n)
                                return
                            continue
                    prev_a = best_strip_all.get(target_n)
                    if prev_a is None or best_p_tile.extent < prev_a[0] - 0.02:
                        best_strip_all[target_n] = (
                            best_p_tile.extent,
                            [best_p_tile],
                            [0.0],
                            [0],
                            f"p3_tp_{p3_iter}",
                        )

        # Step 3.1: Track B+Fused (OR Track P Pinned-Cap winner!) Seam-Melt + whole_fwd + 180-deg rev!
        e_all = best_strip_all.get(target_n)
        if (
            can_squeeze
            and e_all is not None
            and e_all[0] <= length * SQUEEZE_REACH_ALL
            and e_all[0] < tried_all.get(target_n, math.inf) - 1.5
            and rem_s(squeeze_deadline) >= 14.0
        ):
            cur_len, cur_t, cur_o, cur_v, src_tag = e_all
            tried_all[target_n] = cur_len
            tb_dl_perf = min(squeeze_deadline, time.monotonic() + 38.0) + mono_to_perf
            new_len, new_t, new_o, new_v, tr = tv2.track_b_seam_squeeze(
                spyrrow_mod,
                data,
                pieces,
                cur_t,
                cur_o,
                cur_v,
                target_n=target_n,
                workers=workers,
                deadline=tb_dl_perf,
                policy=policy,
                validate_fn=validate_layout,
                seed_iter=seeds,
            )
            logger.log(
                "phase3_track_b",
                iter=p3_iter,
                target_n=target_n,
                src=src_tag,
                init_tiles=len(cur_t),
                before=round(cur_len, 2),
                after=round(new_len, 2),
                stages=tr,
            )
            if new_len < cur_len - 0.02:
                best_strip_all[target_n] = (new_len, new_t, new_o, new_v, f"p3_tb_{p3_iter}")
            if new_len <= length - tv2.EPSILON:
                doc = tv2.combine_chain_to_contest(new_t, new_o, new_v, pieces)
                if inc.try_adopt(doc, f"p3_track_b_{p3_iter}"):
                    if inc.best_n >= ub:
                        logger.log("done", reason="reached_ub_p3b", best_n=inc.best_n)
                        return
                    continue

        # Step 3.2: Track A Pure-Discrete Unlocked Cumulative Group Squeeze!
        # Skip hopeless Track A if best_strip_all is ALREADY razor-close (<= +15 mm) while disc is > +80 mm!
        e_disc = best_strip_disc.get(target_n)
        e_all_check = best_strip_all.get(target_n)
        skip_disc_for_razor = (
            e_all_check is not None
            and e_all_check[0] <= length + 15.0
            and e_disc is not None
            and e_disc[0] > length + 80.0
        )
        rem_b = rem_s(squeeze_deadline)
        if (
            can_squeeze
            and not skip_disc_for_razor
            and e_disc is not None
            and e_disc[0] <= length * SQUEEZE_REACH_DISC
            and e_disc[0] < tried_disc.get(target_n, math.inf) - 2.0
            and rem_b >= 16.0
        ):
            cur_len, cur_t, cur_o, cur_v, src_tag = e_disc
            tried_disc[target_n] = cur_len
            e_all_now = best_strip_all.get(target_n)
            reserve_res = 18.0 if (e_all_now is not None and e_all_now[0] <= length + 35.0) else 0.0
            ta_cap = max(26.0, min(52.0, rem_b - reserve_res))
            ta_dl_perf = min(squeeze_deadline, time.monotonic() + ta_cap) + mono_to_perf
            new_len, new_t, new_o, new_v, tr = tv2.tree_seam_melt_squeeze(
                spyrrow_mod,
                data,
                pieces,
                cur_t,
                cur_o,
                cur_v,
                target_n=target_n,
                workers=workers,
                deadline=ta_dl_perf,
                policy=policy,
                validate_fn=validate_layout,
                seed_iter=seeds,
            )
            logger.log(
                "phase3_track_a",
                iter=p3_iter,
                target_n=target_n,
                src=src_tag,
                init_tiles=len(cur_t),
                before=round(cur_len, 2),
                after=round(new_len, 2),
                stages=tr,
            )
            if new_len < cur_len - 0.02:
                best_strip_disc[target_n] = (new_len, new_t, new_o, new_v, f"p3_ta_{p3_iter}")
                prev_a = best_strip_all.get(target_n)
                if prev_a is None or new_len < prev_a[0] - 0.02:
                    best_strip_all[target_n] = (new_len, new_t, new_o, new_v, f"p3_ta_{p3_iter}")
            if new_len <= length - tv2.EPSILON:
                doc = tv2.combine_chain_to_contest(new_t, new_o, new_v, pieces)
                if inc.try_adopt(doc, f"p3_track_a_{p3_iter}"):
                    if inc.best_n >= ub:
                        logger.log("done", reason="reached_ub_p3a", best_n=inc.best_n)
                        return
                    continue

        rem_b = rem_s(squeeze_deadline)
        if rem_b < 11.0:
            break

        # Step 3.3: Razor-Fine / Deep Exploration-Boosted 180-deg Rescue on Close Strips (<= +45 mm)!
        best_e = best_overall_entry(target_n)
        rc = rescue_cnt.get(target_n, 0)
        if (
            can_squeeze
            and best_e is not None
            and length < best_e[0] <= length + 45.0
            and rc < 3
            and rem_b >= 11.0
        ):
            rescue_cnt[target_n] = rc + 1
            cur_len, cur_t, cur_o, cur_v, src_tag = best_e
            r_sec = int(min(18, max(8, rem_b - 1.5)))
            rev_flag = (rc % 2 == 0)
            is_razor = (cur_len <= length + 18.0)
            ov_res = SQUEEZE_OVERRIDES_RAZOR if is_razor else tv2.SQUEEZE_OVERRIDES_EXPLORE
            sq_res, out_res = tv2.whole_strip_spyrrow_squeeze(
                spyrrow_mod,
                data,
                pieces,
                cur_t,
                cur_o,
                cur_v,
                target_n=target_n,
                workers=workers,
                seconds=r_sec,
                seed=next(seeds),
                policy=policy,
                validate_fn=validate_layout,
                exploration_s=3,
                custom_overrides=ov_res,
                reverse_strip=rev_flag,
            )
            logger.log(
                "phase3_deep_rescue",
                iter=p3_iter,
                rescue_idx=rc,
                target_n=target_n,
                src=src_tag,
                reverse=rev_flag,
                before=round(cur_len, 2),
                after=round(out_res, 2) if math.isfinite(out_res) else None,
                sec=r_sec,
            )
            if sq_res is not None and out_res < cur_len - 0.02:
                best_strip_all[target_n] = (out_res, [sq_res], [0.0], [0], f"p3_res_{rc}")
                if out_res <= length - tv2.EPSILON:
                    doc = tv2.combine_chain_to_contest([sq_res], [0.0], [0], pieces)
                    if inc.try_adopt(doc, f"p3_rescue_{rc}"):
                        if inc.best_n >= ub:
                            logger.log("done", reason="reached_ub_res", best_n=inc.best_n)
                            return
                        continue
            continue

        # Step 3.4: Multi-Seed Reroll Wave (2 Flat + 1 Periodic if eligible!)
        top_w = lib_all.top_tiles(2, distinct_sets_first=True)
        if not top_w or rem_b < 16.0:
            break
        w_sec = int(min(30, max(12, rem_b - 2.0)))
        k_m = top_w[0].sets
        b_w = int(w_sec * 0.62) if can_squeeze else w_sec
        s_w = max(4, w_sec - b_w - 1)

        def _make_flat_w(k_sz: int, idx: int):
            sb, ssq = next(seeds), next(seeds)

            def _run():
                td = tv2.build_tile_spyrrow(
                    spyrrow_mod,
                    data,
                    pieces,
                    _whole_counts(k_sz),
                    sets=k_sz,
                    seconds=b_w,
                    seed=sb,
                    workers=1,
                    policy=policy,
                    validate_fn=validate_layout,
                    separation=tv2.SEPARATION_BUILD,
                    tag=f"p3w{p3_iter}_d{idx}_k{k_sz}",
                )
                if td is None:
                    return ("flat", None, None)
                tsq = (
                    tv2.squeeze_placed_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        td.placed[0],
                        td.extent,
                        td.counts,
                        sets=k_sz,
                        seconds=s_w,
                        seed=ssq,
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        start_relief=td.relief,
                        exploration_s=2,
                        tag=f"p3w{p3_iter}_sq{idx}_k{k_sz}",
                    )
                    if can_squeeze
                    else None
                )
                return ("flat", td, tsq)

            return _run

        def _make_per_w(k_sz: int):
            sb, ssq = next(seeds), next(seeds)

            def _run():
                pd = up.build_periodic_tile_spyrrow(
                    spyrrow_mod,
                    data,
                    pieces,
                    _whole_counts(k_sz),
                    sets=k_sz,
                    seconds=b_w,
                    seed=sb,
                    workers=1,
                    policy=policy,
                    tag=f"p3w{p3_iter}_per_d_k{k_sz}",
                )
                if pd is None:
                    return ("per", None, None)
                psq = up.squeeze_periodic_tile_spyrrow(
                    spyrrow_mod,
                    data,
                    pieces,
                    pd,
                    seconds=s_w,
                    seed=ssq,
                    workers=1,
                    policy=policy,
                    exploration_s=2,
                    tag=f"p3w{p3_iter}_per_sq_k{k_sz}",
                )
                return ("per", pd, psq)

            return _run

        w_jobs = [_make_flat_w(k_m, 0)]
        if workers >= 2:
            k_alt_w = guess if k_m != guess else (top_w[1].sets if len(top_w) >= 2 else k_m)
            w_jobs.append(_make_flat_w(k_alt_w, 1))
        if workers >= 3:
            if k_per is not None:
                w_jobs.append(_make_per_w(k_per))
            else:
                w_jobs.append(_make_flat_w(k_m, 2))

        for res in tv2.run_parallel_jobs(w_jobs):
            if not res:
                continue
            if res[0] == "flat":
                add_discrete(res[1])
                add_continuous(res[2])
            else:
                add_periodic(res[1])
                add_periodic(res[2])
        evaluate_dp(f"p3w{p3_iter}")

    # ------------------------------------------------------------------
    # Phase 4 (~290-294.5s, <= 4.2s): Coupled Rigid-Body (dx, dy, dtheta) HiGHS SLP Finisher!
    # ------------------------------------------------------------------
    target_n = inc.best_n + 1
    entry_f = best_overall_entry(target_n)
    rem_slp = rem_s(work_deadline)
    if entry_f is not None and length < entry_f[0] <= length + 18.0 and rem_slp >= 1.8 and inc.best_n < ub:
        init_len, seq_t, seq_o, seq_v, src_tag = entry_f
        flat_tuples, _ = tv2.chain_to_placed_tuples(seq_t, seq_o, seq_v, pieces, add_circle_slack=False)
        slp_tuples, slp_ext, slp_st = slp.slp_compact_strip(
            flat_tuples,
            pieces,
            width=float(width),
            target_length=float(length),
            allow_rotation=policy.continuous_allowed,
            max_iters=14,
            time_budget_s=min(4.0, rem_slp - 0.3),
            target_gap=1.0006,
            min_accept_gap=1.0003,
        )
        logger.log(
            "phase4_slp_compact",
            target_n=target_n,
            src=src_tag,
            before=round(init_len, 2),
            after=round(slp_ext, 2),
            stats=slp_st,
        )
        if slp_ext < init_len - 0.01:
            layout_slp, norm_slp, ext_slp, _ = tv2._layout_from_placed_tuples(slp_tuples, pieces)
            if ext_slp <= length - tv2.EPSILON:
                inc.try_adopt(layout_slp, "p4_slp_highs")
            else:
                slp_tile = tv2.Tile(
                    sets=target_n,
                    extent=ext_slp,
                    layout=layout_slp,
                    pieces=pieces,
                    width=width,
                    placed_tuples=norm_slp,
                    allow_180_flip=policy.allow_180_flip,
                    tag="p4_slp",
                )
                best_strip_all[target_n] = (ext_slp, [slp_tile], [0.0], [0], "p4_slp")

    nxt_final = best_overall_entry(inc.best_n + 1)
    bp = best_periodic()
    logger.log(
        "done",
        reason="budget_complete",
        best_n=inc.best_n,
        best_source=inc.best_source,
        best_gap_lb=inc.best_gap_lb,
        best_next_len=round(nxt_final[0], 2) if nxt_final else None,
        per_best_period=round(bp.period, 2) if bp else None,
        per_best_rho=round(periodic_rho(bp), 5) if bp else None,
        wall_s=round(time.monotonic() - T0, 3),
        lib_disc=lib_disc.summary(),
        lib_all=lib_all.summary(),
    )


def main() -> int:
    if len(sys.argv) != 6:
        print("Usage: python trial_periodic.py <input> <output> <events> <budget> <seed>", file=sys.stderr)
        return 2
    inp_path = Path(sys.argv[1]).resolve()
    out_path = Path(sys.argv[2]).resolve()
    events_path = Path(sys.argv[3]).resolve()
    budget_s = float(sys.argv[4])
    seed = int(sys.argv[5])
    mode = os.environ.get("BOLT_ORIENTATION_MODE", "Z")
    variant = os.environ.get("BOLT_PER_VARIANT", "v2a_safe")

    orig_data = load_json_text(inp_path.read_text(encoding="utf-8-sig"))
    logger = EventLogger(events_path)
    solve_bolt_z_periodic(orig_data, out_path, logger, budget_s=budget_s, seed=seed, mode=mode, variant=variant)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
