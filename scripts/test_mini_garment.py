"""Unit tests for the Mini Real-Garment Suite (fast, < 15 s; no solver, no GarmentCode needed).

    python -m unittest scripts/test_mini_garment.py -v
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_mini_garment as V  # noqa: E402

ROWS = V.load_manifest()


class MiniGarmentSuite(unittest.TestCase):
    def test_count_and_groups(self):
        self.assertTrue(15 <= len(ROWS) <= 18, len(ROWS))
        for g in "ABC":
            n = sum(1 for r in ROWS if r["group"] == g)
            self.assertTrue(5 <= n <= 6, (g, n))

    def test_ids_unique_and_prefixed(self):
        ids = [r["id"] for r in ROWS]
        self.assertEqual(len(ids), len(set(ids)))
        for r in ROWS:
            self.assertTrue(r["id"].startswith(f"mg_{r['group']}"), r["id"])

    def test_files_match_manifest_sha256(self):
        for r in ROWS:
            path = ROOT / r["file"]
            self.assertTrue(path.exists(), r["file"])
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), r["sha256"], r["id"])
            self.assertTrue(r["file"].startswith("bench/data/mini_garment/"))

    def test_gate0_provenance(self):
        for r in ROWS:
            self.assertEqual(V.gate0(r), [], r["id"])
            self.assertEqual(V.gate5(r), [], r["id"])

    def test_gates_1_2_3_structural(self):
        for r in ROWS:
            problem = V.load_problem(r)
            self.assertEqual(V.gate1(problem), [], r["id"])
            self.assertEqual(V.gate2(problem, r), [], r["id"])
            self.assertEqual(V.gate3_structural(problem, r), [], r["id"])

    def test_checker_hash_frozen(self):
        sha = hashlib.sha256((ROOT / "checker" / "checker.py").read_bytes()).hexdigest()
        self.assertEqual(sha, V.CHECKER_SHA)

    def test_manifest_features_match_files(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_mini_garment as B
        for r in ROWS:
            problem = V.load_problem(r)
            f = B.features(problem, [])
            self.assertAlmostEqual(f["kit_pct"], r["features"]["kit_pct"], places=3, msg=r["id"])
            self.assertEqual(f["pieces_per_kit"], r["features"]["pieces_per_kit"])

    def test_no_forbidden_dirs_referenced(self):
        text = (ROOT / "bench" / "splits" / "mini_garment_manifest.jsonl").read_text(encoding="utf-8")
        for bad in ("test_locked", "bench/data/val", "bench/data/locked"):
            self.assertNotIn(bad, text)

    def test_real_source_specs_exist(self):
        for r in ROWS:
            for c in r["metadata"]["components"]:
                spec = json.loads((ROOT / c["source_spec"]).read_text(encoding="utf-8"))
                self.assertEqual(spec["garmentcode_commit"], "3b3c23c")
                self.assertGreater(len(spec["panels"]), 0)


if __name__ == "__main__":
    unittest.main()
