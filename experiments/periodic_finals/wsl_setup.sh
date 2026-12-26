set -euo pipefail
SRC="$1"
mkdir -p ~/periodic && cd ~/periodic
[ -x ~/.cargo/bin/cargo ] || { curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs -o rustup-init.sh; sh rustup-init.sh -y --profile minimal --no-modify-path 2>&1 | tail -3; }
. ~/.cargo/env
[ -d venv ] || python3.12 -m venv venv
. venv/bin/activate
pip install -q numpy==2.3.5 shapely==2.1.2 psutil==7.2.2 spyrrow==0.10.0 scipy==1.16.3 pytest==9.1.1 "maturin>=1.8,<2.0" ziglang
rustc --version; maturin --version; python -m ziglang version
rm -rf src; git clone -q --depth 1 --branch v0.10.0 https://github.com/PaulDL-RS/spyrrow.git src
git clone -q https://github.com/JeroenGar/sparrow.git src/sparrow-src
git -C src/sparrow-src checkout -q b8ef03312b7a195895f6c5332c6674dd78420ede
python "$SRC/experiments/bigjump_v3/patch_spyrrow_bigjump.py" src src/sparrow-src
