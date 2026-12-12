#!/usr/bin/env bash
# Build sparrow 6186a79 + patch_sparrow.py + patch_knapsack.py on a Kaggle/Linux worker; output ../bin/sparrow_knap.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
STAGE=$(cd "$HERE/.." && pwd)
COMMIT=6186a79ecc33ba74a4b559b74eb68910c830e073
cd /kaggle/working
if ! command -v cargo >/dev/null 2>&1 && [ ! -x "$HOME/.cargo/bin/cargo" ]; then
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable >/dev/null
fi
export PATH="$HOME/.cargo/bin:$PATH"
rustc --version
rm -rf sparrow_knap_src && git init -q sparrow_knap_src && cd sparrow_knap_src
git remote add origin https://github.com/JeroenGar/sparrow.git
git fetch -q --depth 1 origin $COMMIT && git checkout -q FETCH_HEAD
python "$STAGE/patch_sparrow.py" .
python "$HERE/patch_knapsack.py" .
git add -N src/optimizer/knapsack.rs
git diff --stat
cargo build -q --release -p sparrow-cli --bin sparrow --features only_final_svg
mkdir -p "$STAGE/bin" && cp target/release/sparrow "$STAGE/bin/sparrow_knap"
git diff > "$STAGE/bin/sparrow_knap.patch"
sha256sum "$STAGE/bin/sparrow_knap" "$STAGE/bin/sparrow_knap.patch"
echo BUILD_OK
