# Part 1 Microbench Summary (M1, M2)

Cases: 40 | Bootstrap: 10,000 resamples, seed 0 (paired by case).

## 1. Cấu hình A, B, C, D

| Cấu hình | Số ca | TB best_len_per_kit (mm) | Tổng flip (excess_n1 ≤ 0) | Trung vị excess_n1 | P90 excess_n1 |
|---|---:|---:|---:|---:|---:|
| A | 40 | 377.3170 | 5 | +1.795% | +6.894% |
| B | 40 | 383.3468 | 1 | +3.698% | +8.854% |
| C | 40 | 385.4190 | 1 | +4.347% | +8.883% |
| D | 40 | 383.0883 | 2 | +3.693% | +8.675% |

## 2. Chênh lệch ghép cặp so với A (X − A)

| So sánh | Số ca | Δ (X − A) mm [CI 95%] | Δ tương đối (X − A)/A [CI 95%] | Đạt ngưỡng (≤ −0.5%, CI < 0) |
|---|---:|---|---|---|
| B − A | 40 | +6.0298 [+4.2108, +7.9975] | +1.504% [+1.116%, +1.893%] | NO |
| C − A | 40 | +8.1021 [+6.0541, +10.3203] | +2.063% [+1.642%, +2.476%] | NO |
| D − A | 40 | +5.7713 [+4.0852, +7.5829] | +1.458% [+1.066%, +1.836%] | NO |

**Cấu hình chọn cho C1:** `B` (no config reached >= 0.5% reduction with 95% CI > 0; fallback to B per spec).
