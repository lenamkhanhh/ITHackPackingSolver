#!/usr/bin/env bash
# Build spyrrow v0.10.0 for one CPU level. The search is upstream's; besides compiler flags, one patch
# (constructors.patch) lets Python create PlacedItem and StripPackingSolution, to start from an assembled layout.
#   bash build_spyrrow_native.sh [work dir] [out dir]
# Env: SIMD=1|0 (sparrow's `simd` feature, default 1), TARGET_CPU (default x86-64-v3 = AVX2 + FMA)
#      TUNE_CPU (scheduling only, e.g. alderlake), PGO_TRAIN (command that exercises the instrumented build found in
#      $FINALS_SPYRROW_DIR; then the build is repeated with that profile; needs `rustup component add llvm-tools`)
# Needs: git, rustc/cargo >= 1.90, Python with pip (the wheel is built for that Python version).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="${1:-$PWD/_spyrrow}"; OUT="${2:-$PWD/dist}"
mkdir -p "$WORK"; WORK="$(cd "$WORK" && pwd)"
SPYRROW_COMMIT=32a8866e73db28ddf6eb1e55ab4a44ea3c697862   # tag v0.10.0
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
if [ ! -d "$WORK/.git" ]; then
    git clone --quiet --depth 1 --branch v0.10.0 https://github.com/PaulDL-RS/spyrrow.git "$WORK"
    git -C "$WORK" apply --ignore-whitespace "$HERE/constructors.patch"
fi
test "$(git -C "$WORK" rev-parse HEAD)" = "$SPYRROW_COMMIT"
python -m pip install --quiet "maturin>=1.8,<2.0"
FEATURES=pyo3/extension-module
if [ "${SIMD:-1}" = 1 ]; then
    FEATURES="$FEATURES,sparrow/simd"
    export RUSTC_BOOTSTRAP=1            # sparrow's simd feature uses the unstable portable_simd
fi
export CARGO_PROFILE_RELEASE_OPT_LEVEL=3 CARGO_PROFILE_RELEASE_LTO=fat CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1
export CARGO_PROFILE_RELEASE_PANIC=unwind   # pyo3 turns Rust panics into Python exceptions
export RUSTFLAGS="-C target-cpu=${TARGET_CPU:-x86-64-v3}"
cd "$WORK"
if [ -n "${TUNE_CPU:-}" ]; then export RUSTC_BOOTSTRAP=1 RUSTFLAGS="$RUSTFLAGS -Z tune-cpu=$TUNE_CPU"; fi
rustc --version
build() { python -m maturin build --release --locked --features "$FEATURES" -i "$(python -c 'import sys; print(sys.executable)')" -o "$1"; }
if [ -n "${PGO_TRAIN:-}" ]; then
    P="$WORK/pgo"; rm -rf "$P"; mkdir -p "$P/raw"
    if command -v cygpath >/dev/null; then P="$(cygpath -m "$P")"; fi
    PLAIN="$RUSTFLAGS"
    RUSTFLAGS="$PLAIN -C profile-generate=$P/raw" build "$P/wheel"
    python -m pip install --quiet --no-deps --target "$P/inst" "$P"/wheel/*.whl
    FINALS_SPYRROW_DIR="$P/inst" bash -c "$PGO_TRAIN"
    "$(rustc --print sysroot)/lib/rustlib/$(rustc -vV | sed -n 's/^host: //p')/bin/llvm-profdata" merge -o "$P/merged.profdata" "$P/raw"
    export RUSTFLAGS="$PLAIN -C profile-use=$P/merged.profdata"
fi
build "$OUT"
ls -l "$OUT"
