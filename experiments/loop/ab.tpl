name: ablation
on: { push: { branches: ["abl-*"] } }
permissions: { contents: read }
jobs:
  run:
    runs-on: ubuntu-24.04
    timeout-minutes: 40
    strategy:
      fail-fast: false
      max-parallel: 20
      matrix:
        mode: [MODES]
        seed: [SEEDS]
        case: [CASES]
    steps:
      - uses: actions/checkout@v4
        with: { persist-credentials: false }
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -q -r requirements.lock.txt
      - run: PYTHONPATH=. python ab.py ${{ matrix.case }} ${{ matrix.mode }} ${{ matrix.seed }} 'ARMS' SECS
      - run: rm -f out/*.sol.json
      - uses: actions/upload-artifact@v4
        if: always()
        with: { name: "r-${{ matrix.case }}-${{ matrix.mode }}-${{ matrix.seed }}", path: out, retention-days: 14 }
