"""Portable multi-account geo-sweeps loader (never hardcodes 6 or 8, works on any machine!).

Resolution priority:
  1. `GEO_SWEEPS_OWNERS` env var (comma-separated owner names)
  2. `GEO_SWEEPS_PRE_PY` env var pointing to a local `pre.py` with `owners = [...]`
  3. Default local `pre.py` path (if present on the original workstation)
  4. Built-in default 9-owner list (public GitHub usernames only; zero secrets!)
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import Any

DEFAULT_PRE_PY = Path(
    "D:/Code/Code/AIO/Code/ZaloAIC/_publish/packingsolver/docs/research/triage_1216/pre.py"
)

FALLBACK_OWNERS_9 = [
    "lenamkhanhh",
    "KenGieth",
    "lenamkhanh070820072-cloud",
    "thegayaic-cpu",
    "user07080403-lab",
    "wibulord2k7",
    "khanhdz36667",
    "Nhan-cpp",
    "huypham1042007-alt",
]


def load_owners_from_pre(pre_path: Path | None = None, *, expect_count: int | None = 9) -> list[str]:
    """Load unique geo-sweeps owners from env, local `pre.py`, or portable fallback."""
    env_owners = os.environ.get("GEO_SWEEPS_OWNERS", "").strip()
    if env_owners:
        owners = [o.strip() for o in env_owners.split(",") if o.strip()]
        if len(owners) != len(set(owners)) or not owners:
            raise ValueError(f"GEO_SWEEPS_OWNERS must contain unique non-empty owners, got {owners}")
        return owners

    resolved_pre = pre_path
    if resolved_pre is None:
        env_pre = os.environ.get("GEO_SWEEPS_PRE_PY", "").strip()
        resolved_pre = Path(env_pre) if env_pre else DEFAULT_PRE_PY

    if resolved_pre.is_file():
        spec = importlib.util.spec_from_file_location("geo_sweeps_pre", resolved_pre)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Cannot load module spec from {resolved_pre}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        owners = [str(o).strip() for o in getattr(mod, "owners", []) if str(o).strip()]
    else:
        owners = list(FALLBACK_OWNERS_9)

    if len(owners) != len(set(owners)):
        raise ValueError(f"Duplicate owners detected: {owners}")
    if expect_count is not None and len(owners) != expect_count:
        raise ValueError(f"Expected {expect_count} unique owners, got {len(owners)} ({owners})")
    return owners


def build_repo_entries(pre_path: Path | None = None, *, max_parallel: int = 20) -> list[dict[str, Any]]:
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
