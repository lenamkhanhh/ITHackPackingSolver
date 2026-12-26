set -euo pipefail
cd ~/periodic; . ~/.cargo/env; . venv/bin/activate
mkdir -p bin
printf '#!/bin/sh\nexec %s -m ziglang cc "$@"\n' "$HOME/periodic/venv/bin/python" > bin/zcc; chmod +x bin/zcc
cd src
export CARGO_BUILD_JOBS=4 RUSTC_BOOTSTRAP=1 CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=$HOME/periodic/bin/zcc CC=$HOME/periodic/bin/zcc
export RUSTFLAGS="-C target-cpu=x86-64-v3"
rm -rf dist
maturin build --release --features simd -o dist 2>&1 | tail -30
ls dist
cd ~/periodic; rm -rf patched; pip install -q --no-deps --target patched src/dist/*.whl
