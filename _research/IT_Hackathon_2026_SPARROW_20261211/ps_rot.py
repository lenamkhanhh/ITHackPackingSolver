"""Restrict PackingSolver rotations to multiples of `step` degrees without editing the shared adapter.

Wraps PS_DEEP/native.build_instance (used by run_native and warm.invoke at call time) so every item's
allowed_rotations becomes the discrete set {0, step, 2*step, ...}; mirror stays forbidden.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'IT_Hackathon_2026_PS_DEEP_20261210'))
import native  # noqa: E402

_original = native.build_instance


def patch(step):
    angles = [float(a) for a in range(0, 360, int(step))]

    def build_instance(data, n, objective):
        instance = _original(data, n, objective)
        for item in instance['item_types']:
            item['allowed_rotations'] = [{'start': a, 'end': a, 'mirror': False} for a in angles]
        return instance
    native.build_instance = build_instance
