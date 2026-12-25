"""Unit tests for the opt-in `wp22_remfix` variant (Wall Phase-2 remainder rebuild) and the case-filtered GHA wave.

Guards: (1) wp21_cleanfix / wp21_flat_only profiles untouched and no other variant sets `rem_rebuild_quick`;
(2) wp22_remfix = wp21_cleanfix + that one flag; (3) the pure gate `need_rem_tile` keeps the old rule when the flag
is off and only widens it for `quick*` tiles when on; (4) `--cases` filtering and per-run-tag file names.
"""
from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace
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

WP21_CLEANFIX = {
    "gate_pp": 0.0065, "flat_guard_mm": 20.0, "core_margin_mm": 15.0, "use_optcut": True, "expl_pin": True,
    "use_direct_smalln": False, "use_rem_tax": False, "p1a_multistart": 1, "p2_dual_margin_pp": 0.0,
    "use_wallpaper": True,
}
QUICK = SimpleNamespace(tag="quick1")
BUILT = SimpleNamespace(tag="p2f_sq_k1")


class TestWp22Remfix(unittest.TestCase):
    def test_profiles(self):
        import trial_wallpaper as tw

        self.assertEqual(tw.VARIANT_PROFILES["wp21_cleanfix"], WP21_CLEANFIX)
        prof = dict(tw.VARIANT_PROFILES["wp22_remfix"])
        self.assertIs(prof.pop("rem_rebuild_quick"), True)
        self.assertEqual(prof, WP21_CLEANFIX)
        for name, p in tw.VARIANT_PROFILES.items():
            if name not in ("wp22_remfix", "wp22_final_z", "wp23_p3smart", "wp23_p3smart_dual", "wp23_cc_z", "wp23_cc_p33", "wp23_cc_p33x", "wp24_bj_div", "wp25_geonest_unpin", "wp26_fine_angle", "wp26_bs_direct"):
                self.assertFalse(p.get("rem_rebuild_quick", False), name)

    def test_gate_old_rule_unchanged(self):
        from trial_wallpaper import need_rem_tile

        # Old rule: rem_per > 0 and best_for(rem_per) is None.
        for rem_per in (0, 1, 3):
            for tile in (None, QUICK, BUILT):
                old = rem_per > 0 and tile is None
                self.assertEqual(need_rem_tile(rem_per, tile, False), old, (rem_per, tile))

    def test_gate_remfix(self):
        from trial_wallpaper import need_rem_tile

        self.assertTrue(need_rem_tile(1, QUICK, True))  # only quick1 -> open (set_000153: 29 % 2 = 1)
        self.assertTrue(need_rem_tile(1, None, True))
        self.assertFalse(need_rem_tile(1, BUILT, True))  # a real remainder tile -> closed
        self.assertFalse(need_rem_tile(0, QUICK, True))  # no remainder -> closed
        self.assertFalse(need_rem_tile(0, None, True))

    def test_case_filter_and_names(self):
        import build_wp21_configs as b

        jobs = [{"case": "set_000153", "seed": 1}, {"case": "set_000155", "seed": 1}, {"case": "set_000153", "seed": 2}]
        self.assertEqual(b.filter_cases(jobs, None), jobs)
        self.assertEqual([j["seed"] for j in b.filter_cases(jobs, ["set_000153"])], [1, 2])
        with self.assertRaises(SystemExit):
            b.filter_cases(jobs, ["set_999999"])
        self.assertEqual(b.output_names("confirm5", "x", filtered=False), ("plan_confirm5.json", "config_confirm5.json"))
        self.assertEqual(
            b.output_names("confirm5", "wp22r2-remfix-153", filtered=True),
            ("plan_wp22r2-remfix-153.json", "config_wp22r2-remfix-153.json"),
        )


if __name__ == "__main__":
    unittest.main()
