"""Unit tests for the opt-in `wp26_fine_angle` variant (Phase-1B-guided adaptive fine angles)."""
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


def _make_rect(w: float, h: float, qty: int = 2):
    return SimpleNamespace(vertices=[[0.0, 0.0], [w, 0.0], [w, h], [0.0, h]], radius=0.0, quantity=qty, area=w * h)


def _make_circle(r: float, qty: int = 1):
    return SimpleNamespace(vertices=[], radius=r, quantity=qty, area=3.141592653589793 * r * r)


class TestWp26FineAngle(unittest.TestCase):
    def test_profile_isolation(self):
        import trial_wallpaper as tw

        base = dict(tw.VARIANT_PROFILES["wp22_final_z"])
        cand = dict(tw.VARIANT_PROFILES["wp26_fine_angle"])
        self.assertIs(cand.pop("fine_angle_p2"), True)
        self.assertEqual(cand, base)
        for name, prof in tw.VARIANT_PROFILES.items():
            if name != "wp26_fine_angle":
                self.assertFalse(prof.get("fine_angle_p2", False), name)

    def test_extract_learned_build_orientations_mode_z(self):
        from orientation import OrientationPolicy
        import wallpaper_lib as wl

        pieces = {
            "p0": _make_rect(200.0, 100.0, qty=4),
            "p1": _make_rect(120.0, 60.0, qty=2),
            "c0": _make_circle(30.0, qty=1),
        }
        # p0 dominates around 23.0 deg (and circular wrap near 359/1 deg)
        placed = [
            ("p0", 22.8, 0.0, 0.0),
            ("p0", 23.2, 100.0, 0.0),
            ("p0", 23.0, 200.0, 0.0),
            ("p0", 359.5, 300.0, 0.0),
            ("p0", 1.0, 400.0, 0.0),
            ("c0", 45.0, 500.0, 0.0),
        ]
        pol = OrientationPolicy(mode="Z")
        learned = wl.extract_learned_build_orientations(placed, pieces, pol, max_angles=12)

        self.assertEqual(learned["c0"], [0.0])
        a0 = learned["p0"]
        assert a0 is not None
        self.assertLessEqual(len(a0), 12)
        self.assertEqual(a0, sorted(a0))
        # Must include top mean (~23.0), opposite (~203.0), fine neighbors (~21.0, ~25.0)
        for target in (23.0, 203.0, 21.0, 25.0):
            self.assertTrue(any(wl._circ_dist_deg(a, target) < 0.3 for a in a0), f"missing {target} in {a0}")
        # Unobserved piece falls back cleanly to base discrete angles
        self.assertEqual(learned["p1"], pol.discrete_angles_for_polygon(pieces["p1"].vertices))
        # Spacing guarantee
        for i in range(len(a0)):
            for j in range(i + 1, len(a0)):
                self.assertGreaterEqual(wl._circ_dist_deg(a0[i], a0[j]), 1.19)

    def test_learned_policy_wrapper_and_bs_fallback(self):
        from orientation import OrientationPolicy
        import wallpaper_lib as wl

        pieces = {"p0": _make_rect(200.0, 100.0, qty=2), "c0": _make_circle(25.0, qty=1)}
        placed = [("p0", 37.5, 0.0, 0.0), ("p0", 37.9, 10.0, 0.0)]

        pol_z = OrientationPolicy(mode="Z")
        lp = wl.make_learned_policy(pol_z, placed, pieces, max_angles=10)
        self.assertIsInstance(lp, wl.LearnedAnglePolicy)
        self.assertEqual(lp.mode, "Z")
        self.assertTrue(lp.continuous_allowed)
        self.assertTrue(lp.allow_180_flip)
        self.assertEqual(lp.spyrrow_squeeze_orientations(pieces), pol_z.spyrrow_squeeze_orientations(pieces))
        bo = lp.spyrrow_build_orientations(pieces)
        self.assertEqual(bo["c0"], [0.0])
        self.assertTrue(any(wl._circ_dist_deg(a, 37.7) < 0.3 for a in bo["p0"]))

        # Empty placements returns base_policy unchanged
        self.assertIs(wl.make_learned_policy(pol_z, [], pieces), pol_z)

        # Mode B/S NEVER learns diagonal angles
        for mode in ("B", "S"):
            pol_m = OrientationPolicy(mode=mode)
            self.assertIs(wl.make_learned_policy(pol_m, placed, pieces), pol_m)
            self.assertEqual(
                wl.extract_learned_build_orientations(placed, pieces, pol_m),
                pol_m.spyrrow_build_orientations(pieces),
            )


if __name__ == "__main__":
    unittest.main()
