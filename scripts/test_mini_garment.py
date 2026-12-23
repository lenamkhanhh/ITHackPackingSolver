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


# ----------------------------------------------------------------------------------------------
# Round 2 (v2): L*W from the input, ub, Gate 2b / 4b
# ----------------------------------------------------------------------------------------------
import importlib.util  # noqa: E402
import re  # noqa: E402


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _block(side: float, qty: int = 1, pid: str = "p") -> dict:
    return {"id": pid, "quantity": qty, "vertices": [[0, 0], [side, 0], [side, side], [0, side]]}


def _prob(L: int, pieces: list) -> dict:
    return {"L": L, "W": 1500, "pieces": pieces}


class RunnerAreaAndUb(unittest.TestCase):
    def test_saved_mm2_follows_L_times_W(self):
        bs = _load(ROOT / "experiments" / "wallpaper_router" / "bs_pair_runner.py", "bs_pair_runner_t")
        sw = _load(ROOT / "experiments" / "periodic_x" / "sweep_pair_runner.py", "sweep_pair_runner_t")
        for L in (6000, 12000, 15000):
            data = {"L": L, "W": 1500}
            for mod in (bs, sw):
                self.assertEqual(mod.saved_mm2(data, 0.01), round(L * 1500 * 0.01, 3), (mod.__name__, L))
        # at L=6000 the value equals the old hard-coded 9000000.0 formula
        self.assertEqual(bs.saved_mm2({"L": 6000, "W": 1500}, 0.0123456789), round(9000000.0 * 0.0123456789, 3))

    def test_ub_at_three_sheet_lengths(self):
        piece = _block(1000)  # kit area 1.0e6 mm2
        for L, ub in ((6000, 9), (12000, 18), (15000, 22)):
            self.assertEqual(V.compute_ub(_prob(L, [piece])), ub, L)

    def test_no_absolute_sheet_constant_left_in_owned_code(self):
        files = [p for p in (ROOT / "experiments" / "wallpaper_router").glob("*.py") if not p.name.startswith("test_")]
        files += [ROOT / "experiments" / "periodic_x" / "sweep_pair_runner.py",
                  ROOT / "experiments" / "periodic_x" / "build_poc_config.py"]
        pat = re.compile(r"(?<![\w.])(6000|9000000)(\.0)?(?![\w])")
        for f in files:
            for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("#")[0]
                if pat.search(code) and not code.lstrip().startswith(('"', "'")):
                    self.fail(f"{f.name}:{i}: {line.strip()}")

    def test_trial_gates_are_relative_to_length(self):
        # rescue / SLP windows are `length + 45.0` / `length + 18.0`: at L=6000 they equal the old 6045 / 6018
        src = (ROOT / "experiments" / "wallpaper_router" / "trial_wallpaper.py").read_text(encoding="utf-8")
        self.assertIn("length < best_e[0] <= length + 45.0", src)
        self.assertIn("length < entry_f[0] <= length + 18.0", src)
        self.assertIn("flat_next_len > length + flat_guard_mm", src)
        self.assertEqual((6000 + 45.0, 6000 + 18.0), (6045.0, 6018.0))


class Gate2bAndGate4b(unittest.TestCase):
    def _row(self, group="A", ub=None, ex=None):
        return {"group": group, "ub": ub, "exempt_short_top": ex}

    def test_gate2b_fails_when_ub_too_low(self):
        p = _prob(12000, [_block(1400, 1, "x_torso")])  # kit 1.96e6 -> ub 9 (< 11 for A)
        self.assertEqual(V.compute_ub(p), 9)
        self.assertTrue(any("ub 9 < 11" in e for e in V.gate2b(p, self._row("A", 9))))
        self.assertEqual(V.gate2b(p, self._row("B", 9)), [])

    def test_gate2b_short_top_needs_exemption_reason(self):
        short = {"id": "L_ftorso", "quantity": 1, "vertices": [[0, 0], [400, 0], [400, 300], [0, 300]]}
        p = _prob(12000, [short])
        ub = V.compute_ub(p)
        self.assertTrue(any("top body length" in e for e in V.gate2b(p, self._row("B", ub))))
        self.assertEqual(V.gate2b(p, self._row("B", ub, "cropped top, real 400 mm garment")), [])
        self.assertTrue(any("only allowed in group B" in e for e in V.gate2b(p, self._row("A", ub, "x"))))
        long_ = _prob(12000, [{"id": "L_ftorso", "quantity": 1, "vertices": [[0, 0], [600, 0], [600, 300], [0, 300]]}])
        self.assertTrue(any("not short" in e for e in V.gate2b(long_, self._row("B", V.compute_ub(long_), "x"))))

    def test_exemption_cap_two_b_problems(self):
        rows = [{"group": "B", "exempt_short_top": "r"}] * 3
        self.assertTrue(V.exempt_count_check(rows))
        self.assertEqual(V.exempt_count_check(rows[:2]), [])
        self.assertEqual(V.exempt_count_check(ROWS), [])

    def test_gate4b_fails_on_saturation_and_on_window(self):
        self.assertEqual(V.gate4b_verdict({"Z": {"n": 11, "ub": 14, "coverage": 80.0}}), [])
        self.assertTrue(any("smoke_Z_n" in e for e in V.gate4b_verdict({"Z": {"n": 14, "ub": 14, "coverage": 80.0}})))
        self.assertTrue(any("outside" in e for e in V.gate4b_verdict({"Z": {"n": 5, "ub": 14, "coverage": 74.9}})))
        self.assertTrue(any("outside" in e for e in V.gate4b_verdict({"Z": {"n": 5, "ub": 14, "coverage": 88.1}})))

    def test_manifest_v2_fields(self):
        for r in ROWS:
            p = V.load_problem(r)
            self.assertEqual((r["L"], r["W"]), (p["L"], p["W"]))
            self.assertTrue(r["id"].endswith("_v2"))
            self.assertEqual(V.gate2b(p, r), [], r["id"])
            self.assertEqual(r["ub"], V.compute_ub(p))
        self.assertEqual(V.deep_concave_c_check(ROWS), [])


if __name__ == "__main__":
    unittest.main()
