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
        with self.assertRaises(ValueError):
            fs.select_finals_variant("X", 0.0)
        with self.assertRaises(ValueError):
            fs.select_finals_variant("B", -1.0)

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
