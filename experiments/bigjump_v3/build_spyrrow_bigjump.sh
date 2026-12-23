#!/usr/bin/env bash
# Build patched spyrrow v0.10.0 + sparrow b8ef0331 with p1, p2, pinned_cap, and fixed_box engines.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
WORK="${1:-$ROOT/_spyrrow_bigjump}"

rustc --version
cargo --version

if [ ! -d "$WORK/.git" ]; then
    git clone --quiet --depth 1 --branch v0.10.0 https://github.com/PaulDL-RS/spyrrow.git "$WORK"
    git clone --quiet https://github.com/JeroenGar/sparrow.git "$WORK/sparrow-src"
    git -C "$WORK/sparrow-src" checkout --quiet b8ef03312b7a195895f6c5332c6674dd78420ede
    python "$ROOT/patch_spyrrow_bigjump.py" "$WORK" "$WORK/sparrow-src"
fi

python -m pip install --quiet "maturin>=1.8,<2.0"
cd "$WORK"
rm -rf dist
if ! RUSTC_BOOTSTRAP=1 RUSTFLAGS="-C target-cpu=x86-64-v3" maturin build --release --features simd -o dist; then
    echo "[build_spyrrow_bigjump] SIMD build failed, falling back to non-SIMD"
    maturin build --release -o dist
fi

mkdir -p "$ROOT/patched_bigjump"
python -m pip install --quiet --force-reinstall --no-deps --target "$ROOT/patched_bigjump" dist/*.whl
PYTHONPATH="$ROOT/patched_bigjump" python -c "import spyrrow; spyrrow.set_tuning('eps', 0.005); print('[build_spyrrow_bigjump] ok')"
