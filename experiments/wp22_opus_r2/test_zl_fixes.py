"""Unit test cho helper probe P1 (`zl_fixes`): hop squeeze cao max(W - HEIGHT_TRIM, dinh that), khong vuot W."""
from __future__ import annotations

import inspect
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
for _p in ("bolt_z300", "periodic_x", "wp22_opus_r2"):
    sys.path.insert(0, str(ROOT / "experiments" / _p))

import tile_v2 as tv2  # noqa: E402
import zl_fixes as zl  # noqa: E402

PIECES = {"a": SimpleNamespace(radius=None, vertices=[(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)])}


class TestZlFixes(unittest.TestCase):
    def test_container_height(self):
        W = 1500.0
        base = W - tv2.HEIGHT_TRIM
        self.assertEqual(zl.container_height(W, [("a", 0.0, 0.0, 1300.0)], PIECES), base)
        self.assertAlmostEqual(zl.container_height(W, [("a", 0.0, 0.0, 1399.9895)], PIECES), 1499.9895, places=6)
        self.assertEqual(zl.container_height(W, [("a", 0.0, 0.0, 1400.5)], PIECES), W)
        self.assertEqual(zl.container_height(W, [], PIECES), base)

    def test_same_signature_as_shared_squeeze(self):
        self.assertEqual(
            list(inspect.signature(zl.squeeze_placed_headroom).parameters),
            list(inspect.signature(tv2.squeeze_placed_spyrrow).parameters),
        )


if __name__ == "__main__":
    unittest.main()
