"""Guaranteed-valid fallback nester (owner: SA-4). SCAFFOLD STUB: keep the names and signatures."""
from __future__ import annotations

from ..schema import DEFAULT_SEP_MM, Instance
from .spyrrow_engine import NestRequest, NestResult


def shelf_nest(instance: Instance, req: NestRequest) -> NestResult:
    """Pure-Python placement that is always valid (bounding-box shelves / bottom-left fill with shapely checks,
    respecting the orientation mode and custom angles). Used when spyrrow fails or times out."""
    raise NotImplementedError
