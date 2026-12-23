"""Nghich ly set_000347 Mode B: p2 rho 87.68% ma van 36 < 37. Tinh thue luong tu q*P + rem tu so lieu log."""
import json
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
for sub in ("wallpaper_router", "bigjump_v3", "periodic_x", "bolt_z300", "hybrid_v1/frozen/checker", "hybrid_v1/frozen/solver", "hybrid_v1/frozen/vinh"):
    sys.path.insert(0, os.path.join(ROOT, "experiments", sub))
from validate_layout import read_problem  # noqa: E402
import bigjump_lib as bj  # noqa: E402
import tile_v2 as tv2  # noqa: E402
from trial_wallpaper import choose_p1_k  # noqa: E402

rows = [("set_000347", 0.87678, 0.67645, 37, 6115.09), ("set_000347", 0.87216, 0.75293, 37, 6093.41), ("set_000465", 0.82766, 0.69481, 33, 6407.89), ("set_000673", 0.81713, 0.7968, 9, 6054.01), ("set_000771", 0.78847, 0.77117, 16, 6099.35)]
for case, p2r, fr, target, nxt in rows:
    data = json.load(open(os.path.join(ROOT, "bench", "data", "dev", case + ".json"), encoding="utf-8-sig"))
    L, W, pieces = read_problem(data)
    A = sum(p.area * p.quantity for p in pieces.values())
    per_set = sum(p.quantity for p in pieces.values())
    ub = math.floor(L * W / A + 1e-6)
    guess = max(1, min(ub, round(tv2.ITEMS_PER_TILE / max(1, per_set))))
    k2 = bj.choose_p2_k(pieces, W, L, ub)
    P = k2[0] * A / (p2r * W)
    q, r = divmod(target, k2[0])
    core = q * P
    need_flat = target * A / (L * W)
    rem_budget = L - core
    rem_rho_needed = (r * A / (rem_budget * W)) if (r and rem_budget > 0) else None
    print(case, "per_set", per_set, "ub", ub, "guess", guess, "k_p2", k2, "P", round(P, 1), "target", target, "q", q, "rem", r,
          "core_len", round(core, 1), "rem_len_left", round(rem_budget, 1), "rho_for_rem", None if rem_rho_needed is None else round(rem_rho_needed, 3),
          "flat_rho_trial", fr, "rho_target_over_L", round(need_flat, 4), "logged_next", nxt, "ideal_p2_only_len", round(target * A / (p2r * W), 1))
