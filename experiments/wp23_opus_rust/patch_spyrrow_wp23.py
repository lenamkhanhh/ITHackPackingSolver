"""Patch spyrrow v0.10.0 + sparrow b8ef0331 for wp23 (Round 3, Spearhead 1).

ONE opt-in engine on top of the Big-Jump patch (base BOLT tuning + p1 + p2 + pinned_cap + fixed_box):

  `cc_mode > 0` (+ optional `cc_*` knobs): warm-start continuous-angle compactor
  (`sparrow::optimizer::continuous_compact`, source `continuous_compact.rs` next to this file),
  plus the module constant `spyrrow.__wp23_cc__ = True` so callers can detect the build.

`experiments/bigjump_v3/patch_spyrrow_bigjump.py` calls `apply_cc` itself when it finds this file and
`continuous_compact.rs` (next to it in a flat GHA payload, or in experiments/wp23_opus_rust), so the usual
`build_spyrrow_bigjump.sh` builds it; running this script directly does the same.

Without a `cc_mode` override every solve takes exactly the Big-Jump code path, so all existing
variants behave as before. If `WP23_CC_STATS` is set, each compactor call appends one JSON line of
counters to that file (probe use only).

Usage:
    python patch_spyrrow_wp23.py <spyrrow_dir> <sparrow_dir>
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import shutil
import sys

THIS_DIR = Path(__file__).resolve().parent
CC_RS = THIS_DIR / "continuous_compact.rs"
BJ_PATCH = (
    THIS_DIR / "patch_spyrrow_bigjump.py"
    if (THIS_DIR / "patch_spyrrow_bigjump.py").is_file()
    else THIS_DIR.parent / "bigjump_v3" / "patch_spyrrow_bigjump.py"
)

CC_OVERRIDE_KEYS = (
    "cc_mode",
    "cc_cuts",
    "cc_cands",
    "cc_topk",
    "cc_step0",
    "cc_step_min",
    "cc_step_max",
    "cc_grow",
    "cc_decay",
    "cc_local_n",
    "cc_t_fine",
    "cc_t_coarse",
    "cc_rot_cap",
    "cc_cont_n",
)

CC_LIB_HOOK = """
        let cc_mode: f32 = overrides
            .as_ref()
            .and_then(|m| m.get("cc_mode"))
            .copied()
            .unwrap_or(0.0);
        if cc_mode >= 0.5 {
            let ext_sol = ext_initial_solution.ok_or_else(|| {
                PyValueError::new_err("cc_mode > 0 requires initial_solution")
            })?;
            let ext_instance = self.to_ext_instance(py, config.min_items_separation)?;
            let importer = Importer::new(
                rs_config.cde_config,
                rs_config.poly_simpl_tolerance,
                rs_config.narrow_concavity_cutoff_ratio,
            );
            let instance = jagua_rs::probs::spp::io::import_instance(&importer, &ext_instance)
                .map_err(|e| PyValueError::new_err(format!("Invalid StripPackingInstance: {e:#}")))?;
            let mut counts = vec![0u64; self.items.len()];
            for pi in &ext_sol.layout.placed_items {
                counts[pi.item_id as usize] += 1;
            }
            for (item, count) in self.items.iter().zip(&counts) {
                if *count != item.demand.get() {
                    return Err(PyValueError::new_err(format!(
                        "Invalid initial_solution: item '{}' placed {} time(s), demand {}",
                        item.id, count, item.demand
                    )));
                }
            }
            let init_sol = jagua_rs::probs::spp::io::import_solution(&instance, &ext_sol)
                .map_err(|e| PyValueError::new_err(format!("Invalid cc initial_solution: {e:#}")))?;
            {
                let mut p = SPProblem::new(instance.clone())
                    .map_err(|e| PyValueError::new_err(format!("Invalid StripPackingInstance: {e:#}")))?;
                p.restore(&init_sol);
                let loss = CollisionTracker::new(p.layout()).get_total_loss();
                if loss > 0.0 {
                    return Err(PyValueError::new_err(format!(
                        "Invalid initial_solution: it is not feasible for this instance and configuration (collision loss {loss})"
                    )));
                }
            }
            let cc_mode_u = cc_mode.round() as u32;
            let mut cc_cfg = sparrow::optimizer::continuous_compact::CCConfig::from_mode(cc_mode_u);
            if let Some(m) = overrides.as_ref() {
                cc_cfg.apply_overrides(m);
            }
            let evals = Arc::new(AtomicU64::new(0));
            let mut terminator = terminator::PythonTerminator::default();
            terminator.eval_budget = config.max_evaluations.map(|budget| {
                terminator::EvalBudget::new(
                    evals.clone(),
                    split_budget(budget.get(), config.exploration_time, config.compression_time),
                )
            });
            let mut listener = SolListener {
                progress: progress.map(|pq| ProgressListener {
                    queue: pq.inner,
                    events: pq.detailed.then_some(pq.events),
                    item_ids: self.items.iter().map(|i| i.id.clone()).collect(),
                }),
                evals,
            };
            let total_time = rs_config.expl_cfg.time_limit + rs_config.cmpr_cfg.time_limit;
            let sep_cfg = rs_config.cmpr_cfg.separator_config;

            return py.detach(move || {
                let (solution, cc_stats) = sparrow::optimizer::continuous_compact::optimize_continuous_compact(
                    instance,
                    init_sol,
                    cc_cfg,
                    rng,
                    &mut listener,
                    &mut terminator,
                    sep_cfg,
                    total_time,
                )
                .map_err(|e| PyRuntimeError::new_err(format!("{e:#}")))?;
                if let Ok(path) = std::env::var("WP23_CC_STATS") {
                    if !path.is_empty() {
                        use std::io::Write;
                        if let Ok(mut fh) = std::fs::OpenOptions::new().create(true).append(true).open(&path) {
                            let _ = writeln!(fh, "{}", cc_stats.to_json(cc_mode_u));
                        }
                    }
                }
                let exported = jagua_rs::probs::spp::io::export(&solution, *EPOCH);
                let placed_items: Vec<PlacedItemPy> = exported
                    .layout
                    .placed_items
                    .into_iter()
                    .map(|jpi| PlacedItemPy {
                        id: self.items[jpi.item_id as usize].id.clone(),
                        rotation: jpi.transformation.rotation,
                        translation: jpi.transformation.translation,
                        reflected: jpi.transformation.reflected,
                    })
                    .collect();

                Ok(StripPackingSolutionPy {
                    width: exported.strip_width,
                    density: exported.density,
                    placed_items,
                })
            });
        }
        let periodic_val = overrides"""


def replace_once(text: str, old: str, new: str) -> str:
    cnt = text.count(old)
    if cnt != 1:
        raise SystemExit(f"Expected 1 occurrence of {old[:70]!r}, found {cnt}")
    return text.replace(old, new)


MARKER_ANCHOR = '    const __version__: &str = env!("CARGO_PKG_VERSION");\n'
MARKER_RS = (
    MARKER_ANCHOR
    + "\n    /// wp23: this build has the `cc_mode` warm-start compactor.\n"
    + "    #[pymodule_export]\n"
    + "    #[allow(non_upper_case_globals)]\n"
    + "    const __wp23_cc__: bool = true;\n"
)


def is_applied(sparrow_root: Path) -> bool:
    omod = sparrow_root / "src" / "optimizer" / "mod.rs"
    return omod.is_file() and "pub mod continuous_compact;" in omod.read_text(encoding="utf-8")


def apply_cc(spyrrow_root: Path, sparrow_root: Path, cc_rs: Path | None = None) -> None:
    """Add the compactor on top of an already Big-Jump-patched tree (called by patch_spyrrow_bigjump.py)."""
    cc_rs = Path(cc_rs) if cc_rs is not None else CC_RS
    if not cc_rs.is_file():
        raise SystemExit(f"Missing {cc_rs}")
    omod = sparrow_root / "src" / "optimizer" / "mod.rs"
    omod.write_text(
        replace_once(omod.read_text(encoding="utf-8"), "pub mod fixed_box;", "pub mod fixed_box;\npub mod continuous_compact;"),
        encoding="utf-8",
    )
    shutil.copyfile(cc_rs, sparrow_root / "src" / "optimizer" / "continuous_compact.rs")

    lib_rs = spyrrow_root / "src" / "lib.rs"
    ltext = lib_rs.read_text(encoding="utf-8")
    keys = " | ".join(f'"{k}"' for k in CC_OVERRIDE_KEYS)
    ltext = replace_once(ltext, '                    "periodic" => {}\n', f'                    "periodic" => {{}}\n                    {keys} => {{}}\n')
    ltext = replace_once(ltext, "\n        let periodic_val = overrides", CC_LIB_HOOK)
    ltext = replace_once(ltext, MARKER_ANCHOR, MARKER_RS)
    lib_rs.write_text(ltext, encoding="utf-8")
    print("[patch_spyrrow_wp23] continuous_compact (cc_mode, __wp23_cc__) applied")


def main(spyrrow_root: Path, sparrow_root: Path) -> None:
    """Big-Jump patch (which adds the compactor itself when it finds these files) + compactor if still missing."""
    spec = importlib.util.spec_from_file_location("bj_patch_spyrrow", BJ_PATCH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    mod.main(spyrrow_root, sparrow_root)
    if not is_applied(sparrow_root):
        apply_cc(spyrrow_root, sparrow_root)
    print("[patch_spyrrow_wp23] Big-Jump patch + continuous_compact ready")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python patch_spyrrow_wp23.py <spyrrow_dir> <sparrow_dir>")
    main(Path(sys.argv[1]), Path(sys.argv[2]))
