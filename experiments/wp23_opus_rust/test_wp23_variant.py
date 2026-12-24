"""Unit tests for the opt-in `wp23_cc_z` variant (Commit 2) and its GHA wave.

Guards: (1) `wp23_cc_z` = `wp22_final_z` + the four `wp23_cc*` keys only; (2) the pure Step 3.00 gate
`wp23_cc_should_run`; (3) wp23 waves ship the compactor sources and fail fast without `__wp23_cc__`, other waves
keep byte-identical payloads and command; (4) `patch_spyrrow_bigjump.find_wp23` finds the sources in the repo
layout and in a flat payload, and returns None without them (old builds unchanged).
"""
from __future__ import annotations

import math
from pathlib import Path
import shutil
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

from test_wp23_cc import WP22_FINAL_Z  # noqa: E402


def _load(path: Path, name: str):
    import importlib.util

    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestWp23Variant(unittest.TestCase):
    def test_profile_is_final_z_plus_cc(self):
        import trial_wallpaper as tw

        prof = dict(tw.VARIANT_PROFILES["wp23_cc_z"])
        extra = {k: prof.pop(k) for k in [k for k in prof if k.startswith("wp23_")]}
        self.assertEqual(prof, WP22_FINAL_Z)
        self.assertEqual(extra, {"wp23_cc": True, "wp23_cc_reach_mm": 60.0, "wp23_cc_sec": 18, "wp23_cc_max": 6})
        self.assertEqual(
            [n for n, p in tw.VARIANT_PROFILES.items() if p.get("wp23_cc")],
            ["wp23_cc_z", "wp23_cc_p33", "wp23_cc_p33x"],
        )
        p33 = dict(tw.VARIANT_PROFILES["wp23_cc_p33"])
        self.assertEqual(p33.get("wp23_cc_stage"), "step33")
        self.assertIs(p33.get("smart_track_a"), True)
        self.assertEqual(p33.get("wp23_cc_max"), 2)
        self.assertEqual(tw.variant_tilt_deg("wp23_cc_z", "Z"), 0.0)

    def test_p33x_is_p33_plus_two_knobs(self):
        import trial_wallpaper as tw

        p33 = dict(tw.VARIANT_PROFILES["wp23_cc_p33"])
        p33x = dict(tw.VARIANT_PROFILES["wp23_cc_p33x"])
        keys = ("wp23_cc_tight_relief", "wp23_cc_final", "wp23_cc_final_reach_mm", "wp23_cc_final_max_s", "wp23_cc_final_reserve_s")
        extra = {k: p33x.pop(k) for k in keys}
        self.assertEqual(p33x, p33)
        self.assertEqual(extra, {"wp23_cc_tight_relief": True, "wp23_cc_final": True, "wp23_cc_final_reach_mm": 60.0,
                                 "wp23_cc_final_max_s": 12, "wp23_cc_final_reserve_s": 8.0})
        self.assertEqual(tw.wp23_cc_final_reserve_s(tw.VARIANT_PROFILES["wp23_cc_p33x"]), 8.0)
        for name, prof in tw.VARIANT_PROFILES.items():
            if name != "wp23_cc_p33x":
                self.assertFalse(prof.get("wp23_cc_final", False) or prof.get("wp23_cc_tight_relief", False), name)
                self.assertEqual(tw.wp23_cc_final_reserve_s(prof), 0.0, name)  # every other variant: same deadlines

    def test_final_tail_budget(self):
        from trial_wallpaper import rescue_min_relief, wp23_cc_final_seconds as fin

        self.assertEqual(fin(16.0, 12), 11)  # tail 16 s -> 11 s of compactor, 4.5 s kept
        self.assertEqual(fin(30.0, 12), 12)  # capped
        self.assertLess(fin(9.0, 12), 5)  # too short -> skipped by the caller (< 5)
        self.assertEqual(fin(-1.0, 12), 0)
        self.assertEqual(fin(float("inf"), 12), 0)
        # tight relief only within L + 16 mm and only when the knob is on
        self.assertEqual(rescue_min_relief(6010.0, 6000.0, 0, True), 0.0048)
        self.assertEqual(rescue_min_relief(6010.0, 6000.0, 0, False), 0.0)
        self.assertEqual(rescue_min_relief(6020.0, 6000.0, 0, True), 0.0)

    def test_cc_gate(self):
        from trial_wallpaper import wp23_cc_should_run as gate

        kw = dict(reach_mm=60.0, n_done=0, n_max=6, last_input_len=math.inf, rem_s=30.0)
        self.assertTrue(gate(6030.0, 6000.0, **kw))
        self.assertTrue(gate(6060.0, 6000.0, **kw))
        self.assertFalse(gate(6060.5, 6000.0, **kw))  # out of reach
        self.assertFalse(gate(6000.0, 6000.0, **kw))  # already fits: nothing to compact
        self.assertFalse(gate(None, 6000.0, **kw))
        self.assertFalse(gate(float("inf"), 6000.0, **kw))
        self.assertFalse(gate(6030.0, 6000.0, **{**kw, "n_done": 6}))  # call cap
        self.assertFalse(gate(6030.0, 6000.0, **{**kw, "rem_s": 11.9}))  # no time
        self.assertFalse(gate(6030.0, 6000.0, **{**kw, "last_input_len": 6030.3}))  # unchanged strip
        self.assertTrue(gate(6029.0, 6000.0, **{**kw, "last_input_len": 6030.0}))  # it gained: try again

    def test_cc_overrides_constant(self):
        import wallpaper_lib as wl

        self.assertEqual(wl.WP23_CC_OVERRIDES, {"cmpr_strikes": 2, "cmpr_iters": 16, "cc_mode": 2.0})

    def test_payload_and_command(self):
        import build_wp21_configs as bwc

        self.assertTrue(bwc.needs_wp23_module(["wp22_final_z", "wp23_cc_z"]))
        self.assertFalse(bwc.needs_wp23_module(["wp22_final_z", "wp21_cleanfix", None]))
        old = bwc._common_payload_files("plan_x.json", "sweep_pair_runner.py")
        self.assertEqual(old, bwc._common_payload_files("plan_x.json", "sweep_pair_runner.py", with_wp23=False))
        new = bwc._common_payload_files("plan_x.json", "sweep_pair_runner.py", with_wp23=True)
        self.assertEqual(new[: len(old) - 1], old[:-1])
        self.assertEqual(new[-1], old[-1])  # the runner stays last
        added = [f["target"] for f in new[len(old) - 1 : -1]]
        self.assertEqual(added, ["patch_spyrrow_wp23.py", "continuous_compact.rs"])
        for f in new:
            if f["source"] != "plan_x.json":
                self.assertTrue((ROOT / "experiments" / "wallpaper_router" / f["source"]).exists(), f["source"])

    def test_encryption_block(self):
        import build_wp21_configs as bwc

        # the default is the historical block, key for key and in order
        self.assertEqual(list(bwc.encryption_block().items()), [
            ("secret_name", "MVP_ARTIFACT_KEY"), ("key_env", "MVP_ARTIFACT_KEY"), ("key_file_env", "MVP_ARTIFACT_KEY_FILE"),
            ("auto_discover_git_key", True), ("cipher", "aes-256-cbc"), ("pbkdf2_iter", 200000),
        ])
        b = bwc.encryption_block("WP23_ARTIFACT_KEY", "wp23-artifact-20261224.key")
        self.assertEqual((b["secret_name"], b["key_env"], b["key_file_env"], b["git_key_filename"]),
                         ("WP23_ARTIFACT_KEY", "WP23_ARTIFACT_KEY", "WP23_ARTIFACT_KEY_FILE", "wp23-artifact-20261224.key"))
        src = (HERE / "gha" / "setup_wave_key.py").read_text(encoding="utf-8")
        self.assertIn('refusing to overwrite the shared team secret MVP_ARTIFACT_KEY', src)
        self.assertNotIn("print(key", src)

    def test_dev100_jobs(self):
        import build_wp21_configs as bwc

        cases = [{"case": f"set_{i:06d}", "group": i % 5, "family": f"f{i}", "sha256": "x", "features": {}} for i in range(4)]
        # one variant: the historical rule (order flips with case+seed index, unseen seed only off DEV30)
        one, one_orch = bwc.build_dev100_jobs(cases, [42], ["wp21_cleanfix"], dev30_ids={"set_000000"}, n_accts=8,
                                              budget=300, unseen_seed2=271828)
        self.assertEqual([(j["job"], j["order"][0], j["in_dev30"], j["slot"]) for j in one], [
            ("wp21_cleanfix__set_000000_42", "v1", True, 0),
            ("wp21_cleanfix__set_000001_42", "trial", False, 1),
            ("wp21_cleanfix__set_000001_271828", "v1", False, 2),
            ("wp21_cleanfix__set_000002_42", "v1", False, 3),
            ("wp21_cleanfix__set_000002_271828", "trial", False, 4),
            ("wp21_cleanfix__set_000003_42", "trial", False, 5),
            ("wp21_cleanfix__set_000003_271828", "v1", False, 6),
        ])
        self.assertEqual([o["batch_id"] for o in one_orch], [j["job"] for j in one])
        self.assertEqual(one_orch[0]["estimated_s"], 660)
        # two variants: an in-wave H2H, every (case, seed) on both sides and in both v1/trial orders
        two, two_orch = bwc.build_dev100_jobs(cases, [42, 662607], ["wp22_final_z", "wp23_cc_p33"], dev30_ids=set(),
                                              n_accts=8, budget=300)
        self.assertEqual(len(two), 16)
        self.assertEqual(len({o["batch_id"] for o in two_orch}), 16)
        sides: dict = {}
        for j, o in zip(two, two_orch):
            self.assertEqual((o["params"]["variant"], o["params"]["order"]), (j["variant"], j["order"]))
            sides.setdefault((j["case"], j["seed"]), {})[j["variant"]] = tuple(j["order"])
        self.assertEqual(len(sides), 8)
        for orders in sides.values():
            self.assertEqual(set(orders), {"wp22_final_z", "wp23_cc_p33"})
            self.assertNotEqual(orders["wp22_final_z"], orders["wp23_cc_p33"])

    def test_committed_wave(self):
        import json

        cfg = json.loads((ROOT / "experiments" / "wallpaper_router" / "config_wp23-cc-z.json").read_text(encoding="utf-8"))
        plan = json.loads((ROOT / "experiments" / "wallpaper_router" / "plan_wp23-cc-z.json").read_text(encoding="utf-8"))
        self.assertIn("__wp23_cc__", cfg["command"])
        self.assertIn("continuous_compact.rs", [f["target"] for f in cfg["payload_files"]])
        self.assertEqual(plan["variants"], ["wp22_final_z", "wp23_cc_z"])
        self.assertTrue(12 <= len(plan["jobs"]) <= 36)
        self.assertEqual(len(cfg["jobs"]), len(plan["jobs"]))
        self.assertTrue(all(j["case"].startswith("set_") for j in plan["jobs"]))
        pairs = {(j["case"], j["seed"]) for j in plan["jobs"]}
        for case, seed in pairs:  # every (case, seed) has both sides
            self.assertEqual({j["variant"] for j in plan["jobs"] if (j["case"], j["seed"]) == (case, seed)},
                             {"wp22_final_z", "wp23_cc_z"})

    def test_find_wp23_layouts(self):
        pbj = _load(ROOT / "experiments" / "bigjump_v3" / "patch_spyrrow_bigjump.py", "pbj_repo")
        found = pbj.find_wp23()
        self.assertIsNotNone(found)
        self.assertEqual((found[0].name, found[1].name), ("patch_spyrrow_wp23.py", "continuous_compact.rs"))
        with tempfile.TemporaryDirectory() as td:
            flat = Path(td) / "job"
            flat.mkdir()
            shutil.copy(ROOT / "experiments" / "bigjump_v3" / "patch_spyrrow_bigjump.py", flat)
            self.assertIsNone(_load(flat / "patch_spyrrow_bigjump.py", "pbj_old").find_wp23())  # old wave payload
            shutil.copy(HERE / "patch_spyrrow_wp23.py", flat)
            shutil.copy(HERE / "continuous_compact.rs", flat)
            found = _load(flat / "patch_spyrrow_bigjump.py", "pbj_flat").find_wp23()
            self.assertEqual(found[0].parent, flat)


