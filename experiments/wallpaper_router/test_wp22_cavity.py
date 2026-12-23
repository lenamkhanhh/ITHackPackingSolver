"""Unit tests for the opt-in `wp22_cavity` variant and the build_wp21_configs output-file rule.

Guards: (1) wp22_cavity = wp21_cleanfix + 3 keys; no other variant enables it; the time reserve is 0 for every other
variant (so their deadlines are unchanged); (2) pure time gate `cavity_can_run`; (3) any `--cases` / `--variants`
run writes plan_/config_<run-tag>.json for both confirm5 and mini_garment; (4) only cavity waves ship cavity_lns.py.
"""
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

WP21_CLEANFIX = {
    "gate_pp": 0.0065, "flat_guard_mm": 20.0, "core_margin_mm": 15.0, "use_optcut": True, "expl_pin": True,
    "use_direct_smalln": False, "use_rem_tax": False, "p1a_multistart": 1, "p2_dual_margin_pp": 0.0,
    "use_wallpaper": True,
}


class TestWp22Cavity(unittest.TestCase):
    def test_profiles_and_reserve(self):
        import trial_wallpaper as tw

        prof = dict(tw.VARIANT_PROFILES["wp22_cavity"])
        self.assertIs(prof.pop("wp22_cavity"), True)
        self.assertEqual(prof.pop("wp22_cavity_s"), 20)
        self.assertEqual(prof.pop("wp22_cavity_order"), "area_desc")
        self.assertEqual(prof, WP21_CLEANFIX)
        self.assertEqual(tw.cavity_reserve_s(tw.VARIANT_PROFILES["wp22_cavity"]), 21.0)
        for name, p in tw.VARIANT_PROFILES.items():
            if name != "wp22_cavity":
                self.assertFalse(p.get("wp22_cavity", False), name)
                self.assertEqual(tw.cavity_reserve_s(p), 0.0, name)

    def test_time_gate(self):
        from trial_wallpaper import cavity_can_run

        self.assertTrue(cavity_can_run(25.0, 20, 5.0))
        self.assertFalse(cavity_can_run(24.99, 20, 5.0))  # would eat into the SLP reserve
        self.assertFalse(cavity_can_run(3.0, 20, 5.0))
        self.assertTrue(cavity_can_run(40.0, 12, 5.0))

    def test_own_files_for_cases_or_variants(self):
        import build_wp21_configs as b

        self.assertFalse(b.wants_own_files(None, None))
        self.assertTrue(b.wants_own_files(None, ["wp21_cleanfix", "wp22_cavity"]))  # review-c3/c4: --variants alone
        self.assertTrue(b.wants_own_files(["set_000153"], None))
        for suite in ("confirm5", "mini_garment"):
            self.assertEqual(b.output_names(suite, "t", filtered=False), (f"plan_{suite}.json", f"config_{suite}.json"))
            self.assertEqual(b.output_names(suite, "my-tag", filtered=True), ("plan_my-tag.json", "config_my-tag.json"))

    def test_cavity_payload_only_for_cavity_waves(self):
        import build_wp21_configs as b

        self.assertTrue(b.needs_cavity_module(["wp21_cleanfix", "wp22_cavity"]))
        self.assertFalse(b.needs_cavity_module(["wp21_cleanfix", "wp21_flat_only", None]))
        plain = b._common_payload_files("plan_x.json", "sweep_pair_runner.py")
        with_c = b._common_payload_files("plan_x.json", "sweep_pair_runner.py", with_cavity=True)
        self.assertNotIn("cavity_lns.py", [f["target"] for f in plain])
        self.assertEqual([f for f in with_c if f not in plain], [{"source": "../wp22_opus_r2/cavity/cavity_lns.py", "target": "cavity_lns.py"}])
        self.assertTrue((b.EXP_DIR / "../wp22_opus_r2/cavity/cavity_lns.py").resolve().is_file())


if __name__ == "__main__":
    unittest.main()
