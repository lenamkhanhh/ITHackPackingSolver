#!/bin/bash
set -euo pipefail
mkdir -p native
if [[ $1 == rust ]]; then
  rustup target add x86_64-unknown-linux-musl
  sudo apt-get update -qq
  sudo apt-get install -y musl-tools
  git clone -q https://github.com/JeroenGar/sparrow sp
  git -C sp checkout 6186a79ecc33ba74a4b559b74eb68910c830e073
  b=$PWD/solver/parity_i1/bin
  cp "$b/Cargo.lock" sp/
  git -C sp apply "$b/combined.patch"
  python "$b/tune_patch.py" sp
  python "$b/parity_c4_patch.py" sp
  cargo build --manifest-path sp/Cargo.toml --locked --release --bin sparrow --features=only_final_svg --target x86_64-unknown-linux-musl
  cp sp/target/x86_64-unknown-linux-musl/release/sparrow native/sparrow_i1
  ! readelf -d native/sparrow_i1 | grep NEEDED
else
  git init -q upstream
  git -C upstream sparse-checkout set src include extern
  git -C upstream fetch -q --depth=1 --filter=blob:none https://github.com/fontanf/packingsolver.git b8653b9db56aaf2193118f9ca7dedf0b52f0399c
  git -C upstream checkout -q FETCH_HEAD
  docker run --rm -v "$PWD:/w" -w /w quay.io/pypa/manylinux_2_28_x86_64 bash -ec '
    export PATH=/opt/python/cp312-cp312/bin:$PATH
    pip install -q cmake==3.31.10 ninja
    g++ --version
    cmake -S upstream -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DPACKINGSOLVER_BUILD_TEST=OFF -DBUILD_TESTING=OFF -DPACKINGSOLVER_USE_CLP=OFF -DPACKINGSOLVER_USE_HIGHS=ON -DCMAKE_PROJECT_PackingSolver_INCLUDE=/w/warm_target.cmake -DCMAKE_EXE_LINKER_FLAGS="-static-libstdc++ -static-libgcc"
    cmake --build build --target PackingSolver_warm_runner PackingSolver_irregular_main -j 3
    cp build/bin/PackingSolver_warm_runner native/warm_runner
    cp build/src/irregular/packingsolver_irregular native/rebuilt_irregular'
fi
sha256sum native/*
file native/*
