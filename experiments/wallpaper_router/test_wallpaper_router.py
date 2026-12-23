"""Strict local unit tests for Wallpaper Router (`unroll_p2_optimal_cut`, `expl_pin`, `direct_full_n`)."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
for _p in (
    ROOT / "experiments" / "hybrid_v1" / "frozen" / "checker",
    ROOT / "experiments" / "hybrid_v1" / "frozen" / "solver",
    ROOT / "experiments" / "hybrid_v1" / "frozen" / "vinh",
    ROOT / "experiments" / "bolt_z300",
    ROOT / "experiments" / "periodic_x",
    ROOT / "experiments" / "bigjump_v3",
    ROOT / "experiments" / "wallpaper_router",
):
    sys.path.insert(0, str(_p))

from checker import check as checker_check  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402
import safety  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402
import wallpaper_lib as wl  # noqa: E402


class _Piece:
    def __init__(self, pid: str, verts: list[tuple[float, float]], qty: int = 1):
        from shapely.geometry import Polygon
        self.id = pid
        self.vertices = verts
        self.radius = 0.0
        self.quantity = qty
        self.area = float(Polygon(verts).area)


class TestWallpaperRouter(unittest.TestCase):
    def test_p2_optimal_cut_even_and_odd_pass_official_checker(self):
        trap = [(0.0, 0.0), (60.0, 0.0), (20.0, 100.0), (0.0, 100.0)]
        pieces = {"T": _Piece("T", trap, qty=1)}
        tile = up.PeriodicTile(
            sets=1,
            period=48.0,
            placed_tuples=[("T", 0.0, 2.0, 8.0)],
            counts={"T": 1},
            width=120.0,
            tag="test_p2_opt",
        )
        tile.y_mirror = 120.0  # type: ignore[attr-defined]
        policy = OrientationPolicy(mode="Z")

        for q in (6, 7, 8):
            out_tile, info = wl.unroll_p2_optcut_to_target_tile(
                tile, pieces, target_n=q, policy=policy, use_optcut=True
            )
            problem = {
                "L": int(out_tile.extent) + 10,
                "W": 120,
                "min_gap": 1.0,
                "pieces": [{"id": "T", "vertices": [[float(x), float(y)] for x, y in trap], "quantity": 1}],
            }
            res = checker_check(problem, out_tile.variants[0])
            self.assertTrue(res["valid"], f"Checker failed for q={q}: {res}")
            self.assertEqual(res["n"], q)
            audit = safety.margin_audit(problem, out_tile.variants[0], required=1.0001)
            self.assertTrue(audit["margin_ok"], f"Margin failed for q={q}: {audit}")
            self.assertGreater(info["slice_period"], 0.0)

    def test_11_account_weighted_schedule_fits_one_wave(self):
        import build_wallpaper_config as bwc
        repos = bwc.build_weighted_repos()
        self.assertEqual(len(repos), 11)
        self.assertEqual(len({r["owner"] for r in repos}), 11)
        fast = [r for r in repos if r["max_parallel"] == 20]
        ramp = [r for r in repos if r["max_parallel"] < 20]
        self.assertEqual(len(fast), 8)
        self.assertEqual(len(ramp), 3)
        # Total 1-wave capacity = 8*20 + 11 + 11 + 10 = 192 jobs!
        self.assertEqual(sum(r["max_parallel"] for r in repos), 192)

    def test_wp21_variants_and_mode_s_orientation_guard(self):
        import trial_wallpaper as tw
        for v in ("wp21_cleanfix", "wp21_remtax", "wp21_multistart", "wp21_dualwall_p2", "wp21_ms_dual", "wp21_flat_only"):
            self.assertIn(v, tw.VARIANT_PROFILES)
        pol_s = OrientationPolicy(mode="S")
        pol_b = OrientationPolicy(mode="B")
        self.assertFalse(pol_s.allow_180_flip)
        self.assertFalse(pol_s.continuous_allowed)
        self.assertTrue(pol_b.allow_180_flip)
        self.assertFalse(pol_b.continuous_allowed)

    def test_orientation_lock_verifier(self):
        import bs_pair_runner as bpr
        trap = [[0.0, 0.0], [60.0, 0.0], [20.0, 100.0], [0.0, 100.0]]
        prob = {"L": 500, "W": 120, "pieces": [{"id": "T", "vertices": trap, "quantity": 1}]}
        sol_0 = {"placements": [{"piece_id": "T", "set_id": 1, "vertices": [[x + 5.0, y + 5.0] for x, y in trap]}]}
        sol_180 = {"placements": [{"piece_id": "T", "set_id": 1, "vertices": [[100.0 - x, 110.0 - y] for x, y in trap]}]}
        sol_90 = {"placements": [{"piece_id": "T", "set_id": 1, "vertices": [[-y + 110.0, x + 5.0] for x, y in trap]}]}
        self.assertTrue(bpr.check_orientation_compliance(prob, sol_0, "S")["ok"])
        self.assertFalse(bpr.check_orientation_compliance(prob, sol_180, "S")["ok"])
        self.assertTrue(bpr.check_orientation_compliance(prob, sol_0, "B")["ok"])
        self.assertTrue(bpr.check_orientation_compliance(prob, sol_180, "B")["ok"])
        self.assertFalse(bpr.check_orientation_compliance(prob, sol_90, "B")["ok"])

    def test_wp22_champ_z_profile_and_tight_y_regression(self):
        import trial_wallpaper as tw

        self.assertNotIn("tight_y_rescue", tw.VARIANT_PROFILES["wp21_cleanfix"])
        prof = tw.VARIANT_PROFILES["wp22_champ_z"]
        self.assertTrue(prof["tight_y_rescue"])
        self.assertTrue(prof["clean_flat_guard"])
        self.assertTrue(prof["safe_deadline"])
        self.assertEqual(prof["wall_override_pp"], 0.020)

        rect = [(0.0, 0.0), (100.0, 0.0), (100.0, 50.0), (0.0, 50.0)]
        pieces = {"R": _Piece("R", rect, qty=2)}
        placed = [("R", 0.0, 0.0, 0.0), ("R", 0.0, 0.0, 1449.996)]
        problem = {"L": 6000, "W": 1500, "pieces": [{"id": "R", "vertices": [[x, y] for x, y in rect], "quantity": 2}]}
        captured: dict[str, float] = {}

        class _MockPlaced:
            def __init__(self, pid, trans, rot):
                self.id = pid
                self.translation = trans
                self.rotation = rot
                self.reflected = False

        class _MockSol:
            def __init__(self, w, items):
                self.width = w
                self.placed_items = items

        class _MockInst:
            def __init__(self, name, h, items):
                self.h = float(h)

            def solve(self, cfg, initial_solution=None, overrides=None):
                sep = float(cfg["min_items_separation"])
                ys = [it.translation[1] for it in initial_solution.placed_items]
                y_min, y_max = min(ys), max(ys) + 50.0
                captured.update(sep=sep, strip_h=self.h, y_min=y_min, y_max=y_max)
                if y_min < sep or y_max > self.h - sep:
                    raise ValueError(f"infeasible y=[{y_min}, {y_max}] vs [{sep}, {self.h - sep}]")
                return _MockSol(initial_solution.width, initial_solution.placed_items)

        class _MockMod:
            Item = lambda *a, **kw: a
            PlacedItem = _MockPlaced
            StripPackingSolution = _MockSol
            StripPackingInstance = _MockInst
            StripPackingConfig = lambda **kw: kw

        out = wl.squeeze_placed_spyrrow_tight_y(
            _MockMod, problem, pieces, placed, 100.0, {"R": 2},
            sets=1, seconds=10, seed=42, workers=1,
            policy=OrientationPolicy(mode="Z"),
            validate_fn=lambda p, l: {"valid": True},
        )
        self.assertIsNotNone(out, f"tight_y failed: {captured}")
        self.assertGreater(captured["y_min"], captured["sep"])
        self.assertLess(captured["y_max"], captured["strip_h"] - captured["sep"])
        self.assertLessEqual(captured["strip_h"] - 2.0 * captured["sep"], 1500.0 + 1e-6)


if __name__ == "__main__":
    unittest.main()
