"""Responsible-AI transparency metadata and third-party licenses (owner: SA-5). SCAFFOLD STUB."""
from __future__ import annotations

from typing import Any


def build_transparency(*, engine: dict[str, Any] | None = None, profile: str | None = None,
                       strategies: list[str] | None = None) -> dict[str, Any]:
    """What is automatic vs. deterministic, which data is used (only the uploaded JSON, no personal data), and the
    third-party components with versions and licenses."""
    raise NotImplementedError


def third_party_licenses() -> list[dict[str, str]]:
    raise NotImplementedError
