"""HiGHS SLP compaction finisher (owner: SA-4). SCAFFOLD STUB: keep the names and signatures."""
from __future__ import annotations

from ..schema import DEFAULT_SEP_MM, Instance, Marker


def compact_marker_slp(instance: Instance, marker: Marker, mode: str, *, time_s: float = 5.0,
                       target_gap: float = DEFAULT_SEP_MM, min_accept_gap: float | None = None) -> Marker:
    """Translation-only (angles fixed) SLP compaction toward x = 0. Returns the shorter marker only if it passes the
    strict checker, otherwise the input marker unchanged."""
    raise NotImplementedError
