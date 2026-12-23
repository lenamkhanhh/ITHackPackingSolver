"""Fast local unit tests for Big-Jump #3 (Fixed-Box) and Big-Jump #4 (p2 Periodic-X)."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "hybrid_v1" / "frozen"))
sys.path.insert(0, str(ROOT / "experiments" / "bolt_z300"))
sys.path.insert(0, str(ROOT / "experiments" / "periodic_x"))
sys.path.insert(0, str(ROOT / "experiments" / "bigjump_v3"))

sys.path.insert(0, str(ROOT / "experiments" / "hybrid_v1" / "frozen" / "checker"))
sys.path.insert(0, str(ROOT / "experiments" / "hybrid_v1" / "frozen" / "solver"))
sys.path.insert(0, str(ROOT / "experiments" / "hybrid_v1" / "frozen" / "vinh"))
import bigjump_lib as bj  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402
from checker import check as checker_check  # noqa: E402
import safety  # noqa: E402
import json  # noqa: E402


class _Piece:
    def __init__(self, pid: str, verts: list[tuple[float, float]], qty: int = 1):
        self.id = pid
        self.vertices = verts
        self.radius = 0.0
        self.quantity = qty
        from shapely.geometry import Polygon
        self.area = float(Polygon(verts).area)


class TestBigJumpV3(unittest.TestCase):
    def test_p2_verify_and_unroll_passes_official_checker(self):
        # Asymmetric right trapezoid: wide bottom (60), narrow top (20), height 100
        # Under p2 with period = 46 mm and W = 120 mm, adjacent 180-deg copies interlock seamlessly!
        trap = [(0.0, 0.0), (60.0, 0.0), (20.0, 100.0), (0.0, 100.0)]
        pieces = {"T": _Piece("T", trap, qty=1)}
        # Place T at (tx=2, ty=8, ang=0) -> x in [2, 62], y in [8, 108], cx = 32
        # Under p2 with P = 48: m=1 maps (x, y) -> (96 - x, 120 - y):
        # bottom edge y=8 (x in 2..62) -> top edge y=112 (x in 34..94)
        # sloped edge (62,8)->(22,108) vs m=1 sloped edge (34,112)->(74,12): separated by > 4 mm!
        period = 48.0
        width = 120.0
        placed = [("T", 0.0, 2.0, 8.0)]
        ver = bj.verify_p2_tile(placed, period, pieces, width, min_gap_required=1.0001)
        self.assertTrue(ver["valid"], f"Expected valid p2 tile, got {ver}")
        self.assertGreater(ver["min_gap_mm"], 2.0)

        # Unroll q=8 alternating copies -> verify with OFFICIAL checker.py!
        tile = up.PeriodicTile(
            sets=1,
            period=period,
            placed_tuples=placed,
            counts={"T": 1},
            width=width,
            tag="test_p2",
        )
        copies, ext = bj.unroll_p2_copies(tile, 8, pieces)
        self.assertEqual(len(copies), 8)
        # 8 copies should be MUCH shorter than 8 * 60 = 480 mm (should be ~ 8*48 + 20 ~ 404 mm!)
        self.assertLess(ext, 420.0)

        all_t = [t for c in copies for t in c]
        layout, _, actual_ext, max_y = tv2._layout_from_placed_tuples(all_t, pieces)
        self.assertLessEqual(max_y, width + 1e-4)

        problem = {
            "L": 450.0,
            "W": width,
            "min_gap": 1.0,
            "pieces": [{"id": "T", "vertices": [[float(x), float(y)] for x, y in trap], "quantity": 1}],
        }
        res = checker_check(problem, layout)
        self.assertTrue(res["valid"], f"Official checker failed on p2 unroll: {res}")
        self.assertEqual(res["n"], 8)
        audit = safety.margin_audit(problem, layout, required=1.0001)
        self.assertTrue(audit["margin_ok"], f"Margin audit failed on p2 unroll: {audit}")

    def test_p2_detects_seam_self_collision(self):
        # Rectangle of width 60 placed overlapping x=0 seam at y=50..70 (center y=60 = W/2):
        # Its 180-deg twin across x=0 is ITSELF -> guaranteed self-collision!
        rect = [(0.0, 0.0), (60.0, 0.0), (60.0, 20.0), (0.0, 20.0)]
        pieces = {"R": _Piece("R", rect, qty=1)}
        placed = [("R", 0.0, -10.0, 50.0)]
        ver = bj.verify_p2_tile(placed, 80.0, pieces, 120.0, min_gap_required=1.0001)
        self.assertFalse(ver["valid"], "Expected p2 self-collision across x=0 seam to be caught!")

    def test_choose_p2_k_covers_dev30_families(self):
        dev_dir = ROOT / "bench" / "data" / "dev"
        if not dev_dir.is_dir():
            self.skipTest("dev data dir not present")
        covered = 0
        total = 0
        for p in sorted(dev_dir.glob("set_*.json")):
            total += 1
            data = json.loads(p.read_text(encoding="utf-8"))
            W = float(data["W"])
            L = float(data["L"])
            pieces = {}
            for s in data["pieces"]:
                if "radius" in s:
                    obj = type("C", (), {"id": s["id"], "radius": float(s["radius"]), "vertices": [], "quantity": int(s["quantity"]), "area": 3.14159265 * float(s["radius"]) ** 2})()
                else:
                    obj = _Piece(s["id"], s["vertices"], qty=int(s["quantity"]))
                pieces[s["id"]] = obj
            set_area = sum(x.area * x.quantity for x in pieces.values())
            ub = int((L * W) // set_area)
            res = bj.choose_p2_k(pieces, W, L, ub)
            if res is not None:
                covered += 1
        self.assertEqual(covered, total, f"Expected choose_p2_k to cover all {total} dev cases, got {covered}")

    def test_strict_mock_spyrrow_v010_signatures_for_fixed_box_and_p2(self):
        """Exercise EVERY spyrrow v0.10.0 call path in bigjump_lib with strict signature checks!"""
        from orientation import OrientationPolicy
        from validate_layout import validate_layout

        ALLOWED_OVERRIDES = {
            "periodic",
            "fixed_box_target",
            "pin_first_n",
            "free_x_min",
            "expl_step",
            "expl_strikes",
            "expl_iters",
            "cmpr_strikes",
            "cmpr_iters",
            "cmpr_step0",
            "cmpr_step1",
            "cmpr_decay",
            "cmpr_recover",
            "coord_descents",
        }

        class _PlacedItem:
            def __init__(self, pid: str, translation: tuple[float, float], rotation: float):
                self.id = pid
                self.translation = translation
                self.rotation = rotation
                self.reflected = False

        class _Sol:
            def __init__(self, width: float, placed_items: list[_PlacedItem]):
                self.width = width
                self.placed_items = placed_items
                self.density = 0.85

        class _Item:
            def __init__(self, id: str, shape: list, demand: int, allowed_orientations=None):
                self.id = id
                self.shape = shape
                self.demand = demand
                self.allowed_orientations = allowed_orientations

        class _Config:
            def __init__(self, **kwargs):
                assert "initial_solution" not in kwargs, "initial_solution belongs in instance.solve(), NOT Config!"
                self.kwargs = kwargs

        class _Inst:
            def __init__(self, name: str, strip_height: float, items: list[_Item]):
                self.name = name
                self.strip_height = strip_height
                self.items = items

            def solve(self, config, *, initial_solution=None, overrides=None):
                assert isinstance(config, _Config)
                if overrides:
                    bad = set(overrides) - ALLOWED_OVERRIDES
                    assert not bad, f"Unsupported override keys: {bad}"
                if initial_solution is not None:
                    assert isinstance(initial_solution, _Sol)
                    if overrides and "fixed_box_target" in overrides:
                        return _Sol(float(overrides["fixed_box_target"]), initial_solution.placed_items)
                    return initial_solution
                # Build mock p2 trapezoid placement shifted by centered y_offset
                sep = float(config.kwargs["min_items_separation"])
                y_offset = sep - 0.5 * tv2.HEIGHT_TRIM
                return _Sol(48.0, [_PlacedItem("T", (2.0, 8.0 + y_offset), 0.0)])

        mock_mod = type(
            "MockSpyrrow",
            (),
            {
                "PlacedItem": _PlacedItem,
                "StripPackingSolution": _Sol,
                "StripPackingConfig": _Config,
                "StripPackingInstance": _Inst,
                "Item": _Item,
            },
        )()

        trap = [(0.0, 0.0), (60.0, 0.0), (20.0, 100.0), (0.0, 100.0)]
        pieces = {"T": _Piece("T", trap, qty=1)}
        problem = {
            "L": 450,
            "W": 120,
            "min_gap": 1.0,
            "pieces": [{"id": "T", "vertices": [[float(x), float(y)] for x, y in trap], "quantity": 1}],
        }
        policy = OrientationPolicy(mode="Z")

        # 1. Exercise build_p2_tile_spyrrow
        pt = bj.build_p2_tile_spyrrow(
            mock_mod, problem, pieces, {"T": 1}, sets=1, seconds=5, seed=1, workers=1, policy=policy
        )
        self.assertIsNotNone(pt)
        assert pt is not None
        self.assertAlmostEqual(float(getattr(pt, "y_mirror", 0.0)), 120.0, places=5)

        # 2. Exercise squeeze_p2_tile_spyrrow
        pt_sq = bj.squeeze_p2_tile_spyrrow(
            mock_mod, problem, pieces, pt, seconds=5, seed=2, workers=1, policy=policy
        )
        self.assertIsNotNone(pt_sq)

        # 2b. Boundary stress test: piece touching EXACT jagua-rs floor (y = sep) at max relief!
        # Previously caused 97/97 `[squeeze_p2] verify failed -> y_bounds` in confirm5!
        class _FloorTouchingInst(_Inst):
            def solve(self, config, *, initial_solution=None, overrides=None):
                sep = float(config.kwargs["min_items_separation"])
                return _Sol(47.5, [_PlacedItem("T", (2.0, sep), 0.0)])

        floor_mock = type(
            "FloorMockSpyrrow",
            (),
            {
                "PlacedItem": _PlacedItem,
                "StripPackingSolution": _Sol,
                "StripPackingConfig": _Config,
                "StripPackingInstance": _FloorTouchingInst,
                "Item": _Item,
            },
        )()
        pt_max_rel = up.PeriodicTile(
            sets=1,
            period=48.0,
            placed_tuples=[("T", 0.0, 2.0, 8.0)],
            counts={"T": 1},
            width=120.0,
            tag="test_max_rel",
            relief=tv2.SQUEEZE_RELIEF_MAX,
        )
        pt_max_rel.y_mirror = 120.0  # type: ignore[attr-defined]
        pt_floor_sq = bj.squeeze_p2_tile_spyrrow(
            floor_mock, problem, pieces, pt_max_rel, seconds=5, seed=3, workers=1, policy=policy
        )
        self.assertIsNotNone(pt_floor_sq, "Floor-touching squeeze_p2 at max relief MUST pass y_bounds!")
        assert pt_floor_sq is not None
        self.assertGreater(pt_floor_sq.placed_tuples[0][3], 0.001)

        # 3. Exercise unroll_p2_to_target_tile + fixed_box_solve_spyrrow
        unr_tile, _ = bj.unroll_p2_to_target_tile(pt, pieces, target_n=6, policy=policy)
        fb_tile, fb_ext, fb_info = bj.fixed_box_solve_spyrrow(
            mock_mod,
            problem,
            pieces,
            [unr_tile],
            [0.0],
            [0],
            target_n=6,
            target_width=449.95,
            seconds=5,
            seed=3,
            workers=1,
            policy=policy,
            validate_fn=validate_layout,
        )
        self.assertIsNotNone(fb_tile, f"Expected fixed_box mock pass, got {fb_info}")
        self.assertTrue(fb_info["ok"])


if __name__ == "__main__":
    unittest.main()
