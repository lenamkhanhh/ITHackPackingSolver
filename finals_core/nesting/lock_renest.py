"""Manual edit support: lock pieces, re-nest the rest (owner: SA-4). SCAFFOLD STUB: keep names and signatures."""
from __future__ import annotations

from typing import Iterable

from ..schema import DEFAULT_SEP_MM, Instance, Marker


def renest_with_locks(instance: Instance, marker: Marker, locked: Iterable[int], mode: str, *, time_s: float = 10.0,
                      sep_mm: float = DEFAULT_SEP_MM, seed: int = 0, workers: int = 2,
                      custom_piece_angles: dict[str, int] | None = None) -> Marker:
    """Keep marker.placements[i] for i in `locked` exactly (position and angle); re-place every other piece of the
    marker (same sets) as short as possible. Uses spyrrow `pin_first_n` when the patched build is present, else a
    guaranteed-valid polygon fallback. The result passes the strict checker (same marker_id, ratio, spreads)."""
    raise NotImplementedError
