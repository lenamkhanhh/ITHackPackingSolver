"""Portable 11-account geo-sweeps loader (single source of truth, never hardcodes 6/8/10).

Resolution priority:
  1. `GEO_SWEEPS_OWNERS` env var (comma-separated owner names)
  2. `GEO_SWEEPS_PRE_PY` env var or local `pre.py` + verified extra owners (`KhangCloudOps`, `SkyHappyyy`)
  3. Built-in 11-owner list (public GitHub usernames only; zero secrets!)

Measured 1-wave concurrency (`CONCURRENCY_PROBE/REPORT.md` + `RETRY180.md`):
  - 8 full-20 accounts (`max_parallel=20, weight=1.0`): 160 slots
  - 3 ramp accounts (`khanhdz36667=11, Nhan-cpp=11, huypham1042007-alt=10`): 32 slots
  - Total 1-wave capacity: 192 simultaneous 3-CPU jobs (~12-13 min/wave)
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import Any

DEFAULT_PRE_PY = Path(
    "D:/Code/Code/AIO/Code/ZaloAIC/_publish/packingsolver/docs/research/triage_1216/pre.py"
)

EXTRA_VERIFIED_OWNERS = ["KhangCloudOps", "SkyHappyyy"]

FALLBACK_OWNERS_11 = [
    "lenamkhanhh",
    "KenGieth",
    "lenamkhanh070820072-cloud",
    "thegayaic-cpu",
    "user07080403-lab",
    "wibulord2k7",
    "khanhdz36667",
    "Nhan-cpp",
    "huypham1042007-alt",
    "KhangCloudOps",
    "SkyHappyyy",
]

MEASURED_MAX_PARALLEL: dict[str, int] = {
    "khanhdz36667": 11,
    "Nhan-cpp": 11,
    "huypham1042007-alt": 10,
}


def load_owners_from_pre(
    pre_path: Path | None = None,
    *,
    expect_count: int | None = None,
    include_extras: bool = True,
) -> list[str]:
    """Load unique geo-sweeps owners from env, local `pre.py`, or portable 11-owner fallback."""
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
        if include_extras:
            for extra in EXTRA_VERIFIED_OWNERS:
                if extra not in owners:
                    owners.append(extra)
    else:
        owners = list(FALLBACK_OWNERS_11 if include_extras else FALLBACK_OWNERS_11[:9])

    if len(owners) != len(set(owners)):
        raise ValueError(f"Duplicate owners detected: {owners}")
    if expect_count is not None and len(owners) != expect_count:
        raise ValueError(f"Expected {expect_count} unique owners, got {len(owners)} ({owners})")
    return owners


def build_weighted_repos(
    pre_path: Path | None = None,
    *,
    respect_measured_cap: bool = True,
) -> list[dict[str, Any]]:
    """Build `tools.gha_orchestrator` repo list scaled dynamically to all available owners (11 default)."""
    owners = load_owners_from_pre(pre_path, include_extras=True)
    repos = []
    for owner in owners:
        cap = MEASURED_MAX_PARALLEL.get(owner, 20) if respect_measured_cap else 20
        repos.append(
            {
                "owner": owner,
                "repo": "geo-sweeps",
                "max_parallel": int(cap),
                "weight": round(cap / 20.0, 2),
                "auth": {"mode": "gh_default"},
            }
        )
    return repos


def build_repo_entries(pre_path: Path | None = None, *, max_parallel: int = 20) -> list[dict[str, Any]]:
    """Backwards-compatible alias returning weighted 11-account repo list (or flat cap if max_parallel != 20)."""
    if max_parallel == 20:
        return build_weighted_repos(pre_path, respect_measured_cap=True)
    owners = load_owners_from_pre(pre_path, include_extras=True)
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
