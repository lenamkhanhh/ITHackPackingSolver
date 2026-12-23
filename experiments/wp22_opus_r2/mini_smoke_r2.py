"""Mini-smoke Vong 2: goi lai `experiments/wp22_opus/mini_smoke.py` (cung cham checker + margin_audit + khoa goc),
ghi SHA-256 cua checker/checker.py truoc va sau vao `<out>/checker_sha.json`.

    python experiments/wp22_opus_r2/mini_smoke_r2.py --spyrrow <dir> --budget 60 --seed 42 \
        --case bench/data/dev/set_000153.json ... --variants wp21_cleanfix wp22_zl --out experiments/wp22_opus_r2/smoke/<run>

`--trial <file>` cho phep chay ban dev truoc khi variant duoc dang ky trong trial_wallpaper.py.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "wp22_opus"))
import mini_smoke as ms  # noqa: E402


def _sha() -> str:
    return hashlib.sha256((ROOT / "checker" / "checker.py").read_bytes()).hexdigest()


def main() -> int:
    argv = list(sys.argv[1:])
    trial = None
    if "--trial" in argv:
        i = argv.index("--trial")
        trial = Path(argv[i + 1]).resolve()
        del argv[i : i + 2]
    out = Path(argv[argv.index("--out") + 1])
    out.mkdir(parents=True, exist_ok=True)
    before = _sha()
    if trial is not None:
        spec = importlib.util.spec_from_file_location("trial_dev", trial)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        ms.TRIAL = trial
        ms.VARIANT_PROFILES = mod.VARIANT_PROFILES
        ms.variant_tilt_deg = mod.variant_tilt_deg
    sys.argv = [sys.argv[0]] + argv
    rc = ms.main()
    after = _sha()
    (out / "checker_sha.json").write_text(json.dumps({"before": before, "after": after, "equal": before == after}), encoding="utf-8")
    print("checker sha before", before[:12], "after", after[:12], "equal", before == after)
    return rc if before == after else 3


if __name__ == "__main__":
    raise SystemExit(main())
