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

    def test_10_account_weighted_schedule_fits_one_wave(self):
        import build_wallpaper_config as bwc
        repos = bwc.build_weighted_repos()
        self.assertEqual(len(repos), 10)
        self.assertEqual(len({r["owner"] for r in repos}), 10)
        fast = [r for r in repos if r["max_parallel"] == 20]
        new_r = [r for r in repos if r["max_parallel"] == 6]
        self.assertEqual(len(fast), 6)
        self.assertEqual(len(new_r), 4)
        # Total 1-wave capacity = 6*20 + 4*6 = 144 >= 120 jobs!
        self.assertGreaterEqual(sum(r["max_parallel"] for r in repos), 120)


if __name__ == "__main__":
    unittest.main()