@unittest.skipUnless(__import__("os").environ.get("SPYRROW_WP23_DIR"), "needs SPYRROW_WP23_DIR (a wp23 spyrrow build)")
class TestWp23PipelineHelper(unittest.TestCase):
    """`wallpaper_lib.whole_strip_cc_squeeze` exactly as Step 3.00 calls it, on a hand-made 4-rectangle strip."""

    def test_whole_strip_cc_squeeze(self):
        import os

        sys.path.insert(0, os.environ["SPYRROW_WP23_DIR"])
        import checker as checker_mod
        import tile_v2 as tv2
        import wallpaper_lib as wl
        from orientation import OrientationPolicy
        from validate_layout import read_problem, validate_layout

        spy, ok = tv2.init_spyrrow()
        self.assertTrue(ok)
        self.assertTrue(getattr(spy, "__wp23_cc__", False))
        problem = {"L": 1000, "W": 130, "pieces": [{"id": "r", "quantity": 4, "vertices": [[0, 0], [100, 0], [100, 60], [0, 60]]}]}
        _, width, pieces = read_problem(problem)
        layout, norm, ext, _ = tv2._layout_from_placed_tuples([("r", 0.0, 112.0 * i, 2.0) for i in range(4)], pieces)
        tile = tv2.Tile(sets=1, extent=ext, layout=layout, pieces=pieces, width=width, placed_tuples=norm, tag="t")
        sq, out = wl.whole_strip_cc_squeeze(
            spy, problem, pieces, [tile], [0.0], [0], target_n=1, workers=1, seconds=5, seed=3,
            policy=OrientationPolicy(mode="Z"), validate_fn=validate_layout,
        )
        self.assertIsNotNone(sq)
        self.assertLess(out, ext - 50.0)
        doc = tv2.combine_chain_to_contest([sq], [0.0], [0], pieces)
        self.assertTrue(checker_mod.check({**problem, "L": int(math.ceil(out + 0.01))}, doc).get("valid"))
        # too short a budget is refused before any solve
        self.assertEqual(wl.whole_strip_cc_squeeze(
            spy, problem, pieces, [tile], [0.0], [0], target_n=1, workers=1, seconds=4, seed=3,
            policy=OrientationPolicy(mode="Z"), validate_fn=validate_layout,
        ), (None, math.inf))


if __name__ == "__main__":
    unittest.main()
