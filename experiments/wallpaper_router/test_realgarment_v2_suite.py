"""Unit test for the opt-in `realgarment_v2` suite in `build_wp21_configs.py`."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
for _p in (
    ROOT / "experiments" / "bolt_z300",
    ROOT / "experiments" / "bigjump_v3",
    ROOT / "experiments" / "wallpaper_router",
):
    sys.path.insert(0, str(_p))


class TestRealGarmentV2Suite(unittest.TestCase):
    def test_cases_match_manifest(self):
        import build_wp21_configs as bwc

        cases = bwc.build_realgarment_v2_cases(ROOT)
        self.assertEqual(len(cases), 93)
        self.assertEqual(Counter(c["mode"] for c in cases), {"Z": 31, "B": 31, "S": 31})
        self.assertEqual(Counter(c["group"] for c in cases), {"rg": 62, "fs": 25, "up": 6})
        rg_dir = ROOT / "bench" / "data" / "realgarment_v2"
        manifest = json.loads((rg_dir / "manifest.json").read_text(encoding="utf-8"))
        by_id = {r["id"]: r for r in manifest["rows"]}
        for c in cases:
            row = by_id[c["case"]]
            self.assertEqual(c["sha256"], row["sha256"])
            self.assertEqual(c["mode"], row["rotation"])
            self.assertEqual(Path(row["file"]).name, f"{c['case']}.json")
            self.assertTrue((rg_dir / f"{c['case']}.json").is_file())


if __name__ == "__main__":
    unittest.main()
