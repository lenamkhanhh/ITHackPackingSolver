"""Unit tests for the opt-in `wp26_bs_direct` variant (locked Mode B/S direct strip + slates)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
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


def _l_poly(w: float = 200.0, h: float = 240.0, t: float = 45.0):
    return [[0.0, 0.0], [w, 0.0], [w, t], [t, t], [t, h], [0.0, h]]


class TestWp26BsDirect(unittest.TestCase):
    def test_profile_isolation(self):
        import trial_wallpaper as tw

        base = dict(tw.VARIANT_PROFILES["wp22_final_z"])
        cand = dict(tw.VARIANT_PROFILES["wp26_bs_direct"])
        self.assertIs(cand.pop("bs_direct"), True)
        self.assertEqual(cand, base)
        self.assertFalse(tw.VARIANT_PROFILES["wp26_bs_direct"].get("mode_s_flat_only", False))
        for name, prof in tw.VARIANT_PROFILES.items():
            if name != "wp26_bs_direct":
                self.assertFalse(prof.get("bs_direct", False), name)

    def test_choose_bs_direct_target(self):
        import wallpaper_lib as wl

        self.assertEqual(wl.choose_bs_direct_target(10, 12, 14, 3), ("direct", 10))
        self.assertEqual(wl.choose_bs_direct_target(20, 25, 16, 3), ("direct", 20))  # 320 <= 320
        self.assertEqual(wl.choose_bs_direct_target(21, 25, 16, 3), ("macro", 13))   # 220 // 16 = 13
        self.assertEqual(wl.choose_bs_direct_target(30, 30, 40, 1), ("macro", 5))    # 220 // 40 = 5
        self.assertEqual(wl.choose_bs_direct_target(10, 10, 50, 1), ("macro", 4))    # 220 // 50 = 4

    def test_discover_bs_slates_legality_and_geometry(self):
        from shapely.geometry import Polygon
        from orientation import OrientationPolicy
        import wallpaper_lib as wl

        lv = _l_poly()
        pieces = {
            "L0": SimpleNamespace(vertices=lv, radius=0.0, quantity=2, area=Polygon(lv).area),
            "C0": SimpleNamespace(vertices=[], radius=40.0, quantity=2, area=3.14159 * 1600.0),
        }

        # Mode Z and tilted modes must return empty
        self.assertEqual(wl.discover_bs_slates(pieces, 1500.0, OrientationPolicy(mode="Z")), [])
        self.assertEqual(wl.discover_bs_slates(pieces, 1500.0, OrientationPolicy(mode="S", tilt_deg=1.0)), [])

        # Mode S: strictly (0, 0)
        sl_s = wl.discover_bs_slates(pieces, 1500.0, OrientationPolicy(mode="S"))
        for s in sl_s:
            self.assertEqual((s.members[0].rot_deg, s.members[1].rot_deg), (0.0, 0.0))
            self.assertNotIn("C0", (s.members[0].piece_id, s.members[1].piece_id))
            self.assertTrue(Polygon(s.vertices).is_valid)

        # Mode B: only {0, 180} and must discover strong interlocking L-pair slate
        sl_b = wl.discover_bs_slates(pieces, 1500.0, OrientationPolicy(mode="B"))
        self.assertGreaterEqual(len(sl_b), 1)
        for s in sl_b:
            self.assertIn(s.members[0].rot_deg, (0.0, 180.0))
            self.assertIn(s.members[1].rot_deg, (0.0, 180.0))
            self.assertGreaterEqual(s.gain_ratio, 1.025)
            self.assertTrue(Polygon(s.vertices).is_valid)

        # Narrow strip width rejects oversized slates cleanly
        sl_narrow = wl.discover_bs_slates(pieces, 100.0, OrientationPolicy(mode="B"))
        self.assertEqual(sl_narrow, [])

    def test_build_wp21_configs_rg2_finals_matrix(self):
        tag = "_unit_tmp_rg2_bs_direct"
        script = ROOT / "experiments" / "wallpaper_router" / "build_wp21_configs.py"
        plan_p = ROOT / "experiments" / "wallpaper_router" / f"plan_{tag}.json"
        cfg_p = ROOT / "experiments" / "wallpaper_router" / f"config_{tag}.json"
        try:
            res = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--suite", "realgarment_v2",
                    "--modes", "B", "S",
                    "--run-tag", tag,
                    "--base-variant", "finals_matrix",
                    "--variant", "wp26_bs_direct",
                    "--seeds", "42",
                    "--budget", "300",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("62 pairs", res.stdout)
            plan = json.loads(plan_p.read_text(encoding="utf-8"))
            self.assertEqual(len(plan["jobs"]), 62)
            b_jobs = [j for j in plan["jobs"] if j["mode"] == "B"]
            s_jobs = [j for j in plan["jobs"] if j["mode"] == "S"]
            self.assertEqual(len(b_jobs), 31)
            self.assertEqual(len(s_jobs), 31)
            self.assertTrue(all(j["base_variant"] == "wp22_final_z" for j in b_jobs))
            self.assertTrue(all(j["base_variant"] == "wp21_flat_only" for j in s_jobs))
            self.assertTrue(all(j["variant"] == "wp26_bs_direct" for j in plan["jobs"]))
        finally:
            for p in (plan_p, cfg_p):
                if p.exists():
                    p.unlink()

    def test_bs_direct_logger_no_duplicate_kwarg_and_w_gt_l(self):
        import tempfile
        from shapely.geometry import Polygon
        import finals_smoke_runner as fsr
        import trial_wallpaper as tw
        import wallpaper_lib as wl

        with tempfile.TemporaryDirectory() as td:
            log = tw.EventLogger(Path(td) / "events.jsonl")
            # Failure dict returned by direct_bs_solve
            _, fail_info = wl.direct_bs_solve(None, {"L": 6000, "W": 1500}, {}, target_n=5, seconds=2, seed=1, workers=1, policy=None, validate_fn=None)
            self.assertNotIn("target_n", fail_info)
            log.log("phase1a_bs_direct", kind="direct", target_n=5, adopted=False, **fail_info)
            # Success-like dict shape
            ok_info = {"ok": True, "disc_len": 5990.0, "final_len": 5980.0, "bold_squeeze": True, "wall_s": 12.3}
            log.log("phase1a_bs_direct", kind="direct", target_n=10, adopted=True, **ok_info)
            # Ensure defensive filter handles even a dict containing target_n
            dirty = {**ok_info, "target_n": 10, "event": "bad", "sec": 99}
            log.log("phase3_bs_direct", iter=1, target_n=10, sec=30, **{k: v for k, v in dirty.items() if k not in ("event", "target_n", "kind", "adopted", "branch", "iter", "sec")})

        # Verify W > L rotation keeps CCW valid polygons and swaps dimensions
        orig = {"L": 6000, "W": 1500, "pieces": [{"id": "p0", "vertices": [[0, 0], [100, 0], [100, 40], [0, 40]], "quantity": 1}]}
        rot = fsr.make_w_gt_l_problem(orig)
        self.assertGreater(float(rot["W"]), float(rot["L"]))
        self.assertEqual((rot["L"], rot["W"]), (1500, 6000))
        p = Polygon(rot["pieces"][0]["vertices"])
        self.assertTrue(p.is_valid)
        self.assertTrue(p.exterior.is_ccw)

    def test_mini_garment_literal_preserved(self):
        src = (ROOT / "experiments" / "wallpaper_router" / "trial_wallpaper.py").read_text(encoding="utf-8")
        self.assertIn("length < best_e[0] <= length + 45.0", src)


if __name__ == "__main__":
    unittest.main()
