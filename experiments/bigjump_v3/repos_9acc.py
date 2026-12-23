"""Dynamic 9-account geo-sweeps loader importing directly from `pre.py` (never hardcodes 6 or 8)."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

DEFAULT_PRE_PY = Path(
    "D:/Code/Code/AIO/Code/ZaloAIC/_publish/packingsolver/docs/research/triage_1216/pre.py"
)


def load_owners_from_pre(pre_path: Path = DEFAULT_PRE_PY, *, expect_count: int = 9) -> list[str]:
    """Import `owners` dynamically from `pre.py` and assert exact uniqueness & count."""
    if not pre_path.is_file():
        raise FileNotFoundError(f"Missing pre.py owner registry at {pre_path}")
    spec = importlib.util.spec_from_file_location("geo_sweeps_pre", pre_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module spec from {pre_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    owners = [str(o).strip() for o in getattr(mod, "owners", []) if str(o).strip()]
    if len(owners) != expect_count or len(set(owners)) != expect_count:
        raise ValueError(
            f"Expected {expect_count} unique owners in {pre_path}, got {len(owners)} ({owners})"
        )
    return owners


def build_repo_entries(pre_path: Path = DEFAULT_PRE_PY, *, max_parallel: int = 20) -> list[dict[str, Any]]:
    """Build `tools.gha_orchestrator` repo list scaled dynamically to `len(owners)`."""
    owners = load_owners_from_pre(pre_path)
    return [
        {
            "owner": owner,
            "repo": "geo-sweeps",
            "max_parallel": int(max_parallel),
            "weight": 1.0,
            "auth": {"mode": "gh_default"},
        }
        for owner in owners
    ]
