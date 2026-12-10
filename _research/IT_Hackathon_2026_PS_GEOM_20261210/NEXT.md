# Hypotheses after this pilot

These are engineering hypotheses, not measured improvements or novelty claims.
Do not retune the frozen pilot while it runs. Keep current as the release
default unless a broader paired confirmation supports replacing it.

## Native repair that uses the geometric proposal

This pilot samples an insertion pose to choose what to remove, then discards
that pose. Native search fills the missing items itself. A next candidate can
inject the proposed new placement into the initial layout with correct target
type counts and let separation repair it. This must be validated independently
before benchmarking, especially out-of-bounds/overlap and kit completeness.

The pinned upstream `src/irregular/local_search.hpp`, lines 209–240, explicitly
describes warm starts that can be infeasible and are repaired. That supports
investigating initial-layout injection; it does not prove any proposed adapter
or score improvement. Source is archived in the DEEP stage at `b8653b9…`.

## Localize movement instead of warming the whole layout

The retained items in this pilot remain movable. Investigate fixed items or a
movement penalty outside the destroyed neighborhood, then release constraints
if local repair stalls. The archived `local_search.cpp` recognizes fixed items
when converting layouts, but the complete builder/quantity semantics must be
checked and qualified before claiming a usable fixed-item LNS integration.
Keep a separate binary/build hash for such an engine change; never replace
the baseline binary silently.

## Improve throughput with measurements

The pinned direct-trigonometry separator defaults to three workers
(`separator.hpp`, lines 81–88): each worker explores an item-move order, then
the best layout is retained. That is CPU code, not a CUDA implementation.
Two independent VMs can process two case blocks concurrently. Splitting one
four-CPU VM into two three-worker solver jobs would oversubscribe the VM and
invalidate the current resource comparison.

Measure 1/2/3 native workers and move counts on a separate performance study;
report quality and runtime together before adopting a lower-worker throughput
setting. Cache reusable native geometry between target attempts if profiling
shows significant setup cost. GPU only becomes relevant after designing a
batched placement/scoring workload or a learned policy; merely selecting T4
does not accelerate the current C++ algorithm.

## Keep learning separate from evidence generation

No ML/DL/RL is trained by this pilot. Start with better geometric operators,
record native loss/improvement/time per attempt, then consider a small selector
trained only on development outcomes. Confirm on untouched input families and
keep all seeds of a file in the same split. Prior PS_NEXT replay was negative;
it is not a reason to add a neural model before operators provide useful
diversity. No optimum labels are present in the original train inputs.

Before a larger study, add separately labeled QA fixtures for circles,
97–256-vertex shapes and tight boundary/gap cases. Do not mix these generated
fixtures into the original-data confirmation score or treat them as sampled
contest hidden tests.
