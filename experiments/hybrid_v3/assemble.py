"""Assemble a runnable HYBRID V3 tree from the byte-frozen V1 package plus the V3 sources.

    python experiments/hybrid_v3/assemble.py <dest>

V1's compare.py rewrote solver files at run time (entry patch, pace kernel). V3 does the same
transformations once here, so the solver never writes into its own folder while it runs:

* solver/parity_i1/parity_i1.py       polygon entry = frozen/inject.patch(base) with C3 max_excess 0.04
* solver/parity_i1/parity_i1_disk.py  circle entry  = base + n+1 warm file, C3 max_excess 0.04
* solver/parity_i1/analytic.py        = frozen/pace_kernel.py

Everything else is copied byte for byte. assembled.json records the SHA-256 of every file.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = HERE.parent / "hybrid_v1" / "frozen"
SRC = HERE / "src"

MARK = '    return best, meta\n\n\ndef solve('
DISK_HOOK = """    if out_p is not None and locals().get('n_n1')==best_n+1 and locals().get('p_n1'):
        out_p.with_suffix('.warm').write_text(json.dumps(p_n1,default=float))
"""
C3_OLD = b'parity.should_run_c3(len_n1, float(data["L"]))'
C3_NEW = b'parity.should_run_c3(len_n1, float(data["L"]), max_excess=0.04)'


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def generated(frozen: Path = FROZEN) -> dict[str, bytes]:
    base = (frozen / "solver/parity_i1/parity_i1.py").read_bytes()
    sys.path.insert(0, str(frozen))
    try:
        inject = _load("v1_inject", frozen / "inject.py")
        poly = inject.patch(base)
    finally:
        sys.path.remove(str(frozen))
    disk = base.decode("utf-8-sig")
    assert disk.count(MARK) == 1
    disk = disk.replace(MARK, DISK_HOOK + MARK).encode()
    assert poly.count(C3_OLD) == 1 and disk.count(C3_OLD) == 1
    return {
        "solver/parity_i1/parity_i1.py": poly.replace(C3_OLD, C3_NEW),
        "solver/parity_i1/parity_i1_disk.py": disk.replace(C3_OLD, C3_NEW),
        "solver/parity_i1/analytic.py": (frozen / "pace_kernel.py").read_bytes(),
    }


def assemble(dest: Path, frozen: Path = FROZEN, src: Path = SRC, skip_binaries: bool = False) -> dict[str, str]:
    dest = Path(dest)
    hashes = json.loads((frozen / "hashes.json").read_bytes())
    files: dict[str, bytes] = {}
    for name in hashes:
        if skip_binaries and name.endswith(".whl"):
            continue
        files[name] = (frozen / name).read_bytes()
    files.update(generated(frozen))
    for p in sorted(src.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            files[p.relative_to(src).as_posix()] = p.read_bytes()
    record = {}
    for name, raw in sorted(files.items()):
        out = dest / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(raw)
        record[name] = hashlib.sha256(raw).hexdigest()
    (dest / "assembled.json").write_text(json.dumps(record, indent=1, sort_keys=True))
    for f in (dest / "solver").rglob("*"):
        if f.is_file() and f.parent.name == "bin" and f.suffix == "":
            f.chmod(0o755)
    return record


if __name__ == "__main__":
    rec = assemble(Path(sys.argv[1]))
    print(f"assembled {len(rec)} files into {sys.argv[1]}")
