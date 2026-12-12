"""'current' PackingSolver controller with rotations restricted to multiples of 180 degrees (ablation)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent/'IT_Hackathon_2026_PS_WARM_20261210'))
import ps_rot  # noqa: E402
import warm  # noqa: E402

if __name__ == '__main__':
    ps_rot.patch(180)
    if '--mode' not in sys.argv:
        sys.argv += ['--mode', 'current']
    warm.main()
