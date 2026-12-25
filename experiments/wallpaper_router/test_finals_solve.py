"""Unit tests for the unified finals entrypoint (`finals_solve.py`)."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "wallpaper_router"))


class TestFinalsSolve(unittest.TestCase):
    def test_select_finals_variant_matrix(self):
        import finals_solve as fs

        self.assertEqual(fs.select_finals_variant("Z", 0.0), "wp22_final_z")
        self.assertEqual(fs.select_finals_variant("Z", 2.0), "wp22_final_z")
        self.assertEqual(fs.select_finals_variant("B", 0.0), "wp22_final_z")
        self.assertEqual(fs.select_finals_variant("B", 1.0), "wp22_flat_tilt1")
        self.assertEqual(fs.select_finals_variant("B", 2.0), "wp22_flat_tilt2")
        self.assertEqual(fs.select_finals_variant("S", 0.0), "wp21_flat_only")
        self.assertEqual(fs.select_finals_variant("S", 1.0), "wp22_flat_tilt1")
        self.assertEqual(fs.select_finals_variant("S", 2.0), "wp22_flat_tilt2")
        self.assertEqual(fs.select_finals_variant("S", 0.0, max_pieces_ub=120), "wp26_bs_direct")
        self.assertEqual(fs.select_finals_variant("B", 0.0, max_pieces_ub=320), "wp26_bs_direct")
        self.assertEqual(fs.select_finals_variant("S", 0.0, max_pieces_ub=321), "wp21_flat_only")
        self.assertEqual(fs.select_finals_variant("B", 0.0, max_pieces_ub=600), "wp22_final_z")
        self.assertEqual(fs.select_finals_variant("Z", 0.0, max_pieces_ub=100), "wp22_final_z")
        self.assertEqual(fs.select_finals_variant("S", 2.0, max_pieces_ub=100), "wp22_flat_tilt2")
        with self.assertRaises(ValueError):
            fs.select_finals_variant("X", 0.0)
        with self.assertRaises(ValueError):
            fs.select_finals_variant("B", -1.0)

    def test_compute_max_pieces_ub_on_real_cases(self):
        import finals_solve as fs

        rg_dir = ROOT / "bench" / "data" / "realgarment_v2"
        d_s = json.loads((rg_dir / "rg2_005_rg_shirt_raglan_XL_rotS.json").read_text(encoding="utf-8"))
        d_b = json.loads((rg_dir / "rg2_011_rg_tshirt_uniform_M_L_rotB.json").read_text(encoding="utf-8"))
        d_btc = json.loads((ROOT / "bench" / "data" / "dev" / "set_000745.json").read_text(encoding="utf-8"))

        ub_s = fs.compute_max_pieces_ub(d_s)
        ub_b = fs.compute_max_pieces_ub(d_b)
        ub_btc = fs.compute_max_pieces_ub(d_btc)
        assert ub_s is not None and ub_b is not None and ub_btc is not None
        self.assertLessEqual(ub_s, fs.BS_DIRECT_MAX_PIECES_UB)
        self.assertLessEqual(ub_b, fs.BS_DIRECT_MAX_PIECES_UB)
        self.assertGreater(ub_btc, fs.BS_DIRECT_MAX_PIECES_UB)
        self.assertEqual(fs.select_finals_variant("S", 0.0, max_pieces_ub=ub_s), "wp26_bs_direct")
        self.assertEqual(fs.select_finals_variant("B", 0.0, max_pieces_ub=ub_b), "wp26_bs_direct")
        self.assertEqual(fs.select_finals_variant("S", 0.0, max_pieces_ub=ub_btc), "wp21_flat_only")
        self.assertEqual(fs.select_finals_variant("B", 0.0, max_pieces_ub=ub_btc), "wp22_final_z")

    def test_resolve_mode_auto_on_realgarment_v2(self):
        import finals_solve as fs

        rg_dir = ROOT / "bench" / "data" / "realgarment_v2"
        manifest = json.loads((rg_dir / "manifest.json").read_text(encoding="utf-8"))
        seen = set()
        for r in manifest["rows"]:
            rot = r["rotation"]
            if rot in seen:
                continue
            data = json.loads((rg_dir / f"{r['id']}.json").read_text(encoding="utf-8"))
            self.assertEqual(fs.resolve_mode(data, "auto"), rot)
            self.assertEqual(fs.resolve_mode(data, "Z"), "Z")
            seen.add(rot)
            if len(seen) == 3:
                break
        self.assertEqual(seen, {"Z", "B", "S"})
        with patch.dict(os.environ, {"BOLT_ORIENTATION_MODE": "B"}):
            self.assertEqual(fs.resolve_mode({"L": 6000, "W": 1500, "pieces": []}, "auto"), "B")

    def test_checker_sha_unchanged(self):
        import finals_solve as fs

        sha = hashlib.sha256((ROOT / "checker" / "checker.py").read_bytes()).hexdigest()
        self.assertEqual(sha, fs.CHECKER_SHA256)


if __name__ == "__main__":
    unittest.main()
