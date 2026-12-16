#!/bin/bash
set -euo pipefail
kind=$1
git clone -q https://github.com/JeroenGar/sparrow sp
git -C sp checkout 6186a79ecc33ba74a4b559b74eb68910c830e073
b=$PWD/solver/parity_i1/bin
cp "$b/Cargo.lock" sp/
git -C sp apply "$b/combined.patch"
python "$b/tune_patch.py" sp
python "$b/parity_c4_patch.py" sp
rustc --version
cargo --version
mkdir -p native
if [[ $kind == P ]]; then
  pip install ziglang==0.13.0
  cargo install cargo-zigbuild --locked
  cargo zigbuild --manifest-path sp/Cargo.toml --release --locked --bin sparrow --features=only_final_svg --target x86_64-unknown-linux-gnu.2.17
  cp sp/target/x86_64-unknown-linux-gnu/release/sparrow native/P
else
  rustup target add x86_64-unknown-linux-musl
  sudo apt-get update -qq && sudo apt-get install -y musl-tools
  python - <<'PY'
from pathlib import Path
p=Path('sp/cli/Cargo.toml')
p.write_text(p.read_text().replace('[dependencies]','[dependencies]\nmimalloc = "=0.1.48"'))
p=Path('sp/cli/src/main.rs')
p.write_text('#[global_allocator]\nstatic GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;\n'+p.read_text())
PY
  cargo build --manifest-path sp/Cargo.toml --release --bin sparrow --features=only_final_svg --target x86_64-unknown-linux-musl
  cp sp/target/x86_64-unknown-linux-musl/release/sparrow native/MM
fi
cp sp/Cargo.lock native/$kind.Cargo.lock
git -C sp diff > native/$kind.patch
sha256sum native/$kind > native/$kind.sha256
{ rustc --version; cargo --version; file native/$kind; readelf -d native/$kind; objdump -T native/$kind || true; } > native/$kind.abi.txt
