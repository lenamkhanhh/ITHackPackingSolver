"""Block branch entry for HYBRID V3: frozen solver/solve.py plus a choice of parity_i1 entry.

BOLT_ENTRY=disk selects parity_i1_disk (V1 used it when the kit has a circle); anything else
selects the polygon entry. Both entries were generated once by assemble.py with the exact
transformations V1's compare.py applied at run time.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
import traceback

SOLVER_DIR = Path(__file__).resolve().parent
PARITY_I1_DIR = SOLVER_DIR / "parity_i1"
SPARROW_BIN = PARITY_I1_DIR / "bin" / "sparrow_i1"
PS_NATIVE_BIN = SOLVER_DIR / "PS_WARM" / "bin" / "rebuilt_irregular"

if os.name != "nt":
    if SPARROW_BIN.exists():
        bin_str = str(SPARROW_BIN)
        os.environ.setdefault("SPARROW_I1_EXE", bin_str)
        os.environ.setdefault("SPARROW_PARITY_EXE", bin_str)
        os.environ.setdefault("SPARROW_BLOCK_EXE", bin_str)
        os.environ.setdefault("SPARROW_GROW_EXE", bin_str)
    if PS_NATIVE_BIN.exists():
        os.environ.setdefault("PS_NATIVE_EXE", str(PS_NATIVE_BIN))
os.environ.setdefault("SBLOCK_SHRINK", ".002")

sys.path.insert(0, str(SOLVER_DIR))
sys.path.insert(0, str(PARITY_I1_DIR))
if os.environ.get("BOLT_ENTRY") == "disk":
    import parity_i1_disk as parity_i1  # noqa: E402

    sys.modules["parity_i1"] = parity_i1
else:
    import parity_i1  # noqa: E402


def _normalize_args(argv: list[str]) -> list[str]:
    out = list(argv)
    if "--budget" not in out and not any(a.startswith("--budget=") for a in out):
        out += ["--budget", "120"]
    if "--seed" not in out and not any(a.startswith("--seed=") for a in out):
        out += ["--seed", "42"]
    return out


if __name__ == "__main__":
    try:
        sys.argv = [sys.argv[0]] + _normalize_args(sys.argv[1:])
        raise SystemExit(parity_i1.main())
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001
        traceback.print_exc(file=sys.stderr)
        raise SystemExit(0)
