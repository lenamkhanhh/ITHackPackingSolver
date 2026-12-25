"""BOLT-Z-WALLPAPER — Unified Tri-Symmetry Wallpaper Router (Flat + p1 + p2) + OptCut + ExplPin + Direct Full-n.

4 variants (`BOLT_PER_VARIANT` env var):
  * `wp1_router_base`:          Tri-Symmetry Router (Flat + p1 + p2) + standard Pinned-Cap.
  * `wp2_router_optcut_explpin`:Router + O(N log N) minimax-cut phi* in [0, 2P) for p2 + Explore-Enabled Pinned-Cap.
  * `wp3_router_direct_smalln`: wp2 + Direct Full-n From-Scratch Continuous-360 for small-n (n <= 12, pcs <= 250).
  * `wp4_router_cons_optcut`:   wp2 with stricter +1.00 pp gate (flat_guard=25 mm) for max worst-case safety.

Zero modifications to `checker/checker.py`, `solver/safety.py`, or any tracked file.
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
PER_DIR = SCRIPT_DIR.parent / "periodic_x"
BJ_DIR = SCRIPT_DIR.parent / "bigjump_v3"
FROZEN_DIR = SCRIPT_DIR / "frozen"
PATCHED_DIR = SCRIPT_DIR / "patched"
if not FROZEN_DIR.is_dir():
    FROZEN_DIR = SCRIPT_DIR.parent / "hybrid_v1" / "frozen"
if PATCHED_DIR.is_dir():
    sys.path.insert(0, str(PATCHED_DIR))
for _p in (SCRIPT_DIR, BJ_DIR, PER_DIR, BOLT_DIR, FROZEN_DIR / "checker", FROZEN_DIR / "solver", FROZEN_DIR / "vinh"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from checker import check as checker_check, load_json_text  # noqa: E402
import safety  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

import bigjump_lib as bj  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402
import slp_compact as slp  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402
import wallpaper_lib as wl  # noqa: E402

SQUEEZE_REACH_ALL = 1.045
SQUEEZE_REACH_DISC = 1.055
PERIODIC_REACH = 1.018
BIG_FIRST_MAX_PIECES = 400  # wp22_bigfirst: skip the two-stage solve above this many pieces (target_n * per_set)

SQUEEZE_OVERRIDES_RAZOR = dict(
    expl_step=0.0018,
    cmpr_strikes=2,
    cmpr_iters=16,
    cmpr_step0=0.0005,
    cmpr_step1=0.00001,
    cmpr_decay=0.80,
    cmpr_recover=2,
)

SQUEEZE_OVERRIDES_BOLD_ESCAPE = dict(
    expl_step=0.012,
    cmpr_strikes=3,
    cmpr_iters=18,
    cmpr_step0=0.008,
    cmpr_step1=0.00005,
    cmpr_decay=0.82,
    cmpr_recover=2,
)

VARIANT_PROFILES: dict[str, dict[str, Any]] = {
    "wp1_router_base": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": False,
        "expl_pin": False,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": True,
    },
    "wp2_router_optcut_explpin": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": True,
    },
    "wp3_router_direct_smalln": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": True,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": True,
    },
    "wp4_router_cons_optcut": {
        "gate_pp": 0.0100,
        "flat_guard_mm": 25.0,
        "core_margin_mm": 18.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": True,
    },
    # --- wp2.1 Ablation Suite (cleanfix + rem_tax + multistart + dualwall) ---
    "wp21_cleanfix": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": True,
    },
    "wp21_remtax": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": True,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0040,
        "use_wallpaper": True,
    },
    "wp21_multistart": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": True,
        "p1a_multistart": 2,
        "p2_dual_margin_pp": 0.0040,
        "use_wallpaper": True,
    },
    "wp21_dualwall_p2": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": True,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0100,
        "use_wallpaper": True,
    },
    "wp21_ms_dual": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": True,
        "p1a_multistart": 2,
        "p2_dual_margin_pp": 0.0100,
        "use_wallpaper": True,
    },
    "wp21_flat_only": {
        "gate_pp": 9.9,
        "flat_guard_mm": 9999.0,
        "core_margin_mm": 9999.0,
        "use_optcut": False,
        "expl_pin": False,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": False,
    },
    # --- wp22 Round 2 (research/wp22-opus-r2-bigjump): wp21_cleanfix + Wall Phase-2 remainder rebuild ---
    # Opt-in only: the Flat support CPU builds a `rem_per` tile when the best one is a `quick*` tile (see need_rem_tile).
    "wp22_remfix": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": True,
        "rem_rebuild_quick": True,
    },
    # --- wp22 Round 2: wp21_cleanfix (+ its ExplPin End-Cap) + Cavity Ruin-and-Recreate between Phase 3 and SLP ---
    # Opt-in only. Phase 3 ends wp22_cavity_s + 1 s earlier; result kept only if checker-valid and shorter.
    "wp22_cavity": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 15.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": True,
        "wp22_cavity": True,
        "wp22_cavity_s": 20,
        "wp22_cavity_order": "area_desc",
    },
    # --- wp22 Round 2: wp21_flat_only + Two-Stage Big-First + Small-Pocket-Filler on Phase-1A CPU 2 ---
    # Opt-in only (Mini Garment v2 Group C); replaces Flat(k_lo) when the kit's area spread >= big_first_min_ratio.
    "wp22_bigfirst": {
        "gate_pp": 9.9,
        "flat_guard_mm": 9999.0,
        "core_margin_mm": 9999.0,
        "use_optcut": False,
        "expl_pin": False,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": False,
        "big_first": True,
        "big_first_min_ratio": 10.0,
    },
    # --- wp22 (research/wp22-grain-tilt): wp21_flat_only + grain-tolerance tilt band for Mode B / S ---
    # Every piece may deviate from its grain base angle ({0} in S, {0, 180} in B) by at most `tilt_deg`
    # (discrete grid -t, -t/2, 0, +t/2, +t from OrientationPolicy). Mode Z ignores `tilt_deg`.
    # Only valid if the contest rules allow a grain tolerance; with tilt_deg = 0 it equals wp21_flat_only.
    "wp22_flat_tilt1": {
        "gate_pp": 9.9,
        "flat_guard_mm": 9999.0,
        "core_margin_mm": 9999.0,
        "use_optcut": False,
        "expl_pin": False,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": False,
        "tilt_deg": 1.0,
    },
    "wp22_flat_tilt2": {
        "gate_pp": 9.9,
        "flat_guard_mm": 9999.0,
        "core_margin_mm": 9999.0,
        "use_optcut": False,
        "expl_pin": False,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "use_wallpaper": False,
        "tilt_deg": 2.0,
    },
    # --- wp22_champ_z: tight_y p2 rescue + clean flat_guard + safe_deadline ---
    "wp22_champ_z": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
    },
    # --- wp22_final_z: Unified Mode Z Champion (wp22_champ_z + Opus rem_rebuild_quick for rem=1 families) ---
    "wp22_final_z": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
    },
    # --- wp23_p3smart: wp22_final_z + smart Track-A skip + runner-up symmetry Track-W + tight-margin rescue ---
    "wp23_p3smart": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "smart_track_a": True,
        "dual_wall_track": True,
        "tight_margin_rescue": True,
    },
    # --- wp23_p3smart_dual: wp23_p3smart + Phase-2 dual p1/p2 refinement when |p1 - p2| <= 0.45 pp ---
    "wp23_p3smart_dual": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0045,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "smart_track_a": True,
        "dual_wall_track": True,
        "tight_margin_rescue": True,
    },
    # --- wp23 Round 3 (research/wp23-opus-rust-core): wp22_final_z + Rust warm-start continuous-angle compactor ---
    # Opt-in only. Each Phase 3 iteration first hands a close N+1 strip (L < len <= L + wp23_cc_reach_mm) to
    # `continuous_compact.rs` (cc_mode 2: cheapest cut + local (dx, dy, dθ) sampler) for <= wp23_cc_sec s, while it
    # keeps gaining (> 0.5 mm), at most wp23_cc_max calls per target. Needs the wp23 spyrrow build (`__wp23_cc__`).
    "wp23_cc_z": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "wp23_cc": True,
        "wp23_cc_reach_mm": 60.0,
        "wp23_cc_sec": 18,
        "wp23_cc_max": 6,
    },
    # --- wp23_cc_p33: wp22_final_z + smart Track-A skip + Rust continuous_compact.rs in Step 3.3 (AFTER Track W/B!) ---
    # Fixes Step 3.00 Track W/B starvation seen in wp23-cc-z while keeping the proven 4x-stronger Rust compactor.
    "wp23_cc_p33": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "smart_track_a": True,
        "wp23_cc": True,
        "wp23_cc_stage": "step33",
        "wp23_cc_reach_mm": 50.0,
        "wp23_cc_sec": 18,
        "wp23_cc_max": 2,
    },
    # --- wp23_cc_p33x: wp23_cc_p33 + (1) tight-margin start relief (sep ~1.004 mm) for cc calls on strips <= L+16 mm,
    # (2) Phase 4a: the idle tail before the SLP finisher (<= wp23_cc_final_max_s) goes to one more cc call on a strip
    # <= L + wp23_cc_final_reach_mm; Phase 3 ends wp23_cc_final_reserve_s earlier ONLY while such a strip exists.
    # Opt-in; same Step 3.3 placement and limits as wp23_cc_p33.
    "wp23_cc_p33x": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "smart_track_a": True,
        "wp23_cc": True,
        "wp23_cc_stage": "step33",
        "wp23_cc_reach_mm": 50.0,
        "wp23_cc_sec": 18,
        "wp23_cc_max": 2,
        "wp23_cc_tight_relief": True,
        "wp23_cc_final": True,
        "wp23_cc_final_reach_mm": 60.0,
        "wp23_cc_final_max_s": 12,
        "wp23_cc_final_reserve_s": 8.0,
    },
    # --- wp24_bj_div: wp22_final_z + BJ-2 structural multi-start diversity + BJ-3 area-gated big-set reach + Mode-S flat router ---
    "wp24_bj_div": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "mode_s_flat_only": True,
        "alt_strip_pool": True,
        "adaptive_bigset_reach": True,
    },
    # --- wp25_geonest_unpin: wp22_final_z + GeoNest failure-aware blocker-only local unpin in Step 3.3 ---
    "wp25_geonest_unpin": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "geonest_unpin": True,
        "geonest_reach_mm": 85.0,
        "geonest_max_calls": 2,
        "geonest_sec": 18,
    },
    # --- wp26_fine_angle: wp22_final_z + Phase-1B-guided adaptive fine discrete angles in Phase 2 (Mode Z only) ---
    "wp26_fine_angle": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "fine_angle_p2": True,
    },
    # --- wp26_bs_direct: wp22_final_z + direct full-n / macro-tile / fixed-angle slates for locked Mode B/S ---
    "wp26_bs_direct": {
        "gate_pp": 0.0065,
        "flat_guard_mm": 20.0,
        "core_margin_mm": 45.0,
        "use_optcut": True,
        "expl_pin": True,
        "use_direct_smalln": False,
        "use_rem_tax": False,
        "p1a_multistart": 1,
        "p2_dual_margin_pp": 0.0,
        "tight_y_rescue": True,
        "clean_flat_guard": True,
        "wall_override_pp": 0.020,
        "safe_deadline": True,
        "rem_rebuild_quick": True,
        "bs_direct": True,
    },
}


def strip_family_key(src: str | None) -> str:
    """Map a strip source tag to its structural family (`p1`, `p2`, or `flat`)."""
    s = str(src or "").lower()
    if s == "p1" or s.startswith(("p1_unr_", "p1_direct_", "p3_tw_p1_")):
        return "p1"
    if s == "p2" or s.startswith(("p2_unr_", "p2_direct_p", "p3_tw_p2_")):
        return "p2"
    return "flat"


def adaptive_reaches(
    length: float,
    width: float,
    set_area: float,
    target_n: int,
    enabled: bool,
) -> tuple[float, float, float]:
    """Return `(periodic_reach, squeeze_reach_all, rescue_mm)`.

    When `enabled`, relaxes hard length caps ONLY for physically feasible large-kit cases
    (`set_area / (L*W) >= 0.06` and `target_n * set_area / (L*W) <= 0.90`) and scales
    rescue reach proportionally on longer factory rolls.
    """
    if not enabled:
        return PERIODIC_REACH, SQUEEZE_REACH_ALL, 45.0
    sheet_area = max(1e-6, float(length) * float(width))
    set_frac = float(set_area) / sheet_area
    next_util = (float(target_n) * float(set_area)) / sheet_area
    is_bigset_feasible = set_frac >= 0.06 and next_util <= 0.90
    per_reach = 1.045 if is_bigset_feasible else PERIODIC_REACH
    sq_reach = 1.080 if is_bigset_feasible else SQUEEZE_REACH_ALL
    res_mm = max(45.0, 0.012 * float(length)) if is_bigset_feasible else max(45.0, 0.009 * float(length))
    return per_reach, sq_reach, res_mm


def update_diverse_strip_pool(
    best_pool: dict[int, tuple[float, Any, Any, Any, str]],
    alt_pool: dict[int, tuple[float, Any, Any, Any, str]],
    best_fams: dict[int, str],
    alt_fams: dict[int, str],
    tn: int,
    cand: tuple[float, Any, Any, Any, str],
    *,
    fam: str | None = None,
) -> None:
    """Keep the shortest strip in `best_pool[tn]` and the shortest structurally distinct strip in `alt_pool[tn]`."""
    new_fam = fam if fam is not None else strip_family_key(cand[4])
    cur = best_pool.get(tn)
    if cur is None:
        best_pool[tn] = cand
        best_fams[tn] = new_fam
        return
    cur_fam = best_fams.get(tn, strip_family_key(cur[4]))
    if cand[0] < cur[0] - 0.02:
        if cur_fam != new_fam:
            old_alt = alt_pool.get(tn)
            if old_alt is None or cur[0] < old_alt[0] - 0.02:
                alt_pool[tn] = cur
                alt_fams[tn] = cur_fam
        best_pool[tn] = cand
        best_fams[tn] = new_fam
    elif new_fam != cur_fam:
        old_alt = alt_pool.get(tn)
        if old_alt is None or cand[0] < old_alt[0] - 0.02:
            alt_pool[tn] = cand
            alt_fams[tn] = new_fam


def wp23_cc_final_reserve_s(prof: dict[str, Any]) -> float:
    """Seconds taken off the Phase-3 squeeze deadline so the Phase 4a compactor tail always fits. 0 when off."""
    if not prof.get("wp23_cc_final", False):
        return 0.0
    return max(0.0, float(prof.get("wp23_cc_final_reserve_s", 0.0)))


def wp23_cc_final_seconds(rem_to_work_deadline: float, max_s: float, keep_s: float = 4.5) -> int:
    """Phase 4a budget: the idle tail minus `keep_s` (export, adoption, SLP), capped; < 5 means skip."""
    if not math.isfinite(rem_to_work_deadline):
        return 0
    return int(max(0.0, min(float(max_s), float(rem_to_work_deadline) - float(keep_s))))


def wall_cand_passes_gate(
    raw_est: float,
    cur_flat_len: float,
    length: float,
    core_margin_mm: float,
    periodic_reach: float,
    cur_src: str | None,
    dual_wall_track: bool,
) -> bool:
    """Gate for Step 3.0 Track W: avoid apples-to-oranges kill of runner-up symmetry after post-ExplPin squeeze."""
    if raw_est > length * periodic_reach:
        return False
    if (
        dual_wall_track
        and cur_flat_len > length + 15.0
        and cur_src is not None
        and (cur_src.startswith("p3_tw_") or cur_src.startswith("p3_tb_") or cur_src.startswith("p3_res_"))
    ):
        return raw_est <= cur_flat_len + 45.0
    return raw_est < cur_flat_len - core_margin_mm


def should_skip_track_a(
    e_all_len: float | None,
    e_disc_len: float | None,
    length: float,
    smart_track_a: bool,
) -> bool:
    """Skip hopeless Track A discrete strips that burn 26-50s while Track W/B is already far closer."""
    if e_all_len is None or e_disc_len is None:
        return False
    if e_all_len <= length + 15.0 and e_disc_len > length + 80.0:
        return True
    if smart_track_a and e_all_len <= length + 50.0 and e_disc_len > max(length + 115.0, e_all_len + 95.0):
        return True
    return False


def rescue_min_relief(cur_len: float, length: float, rc: int, tight_margin_rescue: bool) -> float:
    """On close-strip rescue (<= +16mm after Track W/B), allow separation ~1.0034mm (still 34x above 1.0001mm gate)."""
    if tight_margin_rescue and rc >= 0 and length < cur_len <= length + 16.0:
        return 0.0048
    return 0.0


def wp23_cc_should_run(
    strip_len: float | None,
    length: float,
    *,
    reach_mm: float,
    n_done: int,
    n_max: int,
    last_input_len: float,
    rem_s: float,
    min_rem_s: float = 12.0,
) -> bool:
    """wp23 Step 3.00 gate: a close N+1 strip that changed (> 0.5 mm) since the last compactor call, with time left."""
    if strip_len is None or not math.isfinite(strip_len):
        return False
    return (
        length < strip_len <= length + reach_mm
        and n_done < n_max
        and strip_len < last_input_len - 0.5
        and rem_s >= min_rem_s
    )


def need_rem_tile(rem_per: int, best_rem_tile: Any, rebuild_quick: bool) -> bool:
    """Wall Phase 2: should the 1-CPU Flat support build a `rem_per`-kit remainder tile instead of `k1`?

    Default (all wp21_* variants): only when no `rem_per` tile exists. `wp22_remfix` (`rebuild_quick`) also
    rebuilds when the best one is just the 3-s `quick*` safety tile (e.g. set_000153: 29 % k_win 2 = 1 -> quick1).
    """
    if rem_per <= 0:
        return False
    if best_rem_tile is None:
        return True
    return bool(rebuild_quick) and str(getattr(best_rem_tile, "tag", "")).startswith("quick")


def cavity_reserve_s(prof: dict[str, Any]) -> float:
    """Seconds taken off the Phase-3 squeeze deadline so the wp22_cavity pass (+1 s slack) fits before SLP. 0 when off."""
    if not prof.get("wp22_cavity", False):
        return 0.0
    return float(prof.get("wp22_cavity_s", 20)) + 1.0


def cavity_can_run(rem_to_work_deadline: float, cavity_s: float, slp_keep_s: float) -> bool:
    """Run the cavity pass only if it fits and still leaves the SLP reserve before work_deadline."""
    return float(rem_to_work_deadline) >= float(cavity_s) + float(slp_keep_s)


def variant_tilt_deg(variant: str, mode: str) -> float:
    """Grain tolerance (degrees) a variant uses under `mode`; always 0 for Mode Z and for wp21_* variants."""
    if mode not in ("B", "S"):
        return 0.0
    prof = VARIANT_PROFILES.get(variant, {})
    tilt = float(prof.get("tilt_deg", 0.0))
    if not math.isfinite(tilt) or tilt < 0.0 or tilt > 5.0:
        raise ValueError(f"Invalid tilt_deg {tilt!r} for variant {variant!r}")
    return tilt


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


def choose_p1_k(pieces: dict[str, Any], width: float, set_area: float, per_set: int, ub: int) -> tuple[int, int] | None:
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
            mrr = list(Polygon(p.vertices).minimum_rotated_rectangle.exterior.coords)
            e1 = math.hypot(mrr[1][0] - mrr[0][0], mrr[1][1] - mrr[0][1])
            e2 = math.hypot(mrr[2][0] - mrr[1][0], mrr[2][1] - mrr[1][1])
            max_min_w = max(max_min_w, min(e1, e2))
            max_max_w = max(max_max_w, max(e1, e2))
    p1_est = set_area / (float(width) * 0.89)
    min_period_target = max(max_min_w + 20.0, 0.65 * max_max_w)
    k_geom = max(1, int(math.ceil(min_period_target / max(1.0, p1_est))))
    k_pcs = max(1, int(math.ceil(22.0 / max(1, per_set))))
    k1 = max(k_geom, k_pcs)
    if k1 * per_set > 68:
        if k_geom * per_set <= 68 and (ub // k_geom) >= 4:
            k1 = k_geom
        else:
            return None
    if (ub // k1) < 4:
        return None
    k2 = k1 + 1 if ((k1 + 1) * per_set <= 68 and (ub // (k1 + 1)) >= 4) else k1
    return int(k1), int(k2)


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
            self.logger.log("reject_margin", source=source, n=cand_n, gap_lb=audit.get("minimum_gap_lower_bound_mm"))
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


def dump_next_strip(
    path: str | None,
    entry: tuple[float, list[tv2.Tile], list[float], list[int], str] | None,
    pieces: dict[str, Any],
    *,
    target_n: int,
    length: float,
    width: float,
    rotated: bool,
    logger: EventLogger,
) -> bool:
    """Opt-in (`WP23_DUMP_NEXT=<file>`): save the best N+1 strip (work space) as JSON for local wp23 probes.

    Read-only on the solver state; a no-op when `path` is empty or there is no N+1 strip.
    """
    if not path or entry is None:
        return False
    try:
        e_len, e_t, e_o, e_v, e_src = entry
        tuples, _ = tv2.chain_to_placed_tuples(e_t, e_o, e_v, pieces, add_circle_slack=False)
        relief = min(max(t.relief for t in e_t), tv2.SQUEEZE_RELIEF_MAX)
        atomic_write_json(
            Path(path),
            {
                "target_n": int(target_n),
                "extent": float(e_len),
                "src": str(e_src),
                "relief": float(relief),
                "n_tiles": len(e_t),
                "L": float(length),
                "W": float(width),
                "rotated": bool(rotated),
                "placed": [[pid, float(a), float(x), float(y)] for pid, a, x, y in tuples],
            },
        )
        logger.log("wp23_dump_next", target_n=int(target_n), extent=round(float(e_len), 3), src=str(e_src), n=len(tuples))
        return True
    except Exception as exc:  # noqa: BLE001 - probe helper must never break a run
        logger.log("wp23_dump_fail", err=str(exc)[:200])
        return False


def make_seed_iter(outer_seed: int):
    rng = random.Random(int(outer_seed) ^ 0x5A3C9E17)
    idx = 0
    while True:
        idx += 1
        yield (rng.randint(1, 2**31 - 1) ^ (idx * 2654435761)) & 0x7FFFFFFF


def solve_wallpaper_router(
    orig_data: dict[str, Any],
    output_path: Path,
    logger: EventLogger,
    *,
    budget_s: float,
    seed: int,
    mode: str = "Z",
    variant: str = "wp2_router_optcut_explpin",
) -> None:
    prof = VARIANT_PROFILES.get(variant, VARIANT_PROFILES["wp2_router_optcut_explpin"])
    gate_pp = float(prof["gate_pp"])
    flat_guard_mm = float(prof["flat_guard_mm"])
    core_margin_mm = float(prof["core_margin_mm"])
    use_optcut = bool(prof["use_optcut"])
    expl_pin = bool(prof["expl_pin"])
    use_direct_smalln = bool(prof["use_direct_smalln"])
    use_rem_tax = bool(prof.get("use_rem_tax", False))
    p1a_multistart = max(1, int(prof.get("p1a_multistart", 1)))
    p2_dual_margin_pp = float(prof.get("p2_dual_margin_pp", 0.0))
    use_wallpaper = bool(prof.get("use_wallpaper", True))
    rem_rebuild_quick = bool(prof.get("rem_rebuild_quick", False))
    tight_y_rescue = bool(prof.get("tight_y_rescue", False))
    clean_flat_guard = bool(prof.get("clean_flat_guard", False))
    wall_override_pp = float(prof.get("wall_override_pp", 9.9))
    safe_deadline = bool(prof.get("safe_deadline", False))
    smart_track_a = bool(prof.get("smart_track_a", False))
    dual_wall_track = bool(prof.get("dual_wall_track", False))
    tight_margin_rescue = bool(prof.get("tight_margin_rescue", False))
    big_first = bool(prof.get("big_first", False))
    big_first_min_ratio = float(prof.get("big_first_min_ratio", 10.0))
    cavity_on = bool(prof.get("wp22_cavity", False))
    cavity_s = float(prof.get("wp22_cavity_s", 20))
    cavity_order = str(prof.get("wp22_cavity_order", "area_desc"))
    wp23_cc = bool(prof.get("wp23_cc", False))
    wp23_cc_stage = str(prof.get("wp23_cc_stage", "step300"))
    wp23_cc_reach = float(prof.get("wp23_cc_reach_mm", 60.0))
    wp23_cc_sec = int(prof.get("wp23_cc_sec", 18))
    wp23_cc_max = int(prof.get("wp23_cc_max", 6))
    wp23_cc_tight_relief = bool(prof.get("wp23_cc_tight_relief", False))
    wp23_cc_final = bool(prof.get("wp23_cc_final", False))
    wp23_cc_final_reach = float(prof.get("wp23_cc_final_reach_mm", 60.0))
    wp23_cc_final_max_s = float(prof.get("wp23_cc_final_max_s", 12))
    mode_s_flat_only = bool(prof.get("mode_s_flat_only", False))
    alt_strip_pool = bool(prof.get("alt_strip_pool", False))
    adaptive_bigset_reach = bool(prof.get("adaptive_bigset_reach", False))
    geonest_unpin = bool(prof.get("geonest_unpin", False))
    geonest_reach_mm = float(prof.get("geonest_reach_mm", 85.0))
    geonest_max_calls = int(prof.get("geonest_max_calls", 2))
    geonest_sec = int(prof.get("geonest_sec", 18))
    fine_angle_p2 = bool(prof.get("fine_angle_p2", False))
    bs_direct = bool(prof.get("bs_direct", False))
    if mode_s_flat_only and mode == "S":
        use_wallpaper = False
    if bs_direct and mode == "S":
        use_wallpaper = False
    if cavity_on:
        _cav_dir = SCRIPT_DIR.parent / "wp22_opus_r2" / "cavity"  # repo layout; on GHA cavity_lns.py sits next to trial.py
        if _cav_dir.is_dir() and str(_cav_dir) not in sys.path:
            sys.path.append(str(_cav_dir))

    tilt_deg = variant_tilt_deg(variant, mode)
    # Extra 5.0s reserve prevents late 500-piece / 10-orientation Phase 3 sparrow calls from overshooting 300.0s.
    extra_dl = 5.0 if (safe_deadline or (mode == "B" and tilt_deg > 0.0)) else 0.0
    hard_deadline = T0 + float(budget_s) - (3.5 + extra_dl)
    work_deadline = T0 + float(budget_s) - (5.5 + extra_dl)
    slp_reserve = 5.0
    squeeze_deadline = work_deadline - slp_reserve - cavity_reserve_s(prof)
    mono_to_perf = time.perf_counter() - time.monotonic()

    policy = OrientationPolicy(mode=mode, tilt_deg=tilt_deg)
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
    p1_pair = choose_p1_k(pieces, width, set_area, per_set, ub) if (can_squeeze and use_wallpaper) else None
    # p2 alternates 180-deg copies -> strictly forbidden when allow_180_flip is False (Mode S)!
    p2_pair = (
        bj.choose_p2_k(pieces, width, length, ub)
        if (can_squeeze and use_wallpaper and policy.allow_180_flip)
        else None
    )
    k_p1, k_p1_alt = p1_pair if p1_pair is not None else (None, None)
    k_p2, k_p2_alt = p2_pair if p2_pair is not None else (None, None)

    logger.log(
        "start",
        version=f"bolt_z_wallpaper_{variant}",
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
        k_p1=k_p1,
        k_p2=k_p2,
        use_optcut=use_optcut,
        expl_pin=expl_pin,
        use_direct_smalln=use_direct_smalln,
        tilt_deg=tilt_deg,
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
    alt_strip_all: dict[int, tuple[float, list[tv2.Tile], list[float], list[int], str]] = {}
    best_strip_fams: dict[int, str] = {}
    alt_strip_fams: dict[int, str] = {}
    best_strip_disc: dict[int, tuple[float, list[tv2.Tile], list[float], list[int], str]] = {}
    p1_tiles: list[up.PeriodicTile] = []
    p2_tiles: list[up.PeriodicTile] = []
    direct_tried_n: set[int] = set()
    bs_slates: list[Any] = (
        wl.discover_bs_slates(pieces, width, policy)
        if (bs_direct and not policy.continuous_allowed)
        else []
    )

    def record_strip_all(
        tn: int,
        cand: tuple[float, list[tv2.Tile], list[float], list[int], str],
        *,
        fam: str | None = None,
    ) -> None:
        if not alt_strip_pool:
            best_strip_all[tn] = cand
            return
        update_diverse_strip_pool(best_strip_all, alt_strip_all, best_strip_fams, alt_strip_fams, tn, cand, fam=fam)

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

    def add_wall(sym: str, pt: up.PeriodicTile | None) -> None:
        if pt is None:
            return
        lst = p1_tiles if sym == "p1" else p2_tiles
        lst.append(pt)
        lst.sort(key=lambda t: t.period / max(1, t.sets))

    def wall_rho(pt: up.PeriodicTile | None) -> float:
        if pt is None:
            return 0.0
        return (pt.sets * set_area) / (max(1e-6, pt.period) * width)

    def effective_wall_rho(sym: str, pt: up.PeriodicTile | None, target_n: int) -> float:
        """Target-aware effective density accounting for remainder-tile tax & p2 even-q OptCut."""
        if pt is None:
            return 0.0
        raw_r = wall_rho(pt)
        if not use_rem_tax or target_n < pt.sets:
            return raw_r
        q = target_n // pt.sets
        rem = target_n % pt.sets
        if q < 2:
            return raw_r * 0.90
        if rem == 0:
            est_len = q * pt.period
        else:
            rem_t = lib_all.best_for(rem)
            if rem_t is not None:
                rem_len = rem_t.extent + 8.0
            else:
                flat_ref = max(0.80, best_flat_rho() - 0.015)
                rem_len = (rem * set_area) / (width * flat_ref) + 12.0
            est_len = q * pt.period + rem_len
        # Small bonus when p2 has even q (exact 2P super-cell OptCut applies!)
        if sym == "p2" and use_optcut and q >= 2 and q % 2 == 0:
            est_len = max(1.0, est_len - 5.0)
        return (target_n * set_area) / (max(1e-6, est_len) * width)

    def best_p1() -> up.PeriodicTile | None:
        return p1_tiles[0] if p1_tiles else None

    def best_p2() -> up.PeriodicTile | None:
        return p2_tiles[0] if p2_tiles else None

    def best_wallpaper(target_n: int | None = None) -> tuple[str | None, up.PeriodicTile | None]:
        b1, b2 = best_p1(), best_p2()
        tn = (inc.best_n + 1) if target_n is None else target_n
        r1 = effective_wall_rho("p1", b1, tn)
        r2 = effective_wall_rho("p2", b2, tn)
        if b1 is None and b2 is None:
            return None, None
        if r1 >= r2:
            return "p1", b1
        return "p2", b2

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

    def unroll_wall(sym: str, pt: up.PeriodicTile, tn: int, rem_t: tv2.Tile | None) -> tuple[tv2.Tile, dict[str, Any]]:
        if sym == "p1":
            u_t, u_info = up.unroll_to_target_tile(pt, pieces, target_n=tn, policy=policy, rem_tile=rem_t)
            u_info["slice_period"] = float(pt.period)
            return u_t, u_info
        return wl.unroll_p2_optcut_to_target_tile(
            pt, pieces, target_n=tn, policy=policy, rem_tile=rem_t, use_optcut=use_optcut
        )

    def evaluate_wallpapers_direct(stage_tag: str) -> None:
        for sym, bp in (("p1", best_p1()), ("p2", best_p2())):
            if bp is None:
                continue
            while inc.best_n < ub:
                tn = inc.best_n + 1
                q = tn // bp.sets
                rem = tn % bp.sets
                if q < 2:
                    break
                rem_t = lib_all.best_for(rem) if rem > 0 else None
                if rem > 0 and rem_t is None:
                    break
                unr_tile, info = unroll_wall(sym, bp, tn, rem_t)
                info.pop("copies", None)
                if unr_tile.extent <= length - tv2.EPSILON:
                    if inc.try_adopt(unr_tile.variants[0], f"{sym}_direct_{stage_tag}"):
                        continue
                prev = best_strip_all.get(tn)
                cand_u = (unr_tile.extent, [unr_tile], [0.0], [0], f"{sym}_unr_{stage_tag}")
                if alt_strip_pool:
                    record_strip_all(tn, cand_u, fam=sym)
                elif prev is None or unr_tile.extent < prev[0] - 1e-3:
                    best_strip_all[tn] = cand_u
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
                cand_a = (used, seq_t, seq_o, seq_v, f"all_{stage_tag}")
                if alt_strip_pool:
                    record_strip_all(m, cand_a, fam="flat")
                elif prev is None or used < prev[0] - 1e-3:
                    best_strip_all[m] = cand_a
            if m in dp_disc:
                used, seq_t, seq_o, seq_v = dp_disc[m]
                prev = best_strip_disc.get(m)
                if prev is None or used < prev[0] - 1e-3:
                    best_strip_disc[m] = (used, seq_t, seq_o, seq_v, f"disc_{stage_tag}")

        evaluate_wallpapers_direct(stage_tag)

        nxt_a = best_strip_all.get(inc.best_n + 1)
        nxt_d = best_strip_disc.get(inc.best_n + 1)
        nxt_best = min(
            [v for v in (nxt_a[0] if nxt_a else None, nxt_d[0] if nxt_d else None) if v is not None],
            default=None,
        )
        logger.log(
            "dp_eval",
            stage=stage_tag,
            best_n=inc.best_n,
            p1_rho=round(wall_rho(best_p1()), 5) if best_p1() else None,
            p2_rho=round(wall_rho(best_p2()), 5) if best_p2() else None,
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
    # Phase 1A (~3-68s, 65s x 3 CPUs): TRI-SYMMETRY SCOUT [Flat(guess), p1(k_p1), p2(k_p2)]!
    # ------------------------------------------------------------------
    p1a_sec = min(65, max(15, int(budget_s * 0.217)))
    p1a_built: list[tv2.Tile] = []
    if rem_s(squeeze_deadline) >= p1a_sec + 30.0:
        k_hi = min(ub, guess + 1)
        k_lo = max(1, guess - 1) if guess > 1 else min(ub, guess + 2)
        jobs_p1a = []
        # CPU 0: Flat(guess)
        s0 = next(seeds)
        jobs_p1a.append(
            lambda k=guess, s=s0: (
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
                    tag=f"p1a_flat_k{k}",
                ),
            )
        )
        # CPU 1: p1(k_p1) [optional 2-start] or Flat(k_hi)
        if workers >= 2:
            if k_p1 is not None:
                s1_list = [next(seeds) for _ in range(p1a_multistart)]
                per_s1 = max(12, p1a_sec // p1a_multistart)
                def _run_p1a_p1(k=k_p1, sl=s1_list, ps=per_s1):
                    built = []
                    for idx_m, sv in enumerate(sl):
                        pt = up.build_periodic_tile_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            _whole_counts(k),
                            sets=k,
                            seconds=ps,
                            seed=sv,
                            workers=1,
                            policy=policy,
                            tag=f"p1a_p1_k{k}_m{idx_m}",
                        )
                        if pt is not None:
                            built.append(pt)
                    return ("p1_list", built)
                jobs_p1a.append(_run_p1a_p1)
            else:
                s1 = next(seeds)
                jobs_p1a.append(
                    lambda k=k_hi, s=s1: (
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
                            tag=f"p1a_flat_hi_k{k}",
                        ),
                    )
                )
        # CPU 2: p2(k_p2) [optional 2-start] or Flat(k_lo)
        if workers >= 3:
            if k_p2 is not None:
                s2_list = [next(seeds) for _ in range(p1a_multistart)]
                per_s2 = max(12, p1a_sec // p1a_multistart)
                def _run_p1a_p2(k=k_p2, sl=s2_list, ps=per_s2):
                    built = []
                    for idx_m, sv in enumerate(sl):
                        pt = bj.build_p2_tile_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            _whole_counts(k),
                            sets=k,
                            seconds=ps,
                            seed=sv,
                            workers=1,
                            policy=policy,
                            tag=f"p1a_p2_k{k}_m{idx_m}",
                        )
                        if pt is not None:
                            built.append(pt)
                    return ("p2_list", built)
                jobs_p1a.append(_run_p1a_p2)
            elif big_first and wl.big_first_eligible(
                pieces, inc.best_n + 1, min_ratio=big_first_min_ratio, max_pieces=BIG_FIRST_MAX_PIECES
            ):
                # wp22_bigfirst: this CPU runs Two-Stage Big-First for best_n + 1 kits instead of Flat(k_lo).
                s2 = next(seeds)
                bf_n = inc.best_n + 1
                logger.log("wp22_bigfirst_start", target_n=bf_n, sec=p1a_sec)
                jobs_p1a.append(
                    lambda n=bf_n, s=s2: (
                        "bigfirst",
                        wl.two_stage_big_first(
                            spyrrow_mod, data, pieces, target_n=n, seconds=p1a_sec, seed=s, workers=1,
                            policy=policy, validate_fn=validate_layout, tag="p1a_bigfirst",
                        ),
                    )
                )
            elif bs_direct and not policy.continuous_allowed:
                kind_1a, k_1a = wl.choose_bs_direct_target(inc.best_n + 1, ub, per_set, guess)
                s2 = next(seeds)
                jobs_p1a.append(
                    lambda k=k_1a, kd=kind_1a, s=s2: (
                        "bs_direct_1a",
                        (
                            kd,
                            k,
                            *wl.direct_bs_solve(
                                spyrrow_mod,
                                data,
                                pieces,
                                target_n=k,
                                seconds=p1a_sec,
                                seed=s,
                                workers=1,
                                policy=policy,
                                validate_fn=validate_layout,
                                bold_squeeze=True,
                                tag=f"p1a_bs_{kd}",
                            ),
                        ),
                    )
                )
            else:
                s2 = next(seeds)
                jobs_p1a.append(
                    lambda k=k_lo, s=s2: (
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
                            tag=f"p1a_flat_lo_k{k}",
                        ),
                    )
                )

        for item_r in tv2.run_parallel_jobs(jobs_p1a):
            if not item_r:
                continue
            kind, res = item_r
            if res is None:
                continue
            if kind == "flat":
                p1a_built.append(res)
                add_discrete(res)
            elif kind == "bs_direct_1a":
                kd, k_bs, bs_tile, bs_info = res
                adopted_bs = False
                if bs_tile is not None:
                    if kd == "direct":
                        direct_tried_n.add(k_bs)
                        prev = best_strip_all.get(k_bs)
                        if prev is None or bs_tile.extent < prev[0] - 1e-3:
                            best_strip_all[k_bs] = (bs_tile.extent, [bs_tile], [0.0], [0], "p1a_bs_direct")
                        if bs_tile.extent <= length - tv2.EPSILON:
                            adopted_bs = inc.try_adopt(tv2.combine_chain_to_contest([bs_tile], [0.0], [0], pieces), "p1a_bs_direct")
                    if k_bs <= ub:
                        p1a_built.append(bs_tile)
                        add_discrete(bs_tile)
                logger.log("phase1a_bs_direct", kind=kd, target_n=k_bs, adopted=adopted_bs, **{k: v for k, v in bs_info.items() if k not in ("event", "target_n", "kind", "adopted", "branch", "iter", "sec")})
            elif kind == "bigfirst":
                bf_tile, bf_info = res
                adopted = False
                if bf_tile is not None:
                    n_bf = bf_tile.sets
                    prev = best_strip_all.get(n_bf)
                    if prev is None or bf_tile.extent < prev[0] - 1e-3:
                        best_strip_all[n_bf] = (bf_tile.extent, [bf_tile], [0.0], [0], "p1a_bigfirst")
                    if bf_tile.extent <= length - tv2.EPSILON:
                        adopted = inc.try_adopt(tv2.combine_chain_to_contest([bf_tile], [0.0], [0], pieces), "p1a_bigfirst")
                logger.log("wp22_bigfirst_done", adopted=adopted, **bf_info)
            elif kind == "p1_list":
                for pt in res:
                    add_wall("p1", pt)
            elif kind == "p2_list":
                for pt in res:
                    add_wall("p2", pt)
            else:
                add_wall(kind, res)

        logger.log(
            "phase1a_done",
            sec=p1a_sec,
            built_flat=len(p1a_built),
            p1_rho=round(wall_rho(best_p1()), 5) if best_p1() else None,
            p2_rho=round(wall_rho(best_p2()), 5) if best_p2() else None,
            flat_rho=round(best_flat_rho(), 5),
        )
        evaluate_dp("p1a")
        if inc.best_n >= ub:
            logger.log("done", reason="reached_ub_p1a", best_n=inc.best_n)
            return

    # ------------------------------------------------------------------
    # Phase 1B (~68-96s, 28s x 3 CPUs): TRI-SYMMETRY CONTINUOUS-360 SCREENING (or bs_direct + slates)!
    # ------------------------------------------------------------------
    p1b_sec = min(28, max(8, int(budget_s * 0.093)))
    if can_squeeze and (p1a_built or p1_tiles or p2_tiles) and rem_s(squeeze_deadline) >= p1b_sec + 30.0:
        b1, b2 = best_p1(), best_p2()
        jobs_p1b = []
        if bs_direct and not policy.continuous_allowed:
            kind_1b, k_1b = wl.choose_bs_direct_target(inc.best_n + 1, ub, per_set, guess)
            top_1b = lib_disc.top_tiles(1, distinct_sets_first=True)
            if top_1b:
                t0_1b = top_1b[0]
                sv0 = next(seeds)
                jobs_p1b.append(
                    lambda t=t0_1b, s=sv0: (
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
                            tag=f"p1b_flat_sq_k{t.sets}_i0",
                        ),
                    )
                )
            if workers >= 2:
                if b2 is not None:
                    sv2 = next(seeds)
                    jobs_p1b.append(
                        lambda pt=b2, s=sv2: (
                            "p2",
                            bj.squeeze_p2_tile_spyrrow(
                                spyrrow_mod,
                                data,
                                pieces,
                                pt,
                                seconds=p1b_sec,
                                seed=s,
                                workers=1,
                                policy=policy,
                                exploration_s=2,
                                tag=f"p1b_p2_sq_k{pt.sets}",
                            ),
                        )
                    )
                else:
                    sv1 = next(seeds)
                    jobs_p1b.append(
                        lambda k=k_1b, kd=kind_1b, s=sv1: (
                            "bs_direct_1b",
                            (
                                kd,
                                k,
                                *wl.direct_bs_solve(
                                    spyrrow_mod,
                                    data,
                                    pieces,
                                    target_n=k,
                                    seconds=p1b_sec,
                                    seed=s,
                                    workers=1,
                                    policy=policy,
                                    validate_fn=validate_layout,
                                    bold_squeeze=True,
                                    tag=f"p1b_bs_{kd}",
                                ),
                            ),
                        )
                    )
            if workers >= 3:
                if bs_slates:
                    sv_sl = next(seeds)
                    jobs_p1b.append(
                        lambda k=k_1b, kd=kind_1b, s=sv_sl: (
                            "bs_slate_1b",
                            (
                                kd,
                                k,
                                wl.build_bs_slate_tile(
                                    spyrrow_mod,
                                    data,
                                    pieces,
                                    _whole_counts(k),
                                    bs_slates,
                                    sets=k,
                                    seconds=p1b_sec,
                                    seed=s,
                                    workers=1,
                                    policy=policy,
                                    validate_fn=validate_layout,
                                    tag=f"p1b_slate_k{k}",
                                ),
                            ),
                        )
                    )
                elif b1 is not None and mode == "B":
                    sv1_b = next(seeds)
                    jobs_p1b.append(
                        lambda pt=b1, s=sv1_b: (
                            "p1",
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
                                tag=f"p1b_p1_sq_k{pt.sets}",
                            ),
                        )
                    )
                else:
                    sv_d2 = next(seeds)
                    jobs_p1b.append(
                        lambda k=k_1b, kd=kind_1b, s=sv_d2: (
                            "bs_direct_1b",
                            (
                                kd,
                                k,
                                *wl.direct_bs_solve(
                                    spyrrow_mod,
                                    data,
                                    pieces,
                                    target_n=k,
                                    seconds=p1b_sec,
                                    seed=s,
                                    workers=1,
                                    policy=policy,
                                    validate_fn=validate_layout,
                                    bold_squeeze=False,
                                    tag=f"p1b_bs2_{kd}",
                                ),
                            ),
                        )
                    )
        else:
            n_wall_1b = (1 if b1 is not None else 0) + (1 if b2 is not None else 0)
            n_flat_1b = max(1, workers - n_wall_1b)
            targets_1b = lib_disc.top_tiles(n_flat_1b, distinct_sets_first=True)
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
                            tag=f"p1b_flat_sq_k{t.sets}_i{i}",
                        ),
                    )
                )
            if b1 is not None and len(jobs_p1b) < workers:
                sv1 = next(seeds)
                jobs_p1b.append(
                    lambda pt=b1, s=sv1: (
                        "p1",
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
                            tag=f"p1b_p1_sq_k{pt.sets}",
                        ),
                    )
                )
            if b2 is not None and len(jobs_p1b) < workers:
                sv2 = next(seeds)
                jobs_p1b.append(
                    lambda pt=b2, s=sv2: (
                        "p2",
                        bj.squeeze_p2_tile_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            pt,
                            seconds=p1b_sec,
                            seed=s,
                            workers=1,
                            policy=policy,
                            exploration_s=2,
                            tag=f"p1b_p2_sq_k{pt.sets}",
                        ),
                    )
                )
        for item_r in tv2.run_parallel_jobs(jobs_p1b):
            if not item_r:
                continue
            kind, res = item_r
            if res is None:
                continue
            if kind == "flat":
                add_continuous(res)
            elif kind == "bs_direct_1b":
                kd, k_bs, bs_tile, bs_info = res
                adopted_bs = False
                if bs_tile is not None:
                    if kd == "direct":
                        direct_tried_n.add(k_bs)
                        prev = best_strip_all.get(k_bs)
                        if prev is None or bs_tile.extent < prev[0] - 1e-3:
                            best_strip_all[k_bs] = (bs_tile.extent, [bs_tile], [0.0], [0], "p1b_bs_direct")
                        if bs_tile.extent <= length - tv2.EPSILON:
                            adopted_bs = inc.try_adopt(tv2.combine_chain_to_contest([bs_tile], [0.0], [0], pieces), "p1b_bs_direct")
                    else:
                        add_continuous(bs_tile)
                logger.log("phase1b_bs_direct", kind=kd, target_n=k_bs, adopted=adopted_bs, **{k: v for k, v in bs_info.items() if k not in ("event", "target_n", "kind", "adopted", "branch", "iter", "sec")})
            elif kind == "bs_slate_1b":
                kd, k_bs, sl_tile = res
                adopted_sl = False
                if sl_tile is not None:
                    if kd == "direct":
                        prev = best_strip_all.get(k_bs)
                        if prev is None or sl_tile.extent < prev[0] - 1e-3:
                            best_strip_all[k_bs] = (sl_tile.extent, [sl_tile], [0.0], [0], "p1b_bs_slate")
                        if sl_tile.extent <= length - tv2.EPSILON:
                            adopted_sl = inc.try_adopt(tv2.combine_chain_to_contest([sl_tile], [0.0], [0], pieces), "p1b_bs_slate")
                    else:
                        add_continuous(sl_tile)
                logger.log("phase1b_bs_slate", kind=kd, target_n=k_bs, n_slates=len(bs_slates), ok=(sl_tile is not None), extent=round(sl_tile.extent, 2) if sl_tile is not None else None, adopted=adopted_sl)
            else:
                add_wall(kind, res)

        win_sym, win_pt = best_wallpaper()
        logger.log(
            "phase1b_done",
            sec=p1b_sec,
            win_sym=win_sym,
            p1_rho=round(wall_rho(best_p1()), 5) if best_p1() else None,
            p2_rho=round(wall_rho(best_p2()), 5) if best_p2() else None,
            flat_rho=round(best_flat_rho(), 5),
        )
        evaluate_dp("p1b")
        if inc.best_n >= ub:
            logger.log("done", reason="reached_ub_p1b", best_n=inc.best_n)
            return

    # ------------------------------------------------------------------
    # Phase 2 (~96-176s, 80s x 3 CPUs): WINNER-TAKE-ALL SYMMETRY ROUTING!
    # ------------------------------------------------------------------
    p2_sec = min(80, max(24, int(budget_s * 0.267)))
    top_a = lib_all.top_tiles(3, distinct_sets_first=True)
    target_n_p2 = inc.best_n + 1
    win_sym, win_pt = best_wallpaper(target_n_p2)
    if clean_flat_guard:
        flat_only_cands = [
            x[0]
            for x in (best_strip_all.get(target_n_p2), best_strip_disc.get(target_n_p2))
            if x is not None and not str(x[4]).startswith(("p1_", "p2_"))
        ]
        flat_next_len = min(flat_only_cands) if flat_only_cands else math.inf
    else:
        flat_next_entry = best_strip_all.get(target_n_p2)
        flat_next_len = flat_next_entry[0] if flat_next_entry is not None else math.inf

    smalln_eligible = (
        use_direct_smalln
        and can_squeeze
        and target_n_p2 <= 12
        and target_n_p2 * per_set <= 250
        and flat_next_len > length + 10.0
    )
    win_eff_rho = effective_wall_rho(win_sym, win_pt, target_n_p2) if (win_sym and win_pt) else 0.0
    wall_competitive = (
        use_wallpaper
        and win_sym is not None
        and win_pt is not None
        and win_eff_rho >= best_flat_rho() + gate_pp
        and (
            flat_next_len > length + flat_guard_mm
            or win_eff_rho >= best_flat_rho() + wall_override_pp
        )
    )

    if top_a and rem_s(squeeze_deadline) >= p2_sec + 36.0:
        t1 = top_a[0]
        t2 = top_a[1] if len(top_a) >= 2 else t1
        k1 = t1.sets

        if smalln_eligible and workers >= 3:
            # Big-Jump #5: Direct Full-n From-Scratch Continuous-360 (2 CPUs) + 1-CPU Wallpaper/Flat support!
            def _p2_direct_2cpu():
                return wl.direct_full_n_solve(
                    spyrrow_mod,
                    data,
                    pieces,
                    target_n=target_n_p2,
                    seconds=p2_sec,
                    seed=next(seeds),
                    workers=2,
                    policy=policy,
                    validate_fn=validate_layout,
                    tag="p2_direct",
                )

            def _p2_1cpu_wall_or_flat():
                if win_sym is not None and win_pt is not None:
                    k_w = win_pt.sets
                    b_s = int(p2_sec * 0.68)
                    sq_s = max(8, p2_sec - b_s - 1)
                    bfn = up.build_periodic_tile_spyrrow if win_sym == "p1" else bj.build_p2_tile_spyrrow
                    sfn = up.squeeze_periodic_tile_spyrrow if win_sym == "p1" else bj.squeeze_p2_tile_spyrrow
                    pd = bfn(spyrrow_mod, data, pieces, _whole_counts(k_w), sets=k_w, seconds=b_s, seed=next(seeds), workers=1, policy=policy, tag=f"p2sn_{win_sym}_d")
                    out_l = [pd] if pd else []
                    if pd is not None:
                        psq = sfn(spyrrow_mod, data, pieces, pd, seconds=sq_s, seed=next(seeds), workers=1, policy=policy, exploration_s=3, tag=f"p2sn_{win_sym}_sq")
                        if psq is not None:
                            out_l.append(psq)
                    return ("wall", win_sym, out_l)
                b_f = int(p2_sec * 0.68)
                s_f = max(6, p2_sec - b_f - 1)
                tf = tv2.build_tile_spyrrow(spyrrow_mod, data, pieces, _whole_counts(k1), sets=k1, seconds=b_f, seed=next(seeds), workers=1, policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag=f"p2sn_f_k{k1}")
                tsf = tv2.squeeze_placed_spyrrow(spyrrow_mod, data, pieces, tf.placed[0], tf.extent, tf.counts, sets=k1, seconds=s_f, seed=next(seeds), workers=1, policy=policy, validate_fn=validate_layout, start_relief=tf.relief, exploration_s=2, tag=f"p2sn_fsq_k{k1}") if tf else None
                return ("flat", None, (tf, tsf))

            res_sn = tv2.run_parallel_jobs([_p2_direct_2cpu, _p2_1cpu_wall_or_flat])
            d_tile, d_info = res_sn[0] if (res_sn and res_sn[0] is not None) else (None, {"ok": False})
            if res_sn and len(res_sn) > 1 and res_sn[1] is not None:
                knd, wsym, payload = res_sn[1]
                if knd == "wall":
                    for pt in payload:
                        add_wall(wsym, pt)
                else:
                    add_discrete(payload[0])
                    add_continuous(payload[1])
            logger.log("phase2_done", mode="direct_full_n_smalln", sec=p2_sec, target_n=target_n_p2, direct_info=d_info)
            if d_tile is not None:
                prev_a = best_strip_all.get(target_n_p2)
                if prev_a is None or d_tile.extent < prev_a[0] - 0.02:
                    best_strip_all[target_n_p2] = (d_tile.extent, [d_tile], [0.0], [0], "p2_direct_fulln")
                if d_tile.extent <= length - tv2.EPSILON:
                    if inc.try_adopt(d_tile.variants[0], "p2_direct_fulln"):
                        if inc.best_n >= ub:
                            logger.log("done", reason="reached_ub_p2_direct", best_n=inc.best_n)
                            return

        elif wall_competitive and workers >= 3:
            # Amplify WINNING symmetry (`p1` or `p2`) — or split 1-CPU `p1` + 1-CPU `p2` when runner-up is close!
            assert win_sym is not None and win_pt is not None
            k_win = win_pt.sets
            k_win_alt = (k_p1_alt if win_sym == "p1" else k_p2_alt) or k_win
            other_sym = "p2" if win_sym == "p1" else "p1"
            other_pt = best_p2() if other_sym == "p2" else best_p1()
            other_k = (other_pt.sets if other_pt is not None else (k_p2 if other_sym == "p2" else k_p1))
            other_eff_rho = effective_wall_rho(other_sym, other_pt, target_n_p2) if other_pt is not None else 0.0
            run_dual_sym = (
                p2_dual_margin_pp > 0.0
                and other_k is not None
                and other_pt is not None
                and (win_eff_rho - other_eff_rho) <= p2_dual_margin_pp
            )

            rem_per = (inc.best_n + 1) % k_win
            need_per_rem = need_rem_tile(rem_per, lib_all.best_for(rem_per) if rem_per > 0 else None, rem_rebuild_quick)

            def _p2_1cpu_wall_sym(sym_arg: str, k_sz: int, tag_suffix: str, build_policy: Any = policy) -> tuple[str, list[up.PeriodicTile]]:
                out_p: list[up.PeriodicTile] = []
                b_sec = int(p2_sec * 0.68)
                sq_sec = max(8, p2_sec - b_sec - 1)
                bfn_s = up.build_periodic_tile_spyrrow if sym_arg == "p1" else bj.build_p2_tile_spyrrow
                sfn_s = up.squeeze_periodic_tile_spyrrow if sym_arg == "p1" else bj.squeeze_p2_tile_spyrrow
                pd = bfn_s(
                    spyrrow_mod,
                    data,
                    pieces,
                    _whole_counts(k_sz),
                    sets=k_sz,
                    seconds=b_sec,
                    seed=next(seeds),
                    workers=1,
                    policy=build_policy,
                    tag=f"p2_{sym_arg}_{tag_suffix}_d_k{k_sz}",
                )
                if pd is not None:
                    out_p.append(pd)
                    psq = sfn_s(
                        spyrrow_mod,
                        data,
                        pieces,
                        pd,
                        seconds=sq_sec,
                        seed=next(seeds),
                        workers=1,
                        policy=policy,
                        exploration_s=3,
                        tag=f"p2_{sym_arg}_{tag_suffix}_sq_k{k_sz}",
                    )
                    if psq is not None:
                        out_p.append(psq)
                return sym_arg, out_p

            def _p2_1cpu_flat_sup(build_policy: Any = policy) -> tuple[list[tv2.Tile], list[tv2.Tile]]:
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
                    policy=build_policy,
                    validate_fn=validate_layout,
                    separation=tv2.SEPARATION_BUILD,
                    tag=f"p2f_d_k{rk}",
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
                        tag=f"p2f_sq_k{rk}",
                    )
                    if tsf is not None:
                        c_out.append(tsf)
                return d_out, c_out

            second_sym = other_sym if run_dual_sym else win_sym
            second_k = int(other_k) if run_dual_sym and other_k is not None else k_win_alt
            use_fa = bool(fine_angle_p2 and policy.continuous_allowed)
            wall_lp0 = wl.make_learned_policy(policy, win_pt.placed_tuples, pieces) if use_fa else policy
            flat_lp = wl.make_learned_policy(policy, win_pt.placed_tuples if need_per_rem else t1.placed[0], pieces) if use_fa else policy
            if bs_direct and not policy.continuous_allowed and mode == "B":
                kind_2w, k_2w = wl.choose_bs_direct_target(target_n_p2, ub, per_set, guess)
                res_bw = tv2.run_parallel_jobs([
                    lambda: _p2_1cpu_wall_sym(win_sym, k_win, "s2", build_policy=wall_lp0),
                    lambda k=k_2w, s=next(seeds): (
                        "bs_direct_p2w",
                        wl.direct_bs_solve(
                            spyrrow_mod,
                            data,
                            pieces,
                            target_n=k,
                            seconds=p2_sec,
                            seed=s,
                            workers=1,
                            policy=policy,
                            validate_fn=validate_layout,
                            bold_squeeze=True,
                            tag=f"p2w_bs_{kind_2w}",
                        ),
                    ),
                    lambda: _p2_1cpu_flat_sup(build_policy=flat_lp),
                ])
                if res_bw[0]:
                    rsym, plist = res_bw[0]
                    for pt in plist:
                        add_wall(rsym, pt)
                if res_bw[1]:
                    _, (bs_t, bs_i) = res_bw[1]
                    adopted_bs2 = False
                    if bs_t is not None:
                        if kind_2w == "direct":
                            direct_tried_n.add(k_2w)
                            prev = best_strip_all.get(k_2w)
                            if prev is None or bs_t.extent < prev[0] - 1e-3:
                                best_strip_all[k_2w] = (bs_t.extent, [bs_t], [0.0], [0], "p2w_bs_direct")
                            if bs_t.extent <= length - tv2.EPSILON:
                                adopted_bs2 = inc.try_adopt(tv2.combine_chain_to_contest([bs_t], [0.0], [0], pieces), "p2w_bs_direct")
                        else:
                            add_continuous(bs_t)
                    logger.log("phase2_bs_direct", branch="wall_B", kind=kind_2w, target_n=k_2w, adopted=adopted_bs2, **{k: v for k, v in bs_i.items() if k not in ("event", "target_n", "kind", "adopted", "branch", "iter", "sec")})
                if res_bw[2]:
                    for td in res_bw[2][0]:
                        add_discrete(td)
                    for tc in res_bw[2][1]:
                        add_continuous(tc)
            else:
                res_b = tv2.run_parallel_jobs([
                    lambda: _p2_1cpu_wall_sym(win_sym, k_win, "s2", build_policy=wall_lp0),
                    lambda: _p2_1cpu_wall_sym(second_sym, second_k, "dual" if run_dual_sym else "alt", build_policy=policy),
                    lambda: _p2_1cpu_flat_sup(build_policy=flat_lp),
                ])
                for r_p in (res_b[0], res_b[1]):
                    if r_p:
                        rsym, plist = r_p
                        for pt in plist:
                            add_wall(rsym, pt)
                if res_b[2]:
                    for td in res_b[2][0]:
                        add_discrete(td)
                    for tc in res_b[2][1]:
                        add_continuous(tc)

            logger.log(
                "phase2_done",
                mode=f"wallpaper_dual_{win_sym}_{other_sym}" if run_dual_sym else f"wallpaper_champion_{win_sym}",
                sec=p2_sec,
                k_win=k_win,
                win_eff_rho=round(win_eff_rho, 5),
                p1_rho=round(wall_rho(best_p1()), 5) if best_p1() else None,
                p2_rho=round(wall_rho(best_p2()), 5) if best_p2() else None,
                flat_rho=round(best_flat_rho(), 5),
                fine_angle_p2=use_fa,
                **(
                    {"rem_per": rem_per, "need_per_rem": need_per_rem, "rem_best": [t.tag for t in lib_all.by_sets.get(rem_per, [])][:3]}
                    if rem_rebuild_quick
                    else {}
                ),
            )
        elif bs_direct and not policy.continuous_allowed and workers >= 3:
            kind_2, k_2 = wl.choose_bs_direct_target(target_n_p2, ub, per_set, guess)
            s_bs0 = next(seeds)
            s_bs1 = next(seeds)

            def _p2_bs_2cpu():
                return (
                    "bs_direct_2cpu",
                    wl.direct_bs_solve(
                        spyrrow_mod,
                        data,
                        pieces,
                        target_n=k_2,
                        seconds=p2_sec,
                        seed=s_bs0,
                        workers=min(2, workers),
                        policy=policy,
                        validate_fn=validate_layout,
                        bold_squeeze=True,
                        tag=f"p2_bs2cpu_{kind_2}",
                    ),
                )

            def _p2_bs_1cpu():
                if kind_2 == "direct":
                    if bs_slates:
                        st = wl.build_bs_slate_tile(
                            spyrrow_mod,
                            data,
                            pieces,
                            _whole_counts(k_2),
                            bs_slates,
                            sets=k_2,
                            seconds=p2_sec,
                            seed=s_bs1,
                            workers=1,
                            policy=policy,
                            validate_fn=validate_layout,
                            tag=f"p2_bs_slate_k{k_2}",
                        )
                        return ("bs_slate", st)
                    t2_d, i2_d = wl.direct_bs_solve(
                        spyrrow_mod,
                        data,
                        pieces,
                        target_n=k_2,
                        seconds=p2_sec,
                        seed=s_bs1,
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        bold_squeeze=False,
                        tag="p2_bs1cpu_direct",
                    )
                    return ("bs_direct_1cpu", (t2_d, i2_d))
                rem_m = target_n_p2 % k_2
                if rem_m > 0:
                    b_r = int(p2_sec * 0.70)
                    tr = tv2.build_tile_spyrrow(
                        spyrrow_mod,
                        data,
                        pieces,
                        _whole_counts(rem_m),
                        sets=rem_m,
                        seconds=b_r,
                        seed=s_bs1,
                        workers=1,
                        policy=policy,
                        validate_fn=validate_layout,
                        separation=tv2.SEPARATION_BUILD,
                        tag=f"p2_bs_rem_k{rem_m}",
                    )
                    if tr is not None and p2_sec - b_r - 1 >= 4:
                        tsr = tv2.squeeze_placed_spyrrow(
                            spyrrow_mod,
                            data,
                            pieces,
                            tr.placed[0],
                            tr.extent,
                            tr.counts,
                            sets=rem_m,
                            seconds=p2_sec - b_r - 1,
                            seed=s_bs1 + 101,
                            workers=1,
                            policy=policy,
                            validate_fn=validate_layout,
                            start_relief=tr.relief,
                            exploration_s=2,
                            tag=f"p2_bs_rem_sq_k{rem_m}",
                        )
                        return ("bs_rem", (tr, tsr))
                    return ("bs_rem", (tr, None))
                comp_sets = min(ub, 2 * k1)
                comp = tv2.build_complementary_inventories(pieces, comp_sets)
                if comp is not None:
                    inv_a, inv_b = comp
                    b_c = max(4, int(p2_sec * 0.34))
                    ta = tv2.build_tile_spyrrow(
                        spyrrow_mod, data, pieces, inv_a, sets=0, seconds=b_c, seed=s_bs1, workers=1,
                        policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag=f"p2_comp_a_k{comp_sets}",
                    )
                    tb = tv2.build_tile_spyrrow(
                        spyrrow_mod, data, pieces, inv_b, sets=0, seconds=b_c, seed=s_bs1 + 17, workers=1,
                        policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag=f"p2_comp_b_k{comp_sets}",
                    )
                    if ta is not None and tb is not None:
                        joined = tv2.join_two_tiles_best(ta, tb, pieces, width, policy, total_sets=comp_sets, tag=f"p2_comp_j_k{comp_sets}")
                        sq_s = max(4, p2_sec - 2 * b_c - 1)
                        jsq = tv2.squeeze_placed_spyrrow(
                            spyrrow_mod, data, pieces, joined.placed[0], joined.extent, joined.counts,
                            sets=comp_sets, seconds=sq_s, seed=s_bs1 + 31, workers=1, policy=policy,
                            validate_fn=validate_layout, start_relief=joined.relief, exploration_s=2, tag=f"p2_comp_sq_k{comp_sets}",
                        )
                        return ("bs_comp", jsq if (jsq is not None and jsq.extent < joined.extent) else joined)
                return ("bs_comp", None)

            res_bs = tv2.run_parallel_jobs([_p2_bs_2cpu, _p2_bs_1cpu])
            for item_bs in res_bs:
                if not item_bs:
                    continue
                tag_bs, pay_bs = item_bs
                if tag_bs in ("bs_direct_2cpu", "bs_direct_1cpu"):
                    bt, bi = pay_bs
                    adopted_bs = False
                    if bt is not None:
                        if kind_2 == "direct":
                            direct_tried_n.add(k_2)
                            prev = best_strip_all.get(k_2)
                            if prev is None or bt.extent < prev[0] - 1e-3:
                                best_strip_all[k_2] = (bt.extent, [bt], [0.0], [0], f"p2_{tag_bs}")
                            if bt.extent <= length - tv2.EPSILON:
                                adopted_bs = inc.try_adopt(tv2.combine_chain_to_contest([bt], [0.0], [0], pieces), f"p2_{tag_bs}")
                        else:
                            add_continuous(bt)
                    logger.log("phase2_bs_direct", branch=tag_bs, kind=kind_2, target_n=k_2, adopted=adopted_bs, **{k: v for k, v in bi.items() if k not in ("event", "target_n", "kind", "adopted", "branch", "iter", "sec")})
                elif tag_bs == "bs_slate":
                    adopted_sl = False
                    if pay_bs is not None:
                        if kind_2 == "direct":
                            prev = best_strip_all.get(k_2)
                            if prev is None or pay_bs.extent < prev[0] - 1e-3:
                                best_strip_all[k_2] = (pay_bs.extent, [pay_bs], [0.0], [0], "p2_bs_slate")
                            if pay_bs.extent <= length - tv2.EPSILON:
                                adopted_sl = inc.try_adopt(tv2.combine_chain_to_contest([pay_bs], [0.0], [0], pieces), "p2_bs_slate")
                        else:
                            add_continuous(pay_bs)
                    logger.log("phase2_bs_slate", kind=kind_2, target_n=k_2, ok=(pay_bs is not None), extent=round(pay_bs.extent, 2) if pay_bs is not None else None, adopted=adopted_sl)
                elif tag_bs == "bs_rem":
                    tr_r, tsr_r = pay_bs
                    add_discrete(tr_r)
                    add_continuous(tsr_r)
                elif tag_bs == "bs_comp" and pay_bs is not None:
                    add_continuous(pay_bs)

            logger.log("phase2_done", mode=f"bs_direct_{kind_2}", sec=p2_sec, k1=k1, k_2=k_2, n_slates=len(bs_slates), lib_all=lib_all.summary())
        else:
            # Exact BOLT-Z Final Flat-Wall Phase 2!
            rems = pick_rem_candidates(t1, exclude=set())
            rem_missing = [r for r in rems if lib_all.best_for(r) is None]
            rem_k = rems[0] if rems else t2.sets
            t_rem = lib_all.best_for(rem_k) or t2
            rem_k = t_rem.sets

            k_fused = 2 * k1
            can_fuse_2k = can_squeeze and (k_fused <= ub and k_fused * per_set <= 185)
            k_tail = k1 + rem_k
            can_fuse_tail = can_squeeze and (k_tail <= ub and k_tail != k_fused and k_tail * per_set <= 185)
            use_fa_flat = bool(fine_angle_p2 and policy.continuous_allowed)

            def _p2_2cpu_deep_k1() -> tuple[list[tv2.Tile], list[tv2.Tile]]:
                d_out: list[tv2.Tile] = []
                c_out: list[tv2.Tile] = []
                b_sec = int(p2_sec * 0.74) if can_squeeze else p2_sec
                sq_sec = max(0, p2_sec - b_sec - 1)
                flat_lp = wl.make_learned_policy(policy, t1.placed[0], pieces) if use_fa_flat else policy
                td = tv2.build_tile_spyrrow(
                    spyrrow_mod,
                    data,
                    pieces,
                    _whole_counts(k1),
                    sets=k1,
                    seconds=b_sec,
                    seed=next(seeds),
                    workers=min(2, workers),
                    policy=flat_lp,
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

            logger.log("phase2_done", mode="flat_champion", sec=p2_sec, k1=k1, fine_angle_p2=use_fa_flat, lib_all=lib_all.summary())

        evaluate_dp("p2")
        if inc.best_n >= ub:
            logger.log("done", reason="reached_ub_p2", best_n=inc.best_n)
            return

    # ------------------------------------------------------------------
    # Phase 3 (~176-290s, 114s x 3 CPUs): Track W (p1/p2 OptCut+ExplPin) -> Track B -> Track A -> Razor Rescue!
    # ------------------------------------------------------------------
    tried_wall: dict[tuple[str, int], float] = {}
    tried_all: dict[int, float] = {}
    tried_alt: dict[int, float] = {}
    tried_disc: dict[int, float] = {}
    rescue_cnt: dict[int, int] = {}
    last_rescue_gain: dict[int, float] = {}
    p3_iter = 0
    cc_cnt: dict[int, int] = {}
    cc_tried: dict[int, float] = {}
    cc_ready = bool(wp23_cc and can_squeeze and getattr(spyrrow_mod, "__wp23_cc__", False))
    if wp23_cc:
        logger.log("wp23_cc_ready", ready=cc_ready, stage=wp23_cc_stage, reach_mm=wp23_cc_reach, sec=wp23_cc_sec, max_calls=wp23_cc_max)
    # wp23_cc_final: Phase 3 ends `fin_reserve` s earlier, but only while the best N+1 strip is in the Phase 4a reach.
    sq_dl_full = squeeze_deadline
    fin_reserve = wp23_cc_final_reserve_s(prof) if cc_ready else 0.0

    while rem_s(squeeze_deadline) >= 11.0 and inc.best_n < ub:
        p3_iter += 1
        target_n = inc.best_n + 1
        per_reach, sq_reach, res_mm = adaptive_reaches(length, width, set_area, target_n, adaptive_bigset_reach)
        if fin_reserve > 0.0:
            e_fr = best_overall_entry(target_n)
            near_fr = e_fr is not None and length < e_fr[0] <= length + wp23_cc_final_reach
            squeeze_deadline = sq_dl_full - (fin_reserve if near_fr else 0.0)
            if rem_s(squeeze_deadline) < 11.0:
                break

        # Step 3.00 (wp23_cc step300 only): Rust warm-start continuous-angle compactor on a close N+1 strip, first.
        if cc_ready and wp23_cc_stage == "step300":
            e_cc = best_overall_entry(target_n)
            n_cc = cc_cnt.get(target_n, 0)
            rem_cc = rem_s(squeeze_deadline)
            if wp23_cc_should_run(
                e_cc[0] if e_cc is not None else None, length, reach_mm=wp23_cc_reach, n_done=n_cc,
                n_max=wp23_cc_max, last_input_len=cc_tried.get(target_n, math.inf), rem_s=rem_cc,
            ):
                cc_cnt[target_n] = n_cc + 1
                cur_len, cur_t, cur_o, cur_v, src_tag = e_cc
                cc_tried[target_n] = cur_len
                cc_sec = int(min(wp23_cc_sec, max(8, rem_cc - 4.5)))
                sq_cc, out_cc = wl.whole_strip_cc_squeeze(
                    spyrrow_mod, data, pieces, cur_t, cur_o, cur_v, target_n=target_n, workers=workers,
                    seconds=cc_sec, seed=next(seeds), policy=policy, validate_fn=validate_layout,
                )
                logger.log(
                    "wp23_cc", iter=p3_iter, idx=n_cc, target_n=target_n, src=src_tag, before=round(cur_len, 2),
                    after=round(out_cc, 2) if math.isfinite(out_cc) else None, sec=cc_sec,
                )
                if sq_cc is not None and out_cc < cur_len - 0.02:
                    best_strip_all[target_n] = (out_cc, [sq_cc], [0.0], [0], f"p3_cc_{n_cc}")
                    if out_cc <= length - tv2.EPSILON:
                        doc = tv2.combine_chain_to_contest([sq_cc], [0.0], [0], pieces)
                        if inc.try_adopt(doc, f"p3_cc_{n_cc}") and inc.best_n >= ub:
                            logger.log("done", reason="reached_ub_cc", best_n=inc.best_n)
                            return
                    continue

        # Step 3.0: Track W — Pick best untried wallpaper symmetry (`p1` or `p2`) by raw_core_est!
        cur_best_flat = best_strip_all.get(target_n)
        cur_flat_len = cur_best_flat[0] if cur_best_flat is not None else math.inf
        wall_cands = []
        for sym, bp in (("p1", best_p1()), ("p2", best_p2())):
            if bp is None or (target_n // bp.sets) < 4:
                continue
            if bp.period >= tried_wall.get((sym, target_n), math.inf) - 0.05:
                continue
            q_p = target_n // bp.sets
            r_p = target_n % bp.sets
            rem_t = lib_all.best_for(r_p) if r_p > 0 else None
            est_rem = (r_p * set_area) / (width * max(0.80, wall_rho(bp) - 0.03)) if r_p > 0 else 0.0
            raw_est = q_p * bp.period + (rem_t.extent if rem_t is not None else est_rem)
            wall_cands.append((raw_est, sym, bp, q_p, r_p, rem_t))
        wall_cands.sort(key=lambda x: x[0])

        if can_squeeze and wall_cands and rem_s(squeeze_deadline) >= 22.0:
            raw_est, sym, bp, q_p, r_p, rem_t = wall_cands[0]
            tried_wall[(sym, target_n)] = bp.period
            cur_flat_src = cur_best_flat[4] if cur_best_flat is not None else None
            if wall_cand_passes_gate(
                raw_est, cur_flat_len, length, core_margin_mm, per_reach, cur_flat_src, dual_wall_track
            ):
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
                        tag=f"p3_{sym}_rem_k{r_p}",
                    )
                    if rt_b is not None:
                        add_discrete(rt_b)
                        rem_t = rt_b

                if r_p == 0 or rem_t is not None:
                    unr_tile, unr_info = unroll_wall(sym, bp, target_n, rem_t)
                    copies = unr_info.pop("copies", None)
                    slice_period = float(unr_info.get("slice_period", bp.period))
                    pin_sec = int(min(26, max(14, rem_s(squeeze_deadline) * 0.25)))
                    pin_tile, pin_info = (
                        wl.pinned_core_endcap_flatten_v2(
                            spyrrow_mod,
                            data,
                            pieces,
                            bp,
                            copies,
                            slice_period=slice_period,
                            target_n=target_n,
                            seconds=pin_sec,
                            workers=workers,
                            seed=next(seeds),
                            policy=policy,
                            validate_fn=validate_layout,
                            rem_tile=rem_t,
                            cap_bump=0,
                            expl_pin=expl_pin,
                        )
                        if copies is not None and len(copies) >= 3
                        else (None, {"ok": False})
                    )
                    best_p_tile = pin_tile if (pin_tile is not None and pin_tile.extent < unr_tile.extent) else unr_tile

                    pin2_len = None
                    if (
                        copies is not None
                        and len(copies) >= 5
                        and length < best_p_tile.extent <= length + 22.0
                        and rem_s(squeeze_deadline) >= 34.0
                    ):
                        pin2_tile, _ = wl.pinned_core_endcap_flatten_v2(
                            spyrrow_mod,
                            data,
                            pieces,
                            bp,
                            copies,
                            slice_period=slice_period,
                            target_n=target_n,
                            seconds=18,
                            workers=workers,
                            seed=next(seeds),
                            policy=policy,
                            validate_fn=validate_layout,
                            rem_tile=rem_t,
                            cap_bump=1,
                            expl_pin=expl_pin,
                        )
                        if pin2_tile is not None:
                            pin2_len = round(pin2_tile.extent, 2)
                            if pin2_tile.extent < best_p_tile.extent - 0.02:
                                best_p_tile = pin2_tile

                    logger.log(
                        "phase3_track_wall",
                        iter=p3_iter,
                        sym=sym,
                        target_n=target_n,
                        k=bp.sets,
                        period=round(bp.period, 2),
                        rho=round(wall_rho(bp), 5),
                        unroll_len=round(unr_tile.extent, 2),
                        pincap_len=round(pin_tile.extent, 2) if pin_tile is not None else None,
                        pincap2_len=pin2_len,
                        pincap_ok=bool(pin_info.get("ok")),
                        expl_pin=expl_pin,
                    )
                    if best_p_tile.extent <= length - tv2.EPSILON:
                        if inc.try_adopt(best_p_tile.variants[0], f"p3_track_{sym}_{p3_iter}"):
                            if inc.best_n >= ub:
                                logger.log("done", reason="reached_ub_p3w", best_n=inc.best_n)
                                return
                            continue
                    prev_a = best_strip_all.get(target_n)
                    cand_w = (
                        best_p_tile.extent,
                        [best_p_tile],
                        [0.0],
                        [0],
                        f"p3_tw_{sym}_{p3_iter}",
                    )
                    if alt_strip_pool:
                        record_strip_all(target_n, cand_w, fam=sym)
                    elif prev_a is None or best_p_tile.extent < prev_a[0] - 0.02:
                        best_strip_all[target_n] = cand_w

        # Step 3.0b (bs_direct only): try direct full-n build for locked Mode B/S if not yet tried at target_n
        if bs_direct and not policy.continuous_allowed and target_n not in direct_tried_n and target_n * per_set <= 300:
            cur_bs_e = best_strip_all.get(target_n)
            if (cur_bs_e is None or cur_bs_e[0] > length + 20.0) and rem_s(squeeze_deadline) >= 42.0:
                direct_tried_n.add(target_n)
                d_sec_p3 = int(min(36, max(12, rem_s(squeeze_deadline) - 12.0)))
                bs_t3, bs_i3 = wl.direct_bs_solve(
                    spyrrow_mod,
                    data,
                    pieces,
                    target_n=target_n,
                    seconds=d_sec_p3,
                    seed=next(seeds),
                    workers=workers,
                    policy=policy,
                    validate_fn=validate_layout,
                    bold_squeeze=True,
                    tag=f"p3_bs_direct_n{target_n}",
                )
                logger.log("phase3_bs_direct", iter=p3_iter, target_n=target_n, sec=d_sec_p3, **{k: v for k, v in bs_i3.items() if k not in ("event", "target_n", "kind", "adopted", "branch", "iter", "sec")})
                if bs_t3 is not None:
                    prev_bs3 = best_strip_all.get(target_n)
                    if prev_bs3 is None or bs_t3.extent < prev_bs3[0] - 0.02:
                        best_strip_all[target_n] = (bs_t3.extent, [bs_t3], [0.0], [0], f"p3_bs_direct_{p3_iter}")
                    if bs_t3.extent <= length - tv2.EPSILON:
                        doc = tv2.combine_chain_to_contest([bs_t3], [0.0], [0], pieces)
                        if inc.try_adopt(doc, f"p3_bs_direct_{p3_iter}"):
                            if inc.best_n >= ub:
                                logger.log("done", reason="reached_ub_p3bs", best_n=inc.best_n)
                                return
                            continue

        # Step 3.1: Track B+Fused Seam-Melt + whole_fwd + 180-deg rev!
        e_all = best_strip_all.get(target_n)
        if (
            can_squeeze
            and e_all is not None
            and e_all[0] <= length * sq_reach
            and e_all[0] < tried_all.get(target_n, math.inf) - 1.5
            and rem_s(squeeze_deadline) >= 14.0
        ):
            cur_len, cur_t, cur_o, cur_v, src_tag = e_all
            cur_fam = best_strip_fams.get(target_n, strip_family_key(src_tag))
            tried_all[target_n] = cur_len
            tb_dl_perf = min(squeeze_deadline, time.monotonic() + 38.0) + mono_to_perf
            tb_fn = (
                wl.track_b_single_tile_tight_y
                if (tight_y_rescue and len(cur_t) == 1)
                else tv2.track_b_seam_squeeze
            )
            new_len, new_t, new_o, new_v, tr = tb_fn(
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
                record_strip_all(target_n, (new_len, new_t, new_o, new_v, f"p3_tb_{p3_iter}"), fam=cur_fam)
            if new_len <= length - tv2.EPSILON:
                doc = tv2.combine_chain_to_contest(new_t, new_o, new_v, pieces)
                if inc.try_adopt(doc, f"p3_track_b_{p3_iter}"):
                    if inc.best_n >= ub:
                        logger.log("done", reason="reached_ub_p3b", best_n=inc.best_n)
                        return
                    continue

        # Step 3.1b (alt_strip_pool only): Track B on structurally distinct runner-up family!
        if alt_strip_pool and can_squeeze and inc.best_n < target_n:
            e_alt = alt_strip_all.get(target_n)
            e_best_now = best_strip_all.get(target_n)
            if (
                e_alt is not None
                and e_alt[0] <= length * sq_reach
                and (e_best_now is None or e_alt[0] <= e_best_now[0] + 45.0)
                and e_alt[0] < tried_alt.get(target_n, math.inf) - 1.5
                and rem_s(squeeze_deadline) >= 18.0
            ):
                alt_len, alt_t, alt_o, alt_v, alt_src = e_alt
                alt_fam = alt_strip_fams.get(target_n, strip_family_key(alt_src))
                tried_alt[target_n] = alt_len
                tb_alt_dl = min(squeeze_deadline, time.monotonic() + 28.0) + mono_to_perf
                tb_alt_fn = (
                    wl.track_b_single_tile_tight_y
                    if (tight_y_rescue and len(alt_t) == 1)
                    else tv2.track_b_seam_squeeze
                )
                anew_len, anew_t, anew_o, anew_v, atr = tb_alt_fn(
                    spyrrow_mod,
                    data,
                    pieces,
                    alt_t,
                    alt_o,
                    alt_v,
                    target_n=target_n,
                    workers=workers,
                    deadline=tb_alt_dl,
                    policy=policy,
                    validate_fn=validate_layout,
                    seed_iter=seeds,
                )
                logger.log(
                    "phase3_track_b_alt",
                    iter=p3_iter,
                    target_n=target_n,
                    src=alt_src,
                    fam=alt_fam,
                    init_tiles=len(alt_t),
                    before=round(alt_len, 2),
                    after=round(anew_len, 2),
                    stages=atr,
                )
                if anew_len < alt_len - 0.02:
                    record_strip_all(target_n, (anew_len, anew_t, anew_o, anew_v, f"p3_tba_{p3_iter}"), fam=alt_fam)
                if anew_len <= length - tv2.EPSILON:
                    doc = tv2.combine_chain_to_contest(anew_t, anew_o, anew_v, pieces)
                    if inc.try_adopt(doc, f"p3_track_b_alt_{p3_iter}"):
                        if inc.best_n >= ub:
                            logger.log("done", reason="reached_ub_p3ba", best_n=inc.best_n)
                            return
                        continue

        # Step 3.2: Track A Pure-Discrete Unlocked Cumulative Group Squeeze!
        e_disc = best_strip_disc.get(target_n)
        e_all_check = best_strip_all.get(target_n)
        skip_disc_for_razor = should_skip_track_a(
            e_all_check[0] if e_all_check is not None else None,
            e_disc[0] if e_disc is not None else None,
            length,
            smart_track_a,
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
            if smart_track_a:
                ta_cap = min(40.0, max(16.0, rem_b - reserve_res))
            else:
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
                cand_ta = (new_len, new_t, new_o, new_v, f"p3_ta_{p3_iter}")
                if alt_strip_pool:
                    record_strip_all(target_n, cand_ta, fam="flat")
                elif prev_a is None or new_len < prev_a[0] - 0.02:
                    best_strip_all[target_n] = cand_ta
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

        # Step 3.3: Razor-Fine / Deep Exploration 180-deg Rescue (or Rust continuous_compact.rs in wp23_cc_p33)!
        best_e = best_overall_entry(target_n)
        rc = rescue_cnt.get(target_n, 0)
        min_res_rem = 15.0 if (safe_deadline or (mode == "B" and tilt_deg > 0.0)) else 11.0
        use_cc_step33 = bool(cc_ready and wp23_cc_stage == "step33" and rc < wp23_cc_max)
        use_geonest_step33 = bool(geonest_unpin and rc < geonest_max_calls)
        if (
            can_squeeze
            and best_e is not None
            and (
                length < best_e[0] <= length + 45.0
                or (adaptive_bigset_reach and length < best_e[0] <= length + res_mm)
                or (use_cc_step33 and length < best_e[0] <= length + wp23_cc_reach)
                or (use_geonest_step33 and length < best_e[0] <= length + max(geonest_reach_mm, 0.012 * length))
            )
            and rc < 3
            and rem_b >= min_res_rem
        ):
            rescue_cnt[target_n] = rc + 1
            cur_len, cur_t, cur_o, cur_v, src_tag = best_e
            cur_fam = best_strip_fams.get(target_n, strip_family_key(src_tag))
            r_pad = 4.5 if (safe_deadline or (mode == "B" and tilt_deg > 0.0)) else 1.5
            r_sec = int(
                min(
                    wp23_cc_sec if use_cc_step33 else (geonest_sec if use_geonest_step33 else 18),
                    max(8, rem_b - r_pad),
                )
            )
            if use_geonest_step33 and not use_cc_step33:
                g_rev = bool(policy.allow_180_flip and (rc % 2 == 1))
                sq_g, out_g, g_info = wl.geonest_blocker_unpin_squeeze(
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
                    reverse_strip=g_rev,
                )
                logger.log(
                    "phase3_geonest_unpin",
                    iter=p3_iter,
                    idx=rc,
                    target_n=target_n,
                    src=src_tag,
                    reverse=g_rev,
                    before=round(cur_len, 2),
                    after=round(out_g, 2) if math.isfinite(out_g) else None,
                    sec=r_sec,
                    ok=bool(g_info.get("ok")),
                    n_free=g_info.get("n_free"),
                    n_pinned_local=g_info.get("n_pinned_local"),
                    n_core_untouched=g_info.get("n_core_untouched"),
                    reason=g_info.get("reason"),
                )
                if sq_g is not None and out_g < cur_len - 0.02:
                    record_strip_all(target_n, (out_g, [sq_g], [0.0], [0], f"p3_geonest_{rc}"), fam=cur_fam)
                    if out_g <= length - tv2.EPSILON:
                        doc = tv2.combine_chain_to_contest([sq_g], [0.0], [0], pieces)
                        if inc.try_adopt(doc, f"p3_geonest_{rc}"):
                            if inc.best_n >= ub:
                                logger.log("done", reason="reached_ub_geonest", best_n=inc.best_n)
                                return
                            continue
                continue
            rev_flag = bool(policy.allow_180_flip and (rc % 2 == 0))
            ov_res = SQUEEZE_OVERRIDES_RAZOR if (cur_len <= length + 18.0) else tv2.SQUEEZE_OVERRIDES_EXPLORE
            expl_res = 3
            min_rel = rescue_min_relief(cur_len, length, rc, tight_margin_rescue)
            res_mode = "normal"
            if alt_strip_pool and not use_cc_step33:
                if rc == 1 and last_rescue_gain.get(target_n, 0.0) < 2.0:
                    alt_e = alt_strip_all.get(target_n)
                    if alt_e is not None and alt_e[0] <= best_e[0] + 35.0:
                        cur_len, cur_t, cur_o, cur_v, src_tag = alt_e
                        cur_fam = alt_strip_fams.get(target_n, strip_family_key(src_tag))
                        expl_res = 4
                        ov_res = tv2.SQUEEZE_OVERRIDES_EXPLORE
                        res_mode = "alt_start"
                    else:
                        expl_res = 6
                        ov_res = SQUEEZE_OVERRIDES_BOLD_ESCAPE
                        rev_flag = bool(policy.allow_180_flip)
                        res_mode = "bold_escape"
                elif rc == 2:
                    ov_res = SQUEEZE_OVERRIDES_RAZOR
                    min_rel = rescue_min_relief(cur_len, length, rc, True)
                    res_mode = "razor_tight"
            if use_cc_step33:
                sq_res, out_res = wl.whole_strip_cc_squeeze(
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
                    min_start_relief=rescue_min_relief(cur_len, length, rc, wp23_cc_tight_relief),
                )
                logger.log(
                    "wp23_cc",
                    stage="step33",
                    iter=p3_iter,
                    idx=rc,
                    target_n=target_n,
                    src=src_tag,
                    before=round(cur_len, 2),
                    after=round(out_res, 2) if math.isfinite(out_res) else None,
                    sec=r_sec,
                )
                if sq_res is not None and out_res < cur_len - 0.02:
                    best_strip_all[target_n] = (out_res, [sq_res], [0.0], [0], f"p3_cc_{rc}")
                    if out_res <= length - tv2.EPSILON:
                        doc = tv2.combine_chain_to_contest([sq_res], [0.0], [0], pieces)
                        if inc.try_adopt(doc, f"p3_cc_{rc}"):
                            if inc.best_n >= ub:
                                logger.log("done", reason="reached_ub_cc", best_n=inc.best_n)
                                return
                            continue
                continue
            if tight_y_rescue:
                sq_res, out_res = wl.whole_strip_spyrrow_squeeze_tight_y(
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
                    exploration_s=expl_res,
                    custom_overrides=ov_res,
                    reverse_strip=rev_flag,
                    min_start_relief=min_rel,
                )
            else:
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
                    exploration_s=expl_res,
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
                **({"mode": res_mode, "fam": cur_fam} if alt_strip_pool else {}),
            )
            gain_res = (cur_len - out_res) if (sq_res is not None and math.isfinite(out_res)) else 0.0
            if alt_strip_pool:
                last_rescue_gain[target_n] = max(0.0, gain_res)
            if sq_res is not None and out_res < cur_len - 0.02:
                record_strip_all(target_n, (out_res, [sq_res], [0.0], [0], f"p3_res_{rc}"), fam=cur_fam)
                if out_res <= length - tv2.EPSILON:
                    doc = tv2.combine_chain_to_contest([sq_res], [0.0], [0], pieces)
                    if inc.try_adopt(doc, f"p3_rescue_{rc}"):
                        if inc.best_n >= ub:
                            logger.log("done", reason="reached_ub_res", best_n=inc.best_n)
                            return
                        continue
            continue

        # Step 3.4: Tri-Symmetry Reroll Wave [Flat, p1, p2]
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
                td = tv2.build_tile_spyrrow(spyrrow_mod, data, pieces, _whole_counts(k_sz), sets=k_sz, seconds=b_w, seed=sb, workers=1, policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag=f"p3w{p3_iter}_f{idx}")
                if td is None:
                    return ("flat", None, None)
                tsq = tv2.squeeze_placed_spyrrow(spyrrow_mod, data, pieces, td.placed[0], td.extent, td.counts, sets=k_sz, seconds=s_w, seed=ssq, workers=1, policy=policy, validate_fn=validate_layout, start_relief=td.relief, exploration_s=2, tag=f"p3w{p3_iter}_fsq{idx}") if can_squeeze else None
                return ("flat", td, tsq)
            return _run

        def _make_wall_w(sym: str, k_sz: int):
            sb, ssq = next(seeds), next(seeds)
            bfn = up.build_periodic_tile_spyrrow if sym == "p1" else bj.build_p2_tile_spyrrow
            sfn = up.squeeze_periodic_tile_spyrrow if sym == "p1" else bj.squeeze_p2_tile_spyrrow
            def _run():
                pd = bfn(spyrrow_mod, data, pieces, _whole_counts(k_sz), sets=k_sz, seconds=b_w, seed=sb, workers=1, policy=policy, tag=f"p3w{p3_iter}_{sym}_d")
                if pd is None:
                    return (sym, None, None)
                psq = sfn(spyrrow_mod, data, pieces, pd, seconds=s_w, seed=ssq, workers=1, policy=policy, exploration_s=2, tag=f"p3w{p3_iter}_{sym}_sq")
                return (sym, pd, psq)
            return _run

        w_jobs = [_make_flat_w(k_m, 0)]
        if workers >= 2:
            w_jobs.append(_make_wall_w("p1", k_p1) if k_p1 is not None else _make_flat_w(guess, 1))
        if workers >= 3:
            w_jobs.append(_make_wall_w("p2", k_p2) if k_p2 is not None else _make_flat_w(k_m, 2))

        for res in tv2.run_parallel_jobs(w_jobs):
            if not res:
                continue
            if res[0] == "flat":
                add_discrete(res[1])
                add_continuous(res[2])
            else:
                add_wall(res[0], res[1])
                add_wall(res[0], res[2])
        evaluate_dp(f"p3w{p3_iter}")

    # ------------------------------------------------------------------
    # Phase 3.5 (wp22_cavity only): Cavity Ruin-and-Recreate on the best N+1 strip, before SLP
    # ------------------------------------------------------------------
    if cavity_on and inc.best_n < ub:
        cav_t = inc.best_n + 1
        cav_e = best_overall_entry(cav_t)
        rem_cav = rem_s(work_deadline)
        if cav_e is None or not (length < cav_e[0] <= length * SQUEEZE_REACH_ALL):
            logger.log("wp22_cavity_skip", reason="no_strip_in_reach", target_n=cav_t, strip_len=round(cav_e[0], 2) if cav_e else None)
        elif not cavity_can_run(rem_cav, cavity_s, slp_reserve):
            logger.log("wp22_cavity_skip", reason="no_time", target_n=cav_t, rem_s=round(rem_cav, 2), need_s=cavity_s + slp_reserve)
        else:
            import cavity_lns as cav_mod  # opt-in only; shipped in the GHA payload as cavity_lns.py

            c_len, c_t, c_o, c_v, c_src = cav_e
            c_tuples, _ = tv2.chain_to_placed_tuples(c_t, c_o, c_v, pieces, add_circle_slack=False)
            _, c_norm, _, _ = tv2._layout_from_placed_tuples(c_tuples, pieces)
            c_cfg = cav_mod.CavityConfig(seconds=int(cavity_s), seed=next(seeds), workers=workers, order=cavity_order)
            c_new, c_info = cav_mod.cavity_ruin_recreate(
                spyrrow_mod, data, pieces, c_norm, cfg=c_cfg, policy=policy, validate_fn=validate_layout,
                start_relief=min(max(t.relief for t in c_t), tv2.SQUEEZE_RELIEF_MAX),
            )
            for ev in c_cfg.events:
                logger.log("wp22_" + str(ev.get("event")), **{k: v for k, v in ev.items() if k != "event"})
            adopted_c = False
            if c_new is not None:
                c_layout, c_norm2, c_ext, _ = tv2._layout_from_placed_tuples(c_new, pieces)
                if c_ext < c_len - 0.02:
                    c_tile = tv2.Tile(
                        sets=cav_t, extent=c_ext, layout=c_layout, pieces=pieces, width=width, placed_tuples=c_norm2,
                        allow_180_flip=policy.allow_180_flip, tag="p3_cavity", relief=min(max(t.relief for t in c_t), tv2.SQUEEZE_RELIEF_MAX),
                    )
                    best_strip_all[cav_t] = (c_ext, [c_tile], [0.0], [0], "p3_cavity")
                    if c_ext <= length - tv2.EPSILON:
                        adopted_c = inc.try_adopt(tv2.combine_chain_to_contest([c_tile], [0.0], [0], pieces), "p3_cavity")
            logger.log(
                "wp22_cavity_done", target_n=cav_t, src=c_src, before=round(c_len, 2), ok=bool(c_info.get("ok")),
                reason=c_info.get("reason"), after=c_info.get("extent_out"), gain_mm=c_info.get("gain_mm"), adopted=adopted_c,
            )

    # ------------------------------------------------------------------
    # Phase 4a (wp23_cc_final only): the idle tail before the SLP finisher -> one more Rust compactor call
    # ------------------------------------------------------------------
    if cc_ready and wp23_cc_final and inc.best_n < ub:
        t_fin = inc.best_n + 1
        e_fin = best_overall_entry(t_fin)
        fin_sec = wp23_cc_final_seconds(rem_s(work_deadline), wp23_cc_final_max_s)
        if e_fin is not None and length < e_fin[0] <= length + wp23_cc_final_reach and fin_sec >= 5:
            f_len, f_t, f_o, f_v, f_src = e_fin
            sq_f, out_f = wl.whole_strip_cc_squeeze(
                spyrrow_mod, data, pieces, f_t, f_o, f_v, target_n=t_fin, workers=workers, seconds=fin_sec,
                seed=next(seeds), policy=policy, validate_fn=validate_layout,
                min_start_relief=rescue_min_relief(f_len, length, 0, wp23_cc_tight_relief),
            )
            logger.log(
                "wp23_cc", stage="final", iter=p3_iter, idx=0, target_n=t_fin, src=f_src, before=round(f_len, 2),
                after=round(out_f, 2) if math.isfinite(out_f) else None, sec=fin_sec,
            )
            if sq_f is not None and out_f < f_len - 0.02:
                best_strip_all[t_fin] = (out_f, [sq_f], [0.0], [0], "p4_cc_final")
                if out_f <= length - tv2.EPSILON:
                    inc.try_adopt(tv2.combine_chain_to_contest([sq_f], [0.0], [0], pieces), "p4_cc_final")

    # ------------------------------------------------------------------
    # Phase 4 (~290-294.5s, <= 4.2s): Coupled Rigid-Body HiGHS SLP Finisher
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
        logger.log("phase4_slp_compact", target_n=target_n, src=src_tag, before=round(init_len, 2), after=round(slp_ext, 2), stats=slp_st)
        if slp_ext < init_len - 0.01:
            layout_slp, _, ext_slp, _ = tv2._layout_from_placed_tuples(slp_tuples, pieces)
            if ext_slp <= length - tv2.EPSILON:
                inc.try_adopt(layout_slp, "p4_slp_highs")

    nxt_final = best_overall_entry(inc.best_n + 1)
    dump_next_strip(
        os.environ.get("WP23_DUMP_NEXT"), nxt_final, pieces,
        target_n=inc.best_n + 1, length=length, width=width, rotated=rotated, logger=logger,
    )
    logger.log(
        "done",
        reason="budget_complete",
        best_n=inc.best_n,
        best_source=inc.best_source,
        best_gap_lb=inc.best_gap_lb,
        best_next_len=round(nxt_final[0], 2) if nxt_final else None,
        p1_best_rho=round(wall_rho(best_p1()), 5) if best_p1() else None,
        p2_best_rho=round(wall_rho(best_p2()), 5) if best_p2() else None,
        wall_s=round(time.monotonic() - T0, 3),
    )


def main() -> int:
    if len(sys.argv) != 6:
        print("Usage: python trial_wallpaper.py <input> <output> <events> <budget> <seed>", file=sys.stderr)
        return 2
    inp_path = Path(sys.argv[1]).resolve()
    out_path = Path(sys.argv[2]).resolve()
    events_path = Path(sys.argv[3]).resolve()
    budget_s = float(sys.argv[4])
    seed = int(sys.argv[5])
    mode = os.environ.get("BOLT_ORIENTATION_MODE", "Z")
    variant = os.environ.get("BOLT_PER_VARIANT", "wp2_router_optcut_explpin")

    orig_data = load_json_text(inp_path.read_text(encoding="utf-8-sig"))
    logger = EventLogger(events_path)
    solve_wallpaper_router(orig_data, out_path, logger, budget_s=budget_s, seed=seed, mode=mode, variant=variant)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
