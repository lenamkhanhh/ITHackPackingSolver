"""Unit tests for opt-in wp23_p3smart and wp23_p3smart_dual Phase-3 polish upgrades."""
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


class TestWp23Polish(unittest.TestCase):
    def test_profiles_are_strict_supersets_of_wp22_final_z(self):
        import trial_wallpaper as tw

        base = dict(tw.VARIANT_PROFILES["wp22_final_z"])
        self.assertFalse(base.get("smart_track_a", False))
        self.assertFalse(base.get("dual_wall_track", False))
        self.assertFalse(base.get("tight_margin_rescue", False))

        p1 = dict(tw.VARIANT_PROFILES["wp23_p3smart"])
        self.assertIs(p1.pop("smart_track_a"), True)
        self.assertIs(p1.pop("dual_wall_track"), True)
        self.assertIs(p1.pop("tight_margin_rescue"), True)
        self.assertEqual(p1, base)

        p2 = dict(tw.VARIANT_PROFILES["wp23_p3smart_dual"])
        self.assertAlmostEqual(p2["p2_dual_margin_pp"], 0.0045)
        self.assertIs(p2["smart_track_a"], True)
        self.assertIs(p2["dual_wall_track"], True)
        self.assertIs(p2["tight_margin_rescue"], True)

    def test_wall_cand_passes_gate(self):
        from trial_wallpaper import wall_cand_passes_gate

        # Legacy rule: raw_est < cur_flat_len - 45.0 kills runner-up symmetry at 6025 vs post-ExplPin 6035
        self.assertFalse(wall_cand_passes_gate(6025.0, 6035.0, 6000.0, 45.0, 1.07, "p3_tb_1", False))
        # New dual_wall_track rule allows runner-up symmetry after post-ExplPin p3_tb/p3_tw
        self.assertTrue(wall_cand_passes_gate(6025.0, 6035.0, 6000.0, 45.0, 1.07, "p3_tb_1", True))
        self.assertTrue(wall_cand_passes_gate(6075.0, 6035.0, 6000.0, 45.0, 1.07, "p3_tw_p1_1", True))
        self.assertFalse(wall_cand_passes_gate(6090.0, 6035.0, 6000.0, 45.0, 1.07, "p3_tw_p1_1", True))
        # Never distract a <= +15mm near-miss strip (e.g. 6003mm) with a runner-up symmetry!
        self.assertFalse(wall_cand_passes_gate(6040.0, 6003.0, 6000.0, 45.0, 1.07, "p3_res_0", True))
        # Still enforces core_margin_mm against raw DP flat strip (before Track W/B)
        self.assertFalse(wall_cand_passes_gate(6025.0, 6035.0, 6000.0, 45.0, 1.07, "all_p2", True))
        # Always respects PERIODIC_REACH
        self.assertFalse(wall_cand_passes_gate(6500.0, 6500.0, 6000.0, 45.0, 1.07, "p3_tb_1", True))

    def test_should_skip_track_a(self):
        from trial_wallpaper import should_skip_track_a

        # Legacy skips only <=6015 vs >6080
        self.assertTrue(should_skip_track_a(6012.0, 6090.0, 6000.0, False))
        self.assertFalse(should_skip_track_a(6032.0, 6150.0, 6000.0, False))
        # Smart skips hopeless 6150mm discrete strip when Track B is at 6032mm (set_000879/000153/000753)
        self.assertTrue(should_skip_track_a(6032.0, 6150.0, 6000.0, True))
        # Preserves close discrete strip like set_000203 (6015.3 vs 6101.4)
        self.assertFalse(should_skip_track_a(6015.3, 6101.4, 6000.0, True))
        self.assertFalse(should_skip_track_a(6060.0, 6140.0, 6000.0, True))

    def test_rescue_min_relief(self):
        from trial_wallpaper import rescue_min_relief

        self.assertAlmostEqual(rescue_min_relief(6010.0, 6000.0, 0, True), 0.0048)
        self.assertAlmostEqual(rescue_min_relief(6015.5, 6000.0, 1, True), 0.0048)
        self.assertEqual(rescue_min_relief(6010.0, 6000.0, 0, False), 0.0)
        self.assertEqual(rescue_min_relief(6025.0, 6000.0, 0, True), 0.0)


if __name__ == "__main__":
    unittest.main()
