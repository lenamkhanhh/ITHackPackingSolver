"""Unit tests for the opt-in `wp24_bj_div` BigJump variant (BJ-2 + BJ-3 + Mode-S flat router)."""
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


class TestWp24BjDiv(unittest.TestCase):
    def test_profile_is_final_z_plus_bj_div_flags(self):
        import trial_wallpaper as tw

        base = dict(tw.VARIANT_PROFILES["wp22_final_z"])
        cand = dict(tw.VARIANT_PROFILES["wp24_bj_div"])
        extra = {k: cand.pop(k) for k in ("mode_s_flat_only", "alt_strip_pool", "adaptive_bigset_reach")}
        self.assertEqual(cand, base)
        self.assertEqual(
            extra,
            {"mode_s_flat_only": True, "alt_strip_pool": True, "adaptive_bigset_reach": True},
        )
        for name, p in tw.VARIANT_PROFILES.items():
            if name != "wp24_bj_div":
                self.assertFalse(p.get("mode_s_flat_only", False), name)
                self.assertFalse(p.get("alt_strip_pool", False), name)
                self.assertFalse(p.get("adaptive_bigset_reach", False), name)

    def test_strip_family_key(self):
        import trial_wallpaper as tw

        self.assertEqual(tw.strip_family_key("p1_unr_p1b"), "p1")
        self.assertEqual(tw.strip_family_key("p3_tw_p1_1"), "p1")
        self.assertEqual(tw.strip_family_key("p1_direct_p1a"), "p1")
        self.assertEqual(tw.strip_family_key("p2_unr_p2"), "p2")
        self.assertEqual(tw.strip_family_key("p3_tw_p2_2"), "p2")
        self.assertEqual(tw.strip_family_key("p2_direct_p1b"), "p2")
        # Phase-stage flat tags containing "p1"/"p2" MUST remain "flat"
        self.assertEqual(tw.strip_family_key("all_p1a"), "flat")
        self.assertEqual(tw.strip_family_key("all_p1b"), "flat")
        self.assertEqual(tw.strip_family_key("all_p2"), "flat")
        self.assertEqual(tw.strip_family_key("p2_direct_fulln"), "flat")
        self.assertEqual(tw.strip_family_key("disc_p1a"), "flat")
        self.assertEqual(tw.strip_family_key(None), "flat")

    def test_adaptive_reaches(self):
        import trial_wallpaper as tw

        # Disabled -> exact historical values
        self.assertEqual(
            tw.adaptive_reaches(6000.0, 1500.0, 700_000.0, 11, False),
            (tw.PERIODIC_REACH, tw.SQUEEZE_REACH_ALL, 45.0),
        )
        # Feasible large-set (set_frac=0.0778 >= 0.06, next_util=0.8556 <= 0.90)
        self.assertEqual(
            tw.adaptive_reaches(6000.0, 1500.0, 700_000.0, 11, True),
            (1.045, 1.080, 72.0),
        )
        # Infeasible large-set (next_util=0.9333 > 0.90) -> keeps tight caps
        r = tw.adaptive_reaches(6000.0, 1500.0, 700_000.0, 12, True)
        self.assertEqual(r[:2], (tw.PERIODIC_REACH, tw.SQUEEZE_REACH_ALL))
        self.assertAlmostEqual(r[2], 54.0, places=6)
        # Long 15m roll scales rescue reach cleanly
        r = tw.adaptive_reaches(15000.0, 1500.0, 1_800_000.0, 10, True)
        self.assertEqual(r[:2], (1.045, 1.080))
        self.assertAlmostEqual(r[2], 180.0, places=6)
        # Small set (set_frac=0.03 < 0.06) -> keeps historical periodic/squeeze reaches
        r = tw.adaptive_reaches(6000.0, 1500.0, 270_000.0, 28, True)
        self.assertEqual(r[:2], (tw.PERIODIC_REACH, tw.SQUEEZE_REACH_ALL))
        self.assertAlmostEqual(r[2], 54.0, places=6)

    def test_diverse_strip_pool_preserves_distinct_family(self):
        import trial_wallpaper as tw

        best: dict = {}
        alt: dict = {}
        bf: dict = {}
        af: dict = {}
        tw.update_diverse_strip_pool(best, alt, bf, af, 10, (6030.0, [], [], [], "all_p1a"))
        self.assertEqual(best[10][0], 6030.0)
        self.assertNotIn(10, alt)

        # Slightly shorter same-family strip updates best without polluting alt
        tw.update_diverse_strip_pool(best, alt, bf, af, 10, (6025.0, [], [], [], "all_p2"))
        self.assertEqual(best[10][0], 6025.0)
        self.assertNotIn(10, alt)

        # Longer distinct-family (p2 wallpaper) strip is preserved in alt
        tw.update_diverse_strip_pool(best, alt, bf, af, 10, (6040.0, [], [], [], "p2_unr_p2"))
        self.assertEqual(best[10][4], "all_p2")
        self.assertEqual(alt[10][4], "p2_unr_p2")
        self.assertEqual(af[10], "p2")

        # Shorter p1 wallpaper strip becomes new best and demotes flat (6025) to alt (replacing longer p2 6040)
        tw.update_diverse_strip_pool(best, alt, bf, af, 10, (6010.0, [], [], [], "p3_tw_p1_1"))
        self.assertEqual(best[10][4], "p3_tw_p1_1")
        self.assertEqual(bf[10], "p1")
        self.assertEqual(alt[10][4], "all_p2")
        self.assertEqual(af[10], "flat")

        # Improved squeeze on best p1 keeps inherited family `p1` so flat alt is NOT evicted
        tw.update_diverse_strip_pool(best, alt, bf, af, 10, (6005.0, [], [], [], "p3_tb_1"), fam="p1")
        self.assertEqual(best[10][0], 6005.0)
        self.assertEqual(bf[10], "p1")
        self.assertEqual(alt[10][4], "all_p2")
        self.assertEqual(af[10], "flat")

    def test_mini_garment_literal_preserved(self):
        src = (ROOT / "experiments" / "wallpaper_router" / "trial_wallpaper.py").read_text(encoding="utf-8")
        self.assertIn("length < best_e[0] <= length + 45.0", src)


if __name__ == "__main__":
    unittest.main()
