"""Unit tests for the opt-in `wp22_bigfirst` variant (Two-Stage Big-First + Small-Pocket-Filler, Phase-1A CPU 2).

Guards: (1) wp21_flat_only untouched, wp22_bigfirst = wp21_flat_only + 2 keys, no other variant enables it;
(2) pure helpers `big_first_split` / `big_first_eligible`; (3) mini_garment `--cases` filter keeps the plan small.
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

WP21_FLAT_ONLY = {
    "gate_pp": 9.9, "flat_guard_mm": 9999.0, "core_margin_mm": 9999.0, "use_optcut": False, "expl_pin": False,
    "use_direct_smalln": False, "use_rem_tax": False, "p1a_multistart": 1, "p2_dual_margin_pp": 0.0,
    "use_wallpaper": False,
}


def _p(area: float, qty: int = 1):
    return SimpleNamespace(area=area, quantity=qty)


class TestWp22BigFirst(unittest.TestCase):
    def test_profiles(self):
        import trial_wallpaper as tw

        self.assertEqual(tw.VARIANT_PROFILES["wp21_flat_only"], WP21_FLAT_ONLY)
        prof = dict(tw.VARIANT_PROFILES["wp22_bigfirst"])
        self.assertIs(prof.pop("big_first"), True)
        self.assertEqual(prof.pop("big_first_min_ratio"), 10.0)
        self.assertEqual(prof, WP21_FLAT_ONLY)
        for name, p in tw.VARIANT_PROFILES.items():
            if name != "wp22_bigfirst":
                self.assertFalse(p.get("big_first", False), name)
        self.assertEqual(tw.variant_tilt_deg("wp22_bigfirst", "B"), 0.0)

    def test_split(self):
        import wallpaper_lib as wl

        pieces = {"body": _p(500.0, 2), "skirt": _p(300.0), "cuff": _p(40.0, 2), "collar": _p(30.0)}
        big, small = wl.big_first_split(pieces, 0.80)  # total 1410; body 1000 (71%) + skirt -> 92%
        self.assertEqual(big, {"body", "skirt"})
        self.assertEqual(sorted(small), ["collar", "cuff"])
        big_all, small_all = wl.big_first_split(pieces, 1.0)
        self.assertEqual(small_all, [])

    def test_eligible(self):
        import wallpaper_lib as wl

        wide = {"a": _p(1500.0), "b": _p(100.0, 3)}  # ratio 15, 4 pieces / kit
        self.assertTrue(wl.big_first_eligible(wide, 10, min_ratio=10.0, max_pieces=400))
        self.assertFalse(wl.big_first_eligible(wide, 101, min_ratio=10.0, max_pieces=400))  # 404 pieces
        self.assertFalse(wl.big_first_eligible(wide, 10, min_ratio=20.0, max_pieces=400))
        self.assertFalse(wl.big_first_eligible({"a": _p(10.0)}, 10, min_ratio=1.0, max_pieces=400))
        self.assertFalse(wl.big_first_eligible(wide, 0, min_ratio=10.0, max_pieces=400))

    def test_mini_garment_case_filter(self):
        import build_wp21_configs as b

        cases = b.build_mini_garment_cases(ROOT)
        jobs = [{"case": c["case"], "seed": s} for s in (1, 2) for c in cases]
        group_c = sorted(c["case"] for c in cases if c["case"].startswith("mg_C"))
        self.assertEqual(len(group_c), 6)
        self.assertEqual(len(b.filter_cases(jobs, group_c)), 12)


if __name__ == "__main__":
    unittest.main()
