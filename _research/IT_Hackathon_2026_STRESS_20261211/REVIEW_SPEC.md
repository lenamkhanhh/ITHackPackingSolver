# Predeclared synthetic stress suite

> Historical v1 specification. Final corpus/results use [v2](./v2/DATA_PLAN.json). A late statement audit found the missing six-decimal INPUT gate; all 12 affected v1 runs are quarantined and rerun after correction. Nine inputs are byte-identical. The v2 rotated L has a 0.001mm inset and area slightly below 7,000,000 mm² but still above half the sheet; optimum remains one. Checker/algorithms unchanged. See [README](./README.md) and [QUARANTINE](./QUARANTINE.json).

Separate synthetic inputs, never modifications or additions to the original
1,000-file train score. Every sheet is 6000 x 1500 mm. Only current and the
frozen GEOM operator are benchmarked, roots 42 and 314159, hard 120s, same
three logical CPUs. All methods/seeds of an input stay on one worker. Planned
12 inputs x 2 roots x 2 methods = 48 runs; no quality-based data selection.

Five analytic cases:

1. `gap_exact`: two 2999.5 x 1500 rectangles per kit, 1mm gap: n*=1.
   Constructed placement and area upper bound floor(9000000/8998500)=1.
2. `gap_impossible`: two 3000 x 1500 rectangles per kit: n*=0. Both require
   the entire sheet area; positive clearance makes this impossible. Full-height
   rectangles cannot exploit a non-axis rotation within the sheet width.
3. `circle_boundary`: radius 750, quantity 1: n*=3. Every center must have
   y=750. Four centers require x span 3*1501=4503 > available 4500.
4. `circle_oversize`: radius 751: n*=0 because diameter 1502 > sheet width.
5. `rotated_chiral`: a chiral concave 6000 x 1500 L polygon in a 37-degree
   local coordinate frame. Its 7,000,000 mm2 area bounds n<=1; inverse-rotation
   witness establishes n=1. Never mirror it.

Seven quality/resource cases, with feasible witnesses and no claimed optimum:
mixed circles/polygons; 128-vertex star; 256-vertex star; concave pieces;
long thin pieces; skewed demand; 30 types and exactly 40 pieces per kit.
Witnesses are for review only, never supplied to either solver.

Review must precede benchmarking: independent structural/area checks, known
rigid transforms and exhaustive all-pairs polygon/circle distances; original
checker in both indexed/exhaustive modes; empty outputs; deliberately wrong
boundary/gap/mirror/scale/vertices/kit/schema outputs and malformed inputs.
Each invalid example declares an expected error category and a concrete
violated constraint. No checker or baseline fixes inside this experiment.

The reviewer is internal and programmatic, not BTC certification. Shared GEOS
geometry routines limit oracle independence. Analytic proofs and transform
witnesses provide separate evidence; optimum labels remain null elsewhere.
