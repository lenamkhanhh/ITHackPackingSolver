"""Unit tests for wp23 (Round 3, Spearhead 1): Rust warm-start compactor wiring, probe helpers, dump hook.

Always run (no Rust build needed):
  (1) the `cc_*` override keys registered by `patch_spyrrow_wp23.py` are exactly the keys parsed by
      `continuous_compact.rs::CCConfig::apply_overrides` (+ `cc_mode`);
  (2) the patch only appends to the Big-Jump patch (hook anchors and module name present once);
  (3) `cc_lib.cc_overrides` composition; (4) `trial_wallpaper.dump_next_strip` is a no-op without a path and
      writes a re-loadable strip with one;
  (5) no default or existing variant profile changes.
With `SPYRROW_WP23_DIR` pointing at a wp23 build, also (6) an end-to-end compaction of a tiny hand-made
4-rectangle strip: feasible, never longer, checker-valid, orientation rules kept for discrete items.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
for _p in (
    ROOT / "experiments" / "hybrid_v1" / "frozen" / "checker",
    ROOT / "experiments" / "hybrid_v1" / "frozen" / "solver",
    ROOT / "experiments" / "hybrid_v1" / "frozen" / "vinh",
    ROOT / "experiments" / "bolt_z300",
    ROOT / "experiments" / "periodic_x",
    ROOT / "experiments" / "bigjump_v3",
    ROOT / "experiments" / "wallpaper_router",
    HERE,
):
    sys.path.insert(0, str(_p))

WP22_FINAL_Z = {
    "gate_pp": 0.0065, "flat_guard_mm": 20.0, "core_margin_mm": 45.0, "use_optcut": True, "expl_pin": True,
    "use_direct_smalln": False, "use_rem_tax": False, "p1a_multistart": 1, "p2_dual_margin_pp": 0.0,
    "tight_y_rescue": True, "clean_flat_guard": True, "wall_override_pp": 0.020, "safe_deadline": True,
    "rem_rebuild_quick": True,
}


class TestWp23Wiring(unittest.TestCase):
    def test_override_keys_match_rust(self):
        import patch_spyrrow_wp23 as pw

        rs = (HERE / "continuous_compact.rs").read_text(encoding="utf-8")
        body = rs[rs.index("pub fn apply_overrides") : rs.index("self.step_min = self.step_min.min")]
        parsed = set(re.findall(r'"(cc_[a-z0-9_]+)"', body))
        self.assertEqual(set(pw.CC_OVERRIDE_KEYS), parsed | {"cc_mode"})
        self.assertEqual(len(pw.CC_OVERRIDE_KEYS), len(set(pw.CC_OVERRIDE_KEYS)))

    def test_patch_is_additive(self):
        import patch_spyrrow_wp23 as pw

        hook = pw.CC_LIB_HOOK
        self.assertTrue(hook.startswith("\n        let cc_mode: f32 = overrides"))
        self.assertTrue(hook.endswith("        let periodic_val = overrides"))
        self.assertEqual(hook.count("optimize_continuous_compact("), 1)
        self.assertIn("cc_mode >= 0.5", hook)
        src = (HERE / "patch_spyrrow_wp23.py").read_text(encoding="utf-8")
        self.assertIn('"pub mod fixed_box;\\npub mod continuous_compact;"', src)
        self.assertTrue(pw.BJ_PATCH.is_file())

    def test_rust_module_guards(self):
        rs = (HERE / "continuous_compact.rs").read_text(encoding="utf-8")
        # feasible start required, feasibility re-checked on the way out, best only replaced on success
        self.assertIn("needs a feasible initial solution", rs)
        self.assertIn("produced an infeasible layout", rs)
        self.assertEqual(rs.count("best = sep.prob.save();"), 1)
        # the local sampler only rotates continuous items
        self.assertIn("let continuous = item.allowed_orientations().rotations() == &RotationRange::Continuous;", rs)

    def test_cc_overrides(self):
        import cc_lib

        ov = cc_lib.cc_overrides("cc2_smart_local", {"cc_step0": 1.0})
        self.assertEqual(ov["cc_mode"], 2.0)
        self.assertEqual(ov["cc_step0"], 1.0)
        self.assertEqual(ov["cmpr_strikes"], 2)
        self.assertEqual(ov["cmpr_iters"], 16)
        self.assertEqual({cc_lib.CC_ARMS[a]["cc_mode"] for a in cc_lib.CC_ARMS}, {1.0, 2.0, 3.0, 4.0})

    def test_dump_hook(self):
        import tile_v2 as tv2
        import trial_wallpaper as tw
        from validate_layout import read_problem

        problem = {"L": 100, "W": 50, "pieces": [{"id": "a", "quantity": 1, "vertices": [[0, 0], [10, 0], [10, 10], [0, 10]]}]}
        _, width, pieces = read_problem(problem)
        layout, norm, ext, _ = tv2._layout_from_placed_tuples([("a", 0.0, 3.0, 4.0)], pieces)
        tile = tv2.Tile(sets=1, extent=ext, layout=layout, pieces=pieces, width=width, placed_tuples=norm, tag="t", relief=0.0016)
        entry = (ext, [tile], [0.0], [0], "unit")
        with tempfile.TemporaryDirectory() as td:
            log = tw.EventLogger(Path(td) / "ev.jsonl")
            self.assertFalse(tw.dump_next_strip(None, entry, pieces, target_n=1, length=100.0, width=50.0, rotated=False, logger=log))
            self.assertFalse(tw.dump_next_strip(str(Path(td) / "x.json"), None, pieces, target_n=1, length=100.0, width=50.0, rotated=False, logger=log))
            out = Path(td) / "strip.json"
            self.assertTrue(tw.dump_next_strip(str(out), entry, pieces, target_n=2, length=100.0, width=50.0, rotated=False, logger=log))
            d = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(d["target_n"], 2)
            self.assertAlmostEqual(d["extent"], 10.0)
            self.assertAlmostEqual(d["relief"], 0.0016)
            self.assertEqual(len(d["placed"]), 1)
            self.assertEqual(d["placed"][0][0], "a")

    def test_no_variant_changed(self):
        import trial_wallpaper as tw

        self.assertEqual(tw.VARIANT_PROFILES["wp22_final_z"], WP22_FINAL_Z)
        for name, prof in tw.VARIANT_PROFILES.items():
            if not name.startswith("wp23_"):
                self.assertFalse(any(str(k).startswith("wp23") for k in prof), name)


@unittest.skipUnless(os.environ.get("SPYRROW_WP23_DIR"), "needs SPYRROW_WP23_DIR (a wp23 spyrrow build)")
class TestWp23EndToEnd(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, os.environ["SPYRROW_WP23_DIR"])

    def _problem(self):
        # 4 rectangles 100 x 60 in a 130-high strip, placed loosely in a row of ~440 mm
        return {"L": 1000, "W": 130, "pieces": [{"id": "r", "quantity": 4, "vertices": [[0, 0], [100, 0], [100, 60], [0, 60]]}]}

    def _run(self, mode: str, arm: str):
        import cc_lib
        import checker as checker_mod
        import safety
        import tile_v2 as tv2
        from orientation import OrientationPolicy
        from validate_layout import read_problem, validate_layout

        spy, ok = tv2.init_spyrrow()
        self.assertTrue(ok)
        problem = self._problem()
        _, width, pieces = read_problem(problem)
        placed = [("r", 0.0, 0.0 + 112.0 * i, 2.0) for i in range(4)]
        policy = OrientationPolicy(mode=mode)
        ext0 = cc_lib.tuples_extent(placed, pieces)
        tile = cc_lib.cc_compact(
            spy, problem, pieces, placed, target_n=1, seconds=3, seed=5, workers=1, policy=policy,
            validate_fn=validate_layout, start_relief=0.0, overrides=cc_lib.cc_overrides(arm),
        )
        self.assertIsNotNone(tile)
        self.assertLessEqual(tile.extent, ext0 + 1e-6)
        self.assertLess(tile.extent, ext0 - 50.0)  # two rows of two fit in ~205 mm
        doc = tv2.combine_chain_to_contest([tile], [0.0], [0], pieces)
        lv = int(math.ceil(tile.extent + 0.01))
        verdict = checker_mod.check({**problem, "L": lv}, doc)
        self.assertTrue(verdict.get("valid"), verdict.get("errors"))
        self.assertTrue(safety.margin_audit({**problem, "L": lv}, doc, required=1.0001).get("margin_ok"))
        return tile

    def test_mode_z_local(self):
        self._run("Z", "cc2_smart_local")

    def test_mode_z_sparrow(self):
        self._run("Z", "cc1_smart_sparrow")

    def test_mode_s_keeps_zero_angle(self):
        tile = self._run("S", "cc2_smart_local")
        for _pid, angle, _x, _y in tile.placed[0]:
            self.assertAlmostEqual(min(angle % 360.0, 360.0 - angle % 360.0), 0.0, places=4)


if __name__ == "__main__":
    unittest.main()
