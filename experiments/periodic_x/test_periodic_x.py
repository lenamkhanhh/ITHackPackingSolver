"""Unit tests for Periodic-X 3-copy verification, exact minimax-overhang unrolling,
and exact contest checker + safety.margin_audit compliance.
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

EXP_DIR = Path(__file__).resolve().parent
BOLT_DIR = EXP_DIR.parent / "bolt_z300"
FROZEN_DIR = EXP_DIR.parent / "hybrid_v1" / "frozen"
sys.path[:0] = [
    str(EXP_DIR),
    str(BOLT_DIR),
    str(FROZEN_DIR / "checker"),
    str(FROZEN_DIR / "solver"),
    str(FROZEN_DIR / "vinh"),
]

from checker import check as checker_check  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402
import safety  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402
from validate_layout import read_problem  # noqa: E402


def _make_l_problem(L: int = 1000, W: int = 140) -> dict:
    # 1-piece kit: L-shape 60x60 with 30x30 leg, quantity 2 per kit
    return {
        "L": int(L),
        "W": int(W),
        "pieces": [
            {
                "id": "L0",
                "quantity": 2,
                "vertices": [
                    [0.0, 0.0],
                    [60.0, 0.0],
                    [60.0, 30.0],
                    [30.0, 30.0],
                    [30.0, 60.0],
                    [0.0, 60.0],
                ],
            }
        ],
    }


def _interlocked_periodic_l_placed() -> tuple[list[tuple[str, float, float, float]], float]:
    # Two interlocked pairs stacked in W=140 with >= 2.0 mm clearance everywhere (period P=94):
    # Row 0 (y in [0, 62]):
    #   L_a at (0, 0), angle=0 -> [0,60]x[0,30] U [0,30]x[0,60]
    #   L_b rotated 180 at (92, 62) -> [32,92]x[32,62] U [62,92]x[2,62]
    #   Gap between L_a and L_b: >= 2.0 mm.
    #   Next copy of L_a at x=+94 -> gap to L_b (x_max=92) is 2.0 mm!
    # Row 1 (y in [65, 127]), shifted horizontally by +47 (straddling the periodic seam x=94!):
    #   L_c at (47, 65), angle=0 -> x in [47, 107] (crosses x=94!)
    #   L_d rotated 180 at (139 - 94 = 45, 127) -> x in [-15, 45] (crosses x=0!)
    P = 94.0
    placed = [
        ("L0", 0.0, 0.0, 0.0),
        ("L0", 180.0, 92.0, 62.0),
        ("L0", 0.0, 47.0, 65.0),
        ("L0", 180.0, 45.0, 127.0),
    ]
    return placed, P


class TestPeriodicX(unittest.TestCase):
    def test_verify_periodic_3copy_valid_and_collision(self) -> None:
        prob = _make_l_problem(L=1000, W=140)
        _, W, pieces = read_problem(prob)
        placed, P = _interlocked_periodic_l_placed()

        ver_ok = up.verify_periodic_3copy(placed, P, pieces, W, min_gap_required=1.0001)
        self.assertTrue(ver_ok["valid"], f"Expected valid periodic tile: {ver_ok}")
        self.assertGreaterEqual(ver_ok["min_gap_mm"], 1.9)

        # Shrink period so copy +1 collides with copy 0 across seam -> MUST fail!
        ver_bad = up.verify_periodic_3copy(placed, P - 3.0, pieces, W, min_gap_required=1.0001)
        self.assertFalse(ver_bad["valid"], f"Expected collision on shrunk period: {ver_bad}")

    def test_optimal_cut_unroll_passes_checker_and_margin(self) -> None:
        prob = _make_l_problem(L=600, W=140)
        _, W, pieces = read_problem(prob)
        placed, P = _interlocked_periodic_l_placed()
        # 4 pieces = 2 kits per period; unroll q=3 -> 6 kits = 12 pieces
        unrolled, info = up.optimal_cut_unroll(placed, P, pieces, W, q_copies=3)
        self.assertEqual(len(unrolled), 12)
        self.assertLess(info["overhang_mm"], 60.0)
        self.assertAlmostEqual(
            info["unrolled_len_mm"],
            3 * P + info["overhang_mm"],
            places=2,
        )

        layout, _, ext, max_y = tv2._layout_from_placed_tuples(unrolled, pieces)
        self.assertLessEqual(ext, 600.0)
        self.assertLessEqual(max_y, W)

        verdict = checker_check(prob, layout)
        self.assertTrue(verdict["valid"], f"Checker failed: {verdict}")
        self.assertEqual(verdict["n"], 6)
        audit = safety.margin_audit(prob, layout, required=1.0001)
        self.assertTrue(audit["margin_ok"], f"Margin audit failed: {audit}")

    def test_unroll_with_remainder_tile_passes_checker(self) -> None:
        prob = _make_l_problem(L=600, W=140)
        _, W, pieces = read_problem(prob)
        placed, P = _interlocked_periodic_l_placed()
        policy = OrientationPolicy(mode="Z")

        per_tile = up.PeriodicTile(
            sets=2,
            period=P,
            placed_tuples=placed,
            counts={"L0": 4},
            width=W,
            tag="test_per",
        )
        # Build a 1-kit flat remainder tile (2 interlocked L-shapes)
        rem_placed = [("L0", 0.0, 0.0, 0.0), ("L0", 180.0, 92.0, 62.0)]
        rem_layout, rem_norm, rem_ext, _ = tv2._layout_from_placed_tuples(rem_placed, pieces)
        rem_tile = tv2.Tile(
            sets=1,
            extent=rem_ext,
            layout=rem_layout,
            pieces=pieces,
            width=W,
            placed_tuples=rem_norm,
            allow_180_flip=True,
            tag="rem1",
        )

        # Target 5 kits = 2 * 2 + 1
        joined, info = up.unroll_to_target_tile(per_tile, pieces, target_n=5, policy=policy, rem_tile=rem_tile)
        self.assertEqual(joined.sets, 5)
        self.assertEqual(info["rem_sets"], 1)

        verdict = checker_check(prob, joined.variants[0])
        self.assertTrue(verdict["valid"], f"Checker failed: {verdict}")
        self.assertEqual(verdict["n"], 5)
        audit = safety.margin_audit(prob, joined.variants[0], required=1.0001)
        self.assertTrue(audit["margin_ok"], f"Margin audit failed: {audit}")

    def test_strip_pinned_verifies_exact_immovability(self) -> None:
        class _FakeItem:
            def __init__(self, pid: str, rot: float, tx: float, ty: float) -> None:
                self.id = pid
                self.rotation = rot
                self.translation = (tx, ty)

        pinned = [("A", 0.0, 10.0, 20.0), ("B", 180.0, 30.0, 40.0)]
        returned_ok = [
            _FakeItem("B", 180.0, 30.001, 39.999),
            _FakeItem("C", 45.0, 120.0, 50.0),
            _FakeItem("A", 360.0, 10.0, 20.0),
        ]
        free = up._strip_pinned_from_result(returned_ok, pinned)
        self.assertEqual(free, [("C", 45.0, 120.0, 50.0)])

        returned_drifted = [
            _FakeItem("B", 180.0, 30.5, 40.0),  # drifted by 0.5 mm -> must reject!
            _FakeItem("C", 45.0, 120.0, 50.0),
            _FakeItem("A", 0.0, 10.0, 20.0),
        ]
        self.assertIsNone(up._strip_pinned_from_result(returned_drifted, pinned))

    def test_trial_periodic_imports_and_choose_k(self) -> None:
        import trial_periodic as tp

        prob = _make_l_problem(L=6000, W=1500)
        length, width, pieces = read_problem(prob)
        set_area = sum(p.area * p.quantity for p in pieces.values())
        per_set = sum(p.quantity for p in pieces.values())
        ub = int(length * width // set_area)
        k_per = tp.choose_periodic_k(pieces, width, set_area, per_set, ub)
        self.assertIsNotNone(k_per)
        self.assertGreaterEqual(k_per * per_set, 22)
        self.assertLessEqual(k_per * per_set, 68)


if __name__ == "__main__":
    unittest.main()
