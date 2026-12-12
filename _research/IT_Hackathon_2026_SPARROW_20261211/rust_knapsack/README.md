# Native add-a-kit mode for sparrow (`sparrow_knap`)

`sparrow_warm.py` restarts the CLI for every kit count. Each restart re-imports the instance, rebuilds the
collision engine and the GLS tracker, and loses every GLS weight. `sparrow_knap` does the same add-a-kit
search inside one process.

Status: written against the sources and **not compiled yet** (no local Rust toolchain). The Python side
is tested with a fake binary.

## Files

| file | purpose |
|---|---|
| `knapsack.rs` | new module `sparrow::optimizer::knapsack`: env parsing, main loop, kit insertion, atomic JSON writer |
| `patch_knapsack.py` | copies `knapsack.rs` and makes 4 anchored edits to the 6186a79 sources. Run it after `../patch_sparrow.py` |
| `build_knapsack.sh` | Kaggle/Linux build. Output: `../bin/sparrow_knap` and `../bin/sparrow_knap.patch` (full diff) |
| `sparrow_knap.py` | controller with the same CLI as `sparrow_warm.py` (`--input --output --budget --seed --workers`, plus `--start-density`) |
| `test_sparrow_knap.py` | controller tests with a fake binary (7 tests, about 14 s, Windows OK) |

## CLI contract

The CLI is the same `sparrow` binary. Knapsack mode turns on only when `SPARROW_KNAPSACK=1`; without it,
the binary behaves exactly like the `patch_sparrow.py` build.

| env | meaning |
|---|---|
| `SPARROW_KNAPSACK=1` | switch on the mode |
| `SPARROW_TARGET_WIDTH=L` | fixed strip width (required) |
| `SPARROW_KIT_DEMAND="id:qty,..."` | one kit, using external item ids (= piece index in `instance_doc`). Entries with qty 0 are skipped |
| `SPARROW_START_KITS=n0` | kits placed before the first separation (default 1) |

- Time limit: `-e T -c 0`. The loop runs for `T + 0` seconds (Ctrl-C also stops it).
- Input: the input JSON is `instance_doc(data, N_max)`, where demand = `N_max * quantity`.
- Warm start: an optional `solution` in the input JSON is used as a partial warm start.
- Output: every time a new kit count becomes feasible, `output/best_kits.json` is written (temp file plus
  `rename`). The fields are `{kits, n_items, elapsed_sec, strip_width, solution}`, and `solution` has the
  usual `ExtSPSolution` shape (`layout.placed_items[].item_id/transformation`). This means
  `sparrow_warm.placements_from_doc` works on it unchanged.
- No `final_*.json` or SVG is written in this mode.

## Algorithm (`knapsack_optimize`)

1. `SPProblem::new(instance with N_max kits)`. Restore the warm start if one is given. Set the strip
   width to L.
2. Insert kits until `n0` are complete.
3. Loop until the terminator fires:
   - Run `sep.separate()` at width L. This is the unchanged GLS separator: workers, strikes, weights.
   - **If feasible (loss 0):**
     - Write `best_kits.json`.
     - Clear the infeasible pool.
     - Stop if `kits == N_max`.
     - Otherwise, insert one more kit into the *current* layout.
   - **If not feasible:**
     - Add the result to the infeasible pool.
     - Pick a pool entry with the half-normal draw used by exploration.
     - Run `rollback(.., None)` and then `disrupt_solution`. This is the same recovery as
       `exploration_phase`.

### Kit insertion (`insert_kit`)

- **Which items:** the missing count per item is `(kits+1)*q - placed`. This also absorbs partial
  extras that come from a warm start. Items go in largest-first (convex-hull area × diameter, the same
  order as the LBF constructor).
