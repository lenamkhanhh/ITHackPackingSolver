"""Unit tests for the opt-in `wp25_geonest_unpin` variant (GeoNest blocker-only local unpin)."""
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


class TestWp25Geonest(unittest.TestCase):
    def test_profile_is_final_z_plus_geonest_keys(self):
        import trial_wallpaper as tw

        base = dict(tw.VARIANT_PROFILES["wp22_final_z"])
        cand = dict(tw.VARIANT_PROFILES["wp25_geonest_unpin"])
        extra = {k: cand.pop(k) for k in ("geonest_unpin", "geonest_reach_mm", "geonest_max_calls", "geonest_sec")}
        self.assertEqual(cand, base)
        self.assertEqual(
            extra,
            {"geonest_unpin": True, "geonest_reach_mm": 85.0, "geonest_max_calls": 2, "geonest_sec": 18},
        )
        for name, p in tw.VARIANT_PROFILES.items():
            if name != "wp25_geonest_unpin":
                self.assertFalse(p.get("geonest_unpin", False), name)

    def test_select_blocker_window_partition_and_bounds(self):
        import unroll_periodic as up
        import wallpaper_lib as wl
        from validate_layout import read_problem

        problem = {
            "L": 1000,
            "W": 200,
            "pieces": [{"id": "b", "quantity": 1, "vertices": [[0, 0], [40, 0], [40, 40], [0, 40]]}],
        }
        _, _, pieces = read_problem(problem)
        # 20 columns x 4 rows = 80 blocks from x=0 to x=1040 (excess=40 mm), leave a clear pocket near x=800, y=100
        tuples = []
        for col in range(21):
            x = col * 50.0
            for row in range(4):
                y = 4.0 + row * 48.0
                if col == 16 and row in (1, 2):
                    continue  # interior pocket
                tuples.append(("b", 0.0, x, y))

        core, pinned_local, free, barrier_x, meta = wl.geonest_select_blocker_window(
            tuples, pieces, length=1000.0, width=200.0, max_free=24, min_free=10
        )
        self.assertTrue(meta["ok"])
        self.assertEqual(len(core) + len(pinned_local) + len(free), len(tuples))
        self.assertLessEqual(len(free), 24)
        self.assertGreaterEqual(len(free), meta["n_overflow"])
        self.assertLessEqual(meta["pinned_max_x"], 1000.0 - 25.0 + 1e-6)
        self.assertIsNotNone(barrier_x)
        for pid, ang, tx, ty in core:
            b = up._piece_geom(pid, ang, tx, ty, pieces)[2]
            self.assertLessEqual(b[2], barrier_x + 1e-6)
        self.assertTrue(len(core) > 0 and len(pinned_local) > 0)

    def test_mini_garment_literal_preserved(self):
        src = (ROOT / "experiments" / "wallpaper_router" / "trial_wallpaper.py").read_text(encoding="utf-8")
        self.assertIn("length < best_e[0] <= length + 45.0", src)


if __name__ == "__main__":
    unittest.main()
