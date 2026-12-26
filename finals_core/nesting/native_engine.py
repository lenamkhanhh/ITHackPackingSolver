"""Find the team's native spyrrow build (engine/README.md): same algorithm, about 1.9 times the speed of the PyPI wheel.

`native_dir()` returns a folder to put first on sys.path, or None when there is no build for this Python, the processor
lacks AVX2, or the file is not the one listed in SHA256SUMS. The caller then uses the installed PyPI wheel.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile
import zipfile

ENGINE = Path(__file__).resolve().parents[2] / "engine"


def has_avx2() -> bool:
    """The build needs AVX2 and FMA; without them the process would die on an illegal instruction."""
    if platform.machine().lower() not in ("amd64", "x86_64"):
        return False
    if os.name == "nt":
        import ctypes
        return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))      # PF_AVX2_INSTRUCTIONS_AVAILABLE
    try:
        flags = Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").split()
    except OSError:
        return False
    return "avx2" in flags and "fma" in flags


def native_dir(root: Path = ENGINE) -> Path | None:
    tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    system = {"win32": "win_amd64", "linux": "manylinux"}.get(sys.platform)
    wheel = next((w for w in sorted((root / "wheels").glob(f"*-{tag}-*.whl")) if system and system in w.name), None)
    if wheel is None or not has_avx2():
        return None
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    listed = (root / "wheels" / "SHA256SUMS").read_text(encoding="utf-8").split()
    if digest not in listed:
        return None
    target = root / "native" / f"{tag}-{digest[:12]}"
    if not target.is_dir():
        target.parent.mkdir(parents=True, exist_ok=True)
        fresh = Path(tempfile.mkdtemp(dir=target.parent))
        try:
            with zipfile.ZipFile(wheel) as z:
                z.extractall(fresh)
            fresh.rename(target)
        except OSError:                                       # another process was quicker
            shutil.rmtree(fresh, ignore_errors=True)
    return target if target.is_dir() else None
