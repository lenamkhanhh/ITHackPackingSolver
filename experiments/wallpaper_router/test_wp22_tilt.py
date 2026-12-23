"""Unit tests for the wp22 grain-tilt prototype (Mode B / S grain tolerance).

Guards: (1) wp21_cleanfix / wp21_flat_only are untouched; (2) wp22 variants differ from wp21_flat_only
only by `tilt_deg`; (3) the tilt grid stays inside +/- tilt around the grain base angles and is ignored in
Mode Z; (4) the independent orientation verifier accepts the band and rejects anything outside it;
(5) the GHA plan builder and trial_wallpaper agree on every variant's tilt.
"""
from __future__ import annotations

import math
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

from orientation import OrientationPolicy  # noqa: E402

# Frozen copies of the two control profiles (as on main 42b5dfd2).
WP21_CLEANFIX = {
    "gate_pp": 0.0065, "flat_guard_mm": 20.0, "core_margin_mm": 15.0, "use_optcut": True, "expl_pin": True,
    "use_direct_smalln": False, "use_rem_tax": False, "p1a_multistart": 1, "p2_dual_margin_pp": 0.0,
    "use_wallpaper": True,
}
WP21_FLAT_ONLY = {
    "gate_pp": 9.9, "flat_guard_mm": 9999.0, "core_margin_mm": 9999.0, "use_optcut": False, "expl_pin": False,
    "use_direct_smalln": False, "use_rem_tax": False, "p1a_multistart": 1, "p2_dual_margin_pp": 0.0,
    "use_wallpaper": False,
}
TRAP = [[0.0, 0.0], [60.0, 0.0], [20.0, 100.0], [0.0, 100.0]]


def _rotated(verts: list[list[float]], deg: float, dx: float = 200.0, dy: float = 200.0) -> list[list[float]]:
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return [[x * c - y * s + dx, x * s + y * c + dy] for x, y in verts]


def _ang_dist(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


class TestWp22GrainTilt(unittest.TestCase):
    def test_control_variants_unchanged(self):
        import trial_wallpaper as tw
        self.assertEqual(tw.VARIANT_PROFILES["wp21_cleanfix"], WP21_CLEANFIX)
        self.assertEqual(tw.VARIANT_PROFILES["wp21_flat_only"], WP21_FLAT_ONLY)
        for mode in ("Z", "B", "S"):
            self.assertEqual(tw.variant_tilt_deg("wp21_cleanfix", mode), 0.0)
            self.assertEqual(tw.variant_tilt_deg("wp21_flat_only", mode), 0.0)

    def test_wp22_variants_are_flat_only_plus_tilt(self):
        import trial_wallpaper as tw
        for name, tilt in (("wp22_flat_tilt1", 1.0), ("wp22_flat_tilt2", 2.0)):
            prof = dict(tw.VARIANT_PROFILES[name])
            self.assertEqual(prof.pop("tilt_deg"), tilt)
            self.assertEqual(prof, WP21_FLAT_ONLY)
            self.assertEqual(tw.variant_tilt_deg(name, "S"), tilt)
            self.assertEqual(tw.variant_tilt_deg(name, "B"), tilt)
            self.assertEqual(tw.variant_tilt_deg(name, "Z"), 0.0)

    def test_tilt_grid_stays_in_band(self):
        for tilt in (1.0, 2.0):
            s = OrientationPolicy(mode="S", tilt_deg=tilt).discrete_angles_for_polygon(TRAP)
            b = OrientationPolicy(mode="B", tilt_deg=tilt).discrete_angles_for_polygon(TRAP)
            self.assertEqual(len(s), 5)
            self.assertEqual(len(b), 10)
            self.assertIn(0.0, s)
            self.assertTrue(all(_ang_dist(a, 0.0) <= tilt + 1e-9 for a in s))
            self.assertTrue(all(min(_ang_dist(a, 0.0), _ang_dist(a, 180.0)) <= tilt + 1e-9 for a in b))
        z0 = OrientationPolicy(mode="Z").discrete_angles_for_polygon(TRAP)
        z2 = OrientationPolicy(mode="Z", tilt_deg=2.0).discrete_angles_for_polygon(TRAP)
        self.assertEqual(z0, z2)
        self.assertFalse(OrientationPolicy(mode="S", tilt_deg=2.0).allow_180_flip)
        self.assertFalse(OrientationPolicy(mode="S", tilt_deg=2.0).continuous_allowed)

    def test_verifier_accepts_band_and_rejects_outside(self):
        import bs_pair_runner as bpr
        prob = {"L": 1000, "W": 600, "pieces": [{"id": "T", "vertices": TRAP, "quantity": 1}]}

        def sol(deg: float) -> dict:
            return {"placements": [{"piece_id": "T", "set_id": 1, "vertices": _rotated(TRAP, deg)}]}

        self.assertTrue(bpr.check_orientation_compliance(prob, sol(0.0), "S")["ok"])
        self.assertFalse(bpr.check_orientation_compliance(prob, sol(1.5), "S")["ok"])
        self.assertTrue(bpr.check_orientation_compliance(prob, sol(1.5), "S", tilt_deg=2.0)["ok"])
        self.assertTrue(bpr.check_orientation_compliance(prob, sol(-2.0), "S", tilt_deg=2.0)["ok"])
        self.assertFalse(bpr.check_orientation_compliance(prob, sol(2.5), "S", tilt_deg=2.0)["ok"])
        self.assertFalse(bpr.check_orientation_compliance(prob, sol(180.0), "S", tilt_deg=2.0)["ok"])
        self.assertTrue(bpr.check_orientation_compliance(prob, sol(181.0), "B", tilt_deg=2.0)["ok"])
        self.assertFalse(bpr.check_orientation_compliance(prob, sol(90.0), "B", tilt_deg=2.0)["ok"])
        self.assertFalse(bpr.check_orientation_compliance(prob, sol(181.0), "B")["ok"])
        with self.assertRaises(ValueError):
            bpr.check_orientation_compliance(prob, sol(0.0), "S", tilt_deg=-1.0)

    def test_plan_builder_tilt_table_matches_profiles(self):
        import build_wp21_configs as bwc
        import trial_wallpaper as tw
        for name, prof in tw.VARIANT_PROFILES.items():
            self.assertEqual(bwc.WP22_TILT_DEG.get(name, 0.0), float(prof.get("tilt_deg", 0.0)), name)


if __name__ == "__main__":
    unittest.main()
