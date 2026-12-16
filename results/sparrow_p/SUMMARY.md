# Sparrow P candidate • 2026-12-16

Only the Sparrow executable changes relative to be1ceda. The benchmark uses seed 42, 3 CPUs, 120 seconds and the original checker with margin audit. P targets glibc 2.17. The other two native binaries still require glibc 2.25.

| Dataset | Binary | Totals by repeat | Mean total | Valid | Wall mean / max (s) |
|---|---|---|---:|---:|---:|
| Thanh100 | G | 1671, 1670 | 1670.5 | 200/200 | 99.030 / 104.912 |
| Thanh100 | M | 1667, 1666 | 1666.5 | 200/200 | 97.957 / 103.833 |
| Thanh100 | P | 1669, 1670 | 1669.5 | 200/200 | 99.101 / 103.515 |
| BTC smoke | M | 567 | 567 | 30/30 | 99.576 / 102.467 |
| BTC smoke | P | 566 | 566 | 30/30 | 99.402 / 103.009 |

P passes validity and the 110 s wall limit. Quality remains uncertain. The paired 95% bootstrap intervals for the total difference all include zero.

| Comparison | Delta | Wins / ties / losses | 95% interval |
|---|---:|---|---|
| Thanh100 P vs G | -1 | 8 / 83 / 9 | [-5.5, 3.5] |
| Thanh100 P vs M | +3 | 15 / 76 / 9 | [-4, 10] |
| BTC smoke P vs M | -1 | 1 / 27 / 2 | [-4, 2] |

Run `python results/sparrow_p/summarize.py` from the repository root. CSVs contain selected fields from Actions logs. Variants ending in 0 and 1 indicate two runs of the same cases in reverse order. Each comparison within a repeat shares a runner. Average repeats within each case before resampling cases 10,000 times with seed 0. The smoke set reuses the 30 portable checks in BTC790. It cannot establish full BTC790 performance.

## Evidence

- [P build](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49695037542)
- [BTC smoke](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49729737242)
- [Thanh100 lenamkhanhh](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49725185611)
- [Thanh100 KenGieth](https://github.com/KenGieth/geo-sweeps/actions/runs/49725383928)
- [Thanh100 lenamkhanh070820072-cloud](https://github.com/lenamkhanh070820072-cloud/geo-sweeps/actions/runs/49725425647)
- [Thanh100 thegayaic-cpu](https://github.com/thegayaic-cpu/geo-sweeps/actions/runs/49725442921)
- [Thanh100 user07080403-lab](https://github.com/user07080403-lab/geo-sweeps/actions/runs/49725473992)
- [Thanh100 wibulord2k7](https://github.com/wibulord2k7/geo-sweeps/actions/runs/49725496148)
