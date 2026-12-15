#!/bin/bash
set -euo pipefail
chmod +x native/* solver/parity_i1/bin/sparrow_i1 solver/PS_WARM/bin/*
sha256sum -c <<'EOF'
f7cfebb1668366abbaf4b2650261445e07d7ca65adefe37a899375e9101688d7  native/sparrow_i1
f92b744b7a6ca4dd0574fc410ff025d911ba0e7c68003b36205709f34b33e0f4  native/rebuilt_irregular
cbdde1da43b46bec5591a72a09fda885ae1695722fe63c19190b5367861b8f5c  native/warm_runner
EOF
for f in solver/parity_i1/bin/sparrow_i1 solver/PS_WARM/bin/* native/*; do
  sha256sum "$f"
  file "$f"
  readelf -d "$f" | grep NEEDED || true
  for lib in GLIBC GLIBCXX CXXABI; do
    objdump -T "$f" | grep 'UND' | grep -oE "${lib}_[0-9.]+" | sort -Vu | tail -1 || true
  done
done | tee abi.txt
image=ubuntu:24.04
if [[ $1 == *:* ]]; then image="$1"; fi
cp "$(command -v uv)" ./uv
docker run --rm -v "$PWD:/w" -w /w -e ENTRY="$1" -e GITHUB_RUN_ID -e GITHUB_REPOSITORY "$image" bash -ec '
  ./uv python install 3.12
  ./uv venv --python 3.12
  ./uv pip install -r requirements.lock.txt
  ./uv pip check
  .venv/bin/python -u probe.py'