- **Placement:** for each item, run `search_placement` with `LBFEvaluator` and `LBF_SAMPLE_CONFIG`
  (the constructor's search).
  - If a `Clear` pose exists, the item goes there with no overlap.
  - Otherwise it is placed at a random container pose, which overlaps.
- **Rebuild the tracker:** `CollisionTracker::new_keeping_weights(layout, &old)` builds the tracker
  for the larger layout and copies the GLS weights of every pair and container entry whose keys
  existed before. New items start at weight 1.0.
- **Least-overlap move:** each new item that still collides runs `search_placement` with
  `SeparationEvaluator`, `ref_pk = Some(pk)` and the separator's `sample_config`. That is a focussed
  search plus a container search plus coordinate descent, exactly one separator move. The item then
  moves via `Separator::move_item`.
- **Workers:** nothing is needed. `move_items_multi` reloads every worker from the master solution
  and tracker at every iteration.

## How items are added: API facts (jagua-rs 2.0.0, sparrow 6186a79)

The task said jagua-rs 1.0.0, but sparrow 6186a79's `Cargo.toml` pins `jagua-rs = "=2.0.0"`. I read tag
`v2.0.0` of JeroenGar/jagua-rs; line numbers below are from that tag.

**Chosen: import demand for N_max kits once and place only a subset.** The API supports partial layouts
directly, so the instance never has to be rebuilt.

- `probs/spp/entities/problem.rs`
  - L21-32 `SPProblem::new` starts with `item_demand_qtys = instance qty` and an empty layout.
  - L72-77 `place_item` / L127-130 decrement the remaining demand and panic only when it is exhausted.
  - L105-125 `restore` recomputes the remaining demand from whatever items the snapshot contains.
  - So any subset is a legal state. `save`, `restore`, `export` and `density` work on it, and the
    LBF constructor itself grows the layout from empty (sparrow `src/optimizer/lbf.rs` L55-80).
- `probs/spp/io/import.rs`
  - L84-106 `import_solution` only rejects *over*-placement (L92-96), so a partial warm start imports.
  - L37-50 `import_instance` drops demand-0 items and re-indexes, so external id lookup goes through
    `SPInstance::item_idx` (`instance.rs` L232-237). Keep every kit item's demand > 0.
- `io/export.rs` L8-30 exports `item_id = external_id` plus the external transformation. These are the
  same fields the Python side already parses.
- `entities/layout.rs` L75-93 `Layout::restore` needs the same container `base_cde`. A new container
  appears only on a width change, and `SPProblem::restore` falls back to `from_snapshot`
  (problem.rs L107-109). The width stays at L, so worker restores stay on the fast path.

**Rejected: rebuild the problem with higher demand.** `SPInstance`/`SPProblem` fields are `pub(crate)`,
so a rebuild means `SPProblem::new(new instance)` plus re-placing every item. That gives a new CDE, new
`PItemKey`s and a weight remap by key, which is more work and more risk for no gain.

**Consequence: bypass `exploration_phase`.** `strip_width_lower_bound` (sparrow `src/optimizer/mod.rs`
L86-115) uses the whole instance demand. With N_max kits imported it exceeds L, and `exploration_phase`
would stop at once (`explore.rs` L52). So the knapsack loop calls `Separator::separate` directly at fixed
width L and does not use the bound.

**Other sparrow facts used:**

- `separator.rs`
  - L71-156 `separate` returns `(best sol, CT snapshot)`. On success, the master is left at the
    feasible state.
  - L159-191 workers `load` the master state each iteration (L166).
  - L193-207 `rollback(.., None)` rebuilds the tracker, which loses the weights (exploration does the
    same).
  - L236-275 `change_strip_width` also rebuilds the tracker (L262). This is one reason to keep the
    width fixed.
- `sep_evaluator.rs` L23-45 `SeparationEvaluator::new` needs the item to be *placed* already (it looks
  up its hazard key). That is why new items are dropped first and then moved.
- `sample/search.rs` L20 `search_placement` with `ref_pk = None` uses only container samples. With
  `Some(pk)` it also samples around the current pose.
- `quantify/tracker.rs` L25-46 `CollisionTracker::new` sets every weight to 1.0. L86-96
  `restore_but_keep_weights` assumes the same item set, so it cannot be used across an insertion. Hence
  the new `new_keeping_weights`.
- `explore.rs` L102 `disrupt_solution` was private. The patch makes it `pub(crate)` and does not change
  its body.

## Python controller (`sparrow_knap.py`)

1. Compute `pipeline.baseline` → incumbent, and `area_upper_bound` → `N_max`. Then
   `n0 = floor(start_density * L * W / kit_area)`, clamped to `[1, N_max]` (default 0.55; kits that fit
   without overlap are cheap, so a low start is cheap).
2. Write `input.json = sparrow_warm.instance_doc(data, N_max)` and delete any stale `best_kits.json`.
   Launch the binary once with `-e floor(budget - RESERVE - elapsed - 1) -c 0`. Stdout and stderr go to
   `knap.log`.
3. Poll every 0.25 s on `(mtime, size)`:
   - Partial or garbled JSON is retried on the next poll.
   - Layouts with `kits <= incumbent` are skipped without running the checker.
   - Any other layout goes through `placements_from_doc → crop_layout → judge`. It replaces the
     incumbent only if valid and strictly better.
   - Exceptions are recorded and never cost the incumbent.
4. At `budget - RESERVE` (RESERVE = 10) the process is killed. One last poll runs, then the final
   incumbent goes through the checker again and is written with metrics (`events` list, `returncode`).

Tests (`test_sparrow_knap.py`, fake binary): env/args contract, best valid layout taken, an invalid
(overlapping) layout rejected, a half-written file retried, a hanging binary killed on time, stale
output ignored, and a missing binary falling back to baseline.

```
D:/Code/Code/AIO/Code/ZaloAIC/_research/IT_Hackathon_2026_E2E_20261210/.venv/Scripts/python.exe -m pytest -q test_sparrow_knap.py
```

## Compile checklist (Kaggle)

Run `bash rust_knapsack/build_knapsack.sh`. The patch script was dry-run against the 6186a79 files, and
all anchors match after `patch_sparrow.py`. If it fails, check these first:

1. **rand 0.10 trait names.** `rng.next_u64()` needs `rand::Rng`, as `optimizer/mod.rs` uses it. The
   samplers take `&mut impl Rng`. If `next_u64` is not found, import `rand::RngCore` / `rand::RngExt`,
   the way `separator.rs` does.
2. **Borrow splits in `insert_kit`.** `sep.prob.layout()` (shared) is used together with
   `&mut sep.rng` and `&sep.ct`. These are disjoint fields through `&mut Separator`, which should be
   accepted. If not, copy `sep.config.sample_config` out first, or `std::mem::take` the rng.
3. **`Rect` passed twice.** `layout.container().outer_cd().bbox()` is called twice instead of being
   copied. `Rect` is `Copy` in v2.0.0 (`geometry/primitives/rect.rs` L14), so either form works.
4. **`Normal` type.** `Normal::new(0.0, f32)` gives `Normal<f32>`, and the sample is annotated `f32`.
5. **CLI branch.** The CLI branch uses `Terminator` with a block-local `use`. It moves `instance`/`rng`
   and returns, so the later `optimize` path is unaffected. `CtrlCTerminator::new` is still called only
   once per process.
6. **Line endings.** `patch_knapsack.py` reads and writes bytes (LF kept). `patch_sparrow.py` uses
   `write_text`, which only matters on Windows.

## Smoke test after build

```
SPARROW_KNAP_EXE=bin/sparrow_knap python rust_knapsack/sparrow_knap.py --input <case>.json --output /tmp/k/out.json --budget 60
```

Check these in `work_knap/output/log.txt`:

- `[KNAP] start: n0 kits`
- `[KNAP] feasible with k kits` repeated with growing k
- `inserted kit -> ... x/y items placed without overlap`

Also compare the `events` in metrics against `sparrow_warm.py` on the same seed and budget.

## Risks and open points

- **Kit insertion cost.** `LBF_SAMPLE_CONFIG` (1000 samples + CD) runs per new item, plus one separator
  search for each colliding item. With about 100 items per kit and about 1400 placed, expect well under
  a second, but this is not measured. If it shows in the logs, lower `n_container_samples` in
  `insert_kit`.
- **Tracker rebuild per kit.** `new_keeping_weights` rebuilds a full tracker (O(n²) pair matrix plus n
  collision queries) once per kit. That is about 1M entries at n = 1400, so fine. Rollback and
  disruption still reset weights, as exploration already does.
- **No back-off.** If kit k+1 never separates, the process keeps disrupting until the deadline. The
  best k-kit layout is already on disk, so nothing is lost, but there is no "drop the new kit and
  re-insert it elsewhere" restart yet.
- **Memory.** The pool holds `SPSolution`s (no tracker snapshots) and is cleared on every success.
  Under long failure streaks it grows without bound, the same as exploration.
- **Separation gap.** `min_item_separation = SAFE_GAP` (1.001) comes from `instance_doc`. The Python
  checker stays the final judge, so a float edge case shows up as a rejected event, not a bad output.
- **Width check.** The loop never checks the strip width against L. The width *is* L for the whole
  run, so every feasible layout fits L by construction.
