#!/usr/bin/env bash
# Build patched sparrow CLI (commit 6186a79) on a Kaggle worker; output bin/sparrow_target.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
COMMIT=6186a79ecc33ba74a4b559b74eb68910c830e073
cd /kaggle/working
if ! command -v cargo >/dev/null 2>&1 && [ ! -x "$HOME/.cargo/bin/cargo" ]; then
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable >/dev/null
fi
export PATH="$HOME/.cargo/bin:$PATH"
rustc --version
rm -rf sparrow_src && git init -q sparrow_src && cd sparrow_src
git remote add origin https://github.com/JeroenGar/sparrow.git
git fetch -q --depth 1 origin $COMMIT && git checkout -q FETCH_HEAD
python "$HERE/patch_sparrow.py" .
git diff --stat
cargo build -q --release -p sparrow-cli --bin sparrow --features only_final_svg
mkdir -p "$HERE/bin" && cp target/release/sparrow "$HERE/bin/sparrow_target"
git diff > "$HERE/bin/sparrow_target.patch"
sha256sum "$HERE/bin/sparrow_target" "$HERE/bin/sparrow_target.patch"
echo BUILD_OK
