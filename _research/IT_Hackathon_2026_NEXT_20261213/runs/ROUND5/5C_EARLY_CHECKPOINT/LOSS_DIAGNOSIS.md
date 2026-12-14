# VAL49: checkpoint repair result and remaining losses

Read-only analysis of this authorized VAL's existing rows/metrics and frozen
source. No additional solver, seed, parameter or benchmark run.

## Result

- Smoke previous81-kit loss:82 kits, margin1.017677991mm, wall106.680822s.
- VAL old failure case `lt_bien_nhieu_dinh_043`:82 kits in both independent
  control and stack; stack wall104.123029s. Its actual internal control also82,
  and the final output is byte-identical to the archived control output.
- VAL actual internal control total1243 -> final1243: all49 outputs present,
  valid/margin-certified, and preserved exactly. All49 control calls returned;
  none required recovering an interrupted call's earlier checkpoint this time.
  The interruption scenario is covered by the lightweight regression test.
- Fresh paired control1249 -> stack1243, delta−6; W/T/L2/45/2;
  CI95% kit delta[-22,+4]. BTC29:552 ->551, delta−1, CI[-3,0].
- Valid and margin-certified49/49. Minimum certified gap lower bound1.015868357mm,
  maximum wall105.996213s. Total delta and worst-loss gates fail; no gain claim.
- Optional5C contributes zero kits over actual internal control. This is a
  functional checkpoint repair, not an established performance improvement.

## The two losses against fresh independent control

| Case | Fresh control | Actual internal control | Final | Delta |
|---|---:|---:|---:|---:|
| `lt_xoay_cheo_039` |13|6|6|−7|
| `set_000198` |18|17|17|−1|

Two wins add one kit each, giving total−6. Neither loss discards an available
internal control layout: final equals its archived actual control, checker and
margin pass, the control call returned, and the supervisor did not cut it.

### `lt_xoay_cheo_039`

Internal control accepted k1/k2/k3 blocks with lengths2360.48/2414.27/2461.28mm.
No accepted k4 appears in its metrics. Composition gives6 kits, `grow=[]`,
engine elapsed93.041023s; control checkpoint at93.050084s; final wall99.511629s.

Fresh control accepted k1/k2/k3/k4 blocks with lengths
2360.48/2414.27/2460.68/2507.10mm. Composition gives8 kits, then five successful
grow steps produce9,10,11,12,13. Engine elapsed91.162588s;
final wall91.303771s. Both executions use the same105s internal budget.

Frozen `sblocks.solve` builds blocks before the first observed margin audit,
sets block end at91s, skips a block if its remaining slice is below4s, and only
starts a grow iteration when more than8s remain before its99s deadline.
The internal trajectory's missing accepted k4 and absent grow are directly
visible; these precede checkpoint publication. The rows do not record whether
k4 was skipped for its remaining slice or attempted and rejected, so they do
not establish the exact reason. They also cannot isolate CPU scheduling,
threaded native search or wrapper overhead as the root cause. Calling this
proven harmless noise, or promising equality to an independent run, is unjustified.

### `set_000198`

Internal k3 block length1000.02mm versus fresh998.89mm. Both use block
composition and no grow. Under sheet length6000mm and the existing inter-block
gap, six copies of the internal k3 block already exceed6000mm even before gaps;
the fresh shorter k3 permits18 kits (logged composed extent5998.42mm).
Internal composition returns17, preserved exactly by stack. This is a geometric
fit threshold difference between the two runs, not a checkpoint fallback.

## Decision and limits

The one newly authorized VAL49 was distributed9/8/8/8/8/8 across six existing
Actions accounts. Each pair shares its runner and3CPU affinity, seed42 and
120s total per method, followed by independent rejudge. Runtime was frozen
after smoke. The checker, margin threshold, control configuration and production
default were not changed. No locked input or new reference/BTC audit was used.

Stop after this VAL.5C stays OFF. Do not infer a population win or a deterministic
floor against a separately timed control from these reused49 cases. The present
floor verifies the actual archived internal control layout only.
