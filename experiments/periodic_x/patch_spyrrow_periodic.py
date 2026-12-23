"""Patch spyrrow v0.10.0 + sparrow b8ef0331 with existing BOLT tuning AND exact 3-Copy Periodic-X.

Usage:
    python patch_spyrrow_periodic.py <spyrrow_dir> <sparrow_dir>
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys

THIS_DIR = Path(__file__).resolve().parent
BASE_PATCH = (
    THIS_DIR / "patch_spyrrow.py"
    if (THIS_DIR / "patch_spyrrow.py").is_file()
    else THIS_DIR.parent / "hybrid_v1" / "build" / "scripts" / "patch_spyrrow.py"
)
PERIODIC_RS = THIS_DIR / "periodic.rs"


def replace_once(text: str, old: str, new: str) -> str:
    cnt = text.count(old)
    if cnt != 1:
        raise SystemExit(f"Expected 1 occurrence of {old[:70]!r}, found {cnt}")
    return text.replace(old, new)


PERIODIC_LIB_HOOK = """
        let periodic_mode = overrides
            .as_ref()
            .and_then(|m| m.get("periodic"))
            .map(|&v| v >= 0.5)
            .unwrap_or(false);
        if periodic_mode {
            let ext_instance = self.to_ext_instance(py, config.min_items_separation)?;
            let mut ext_instance_3x = ext_instance.clone();
            for item in &mut ext_instance_3x.items {
                item.demand *= 3;
            }
            let importer = Importer::new(
                rs_config.cde_config,
                rs_config.poly_simpl_tolerance,
                rs_config.narrow_concavity_cutoff_ratio,
            );
            let orig_instance = jagua_rs::probs::spp::io::import_instance(&importer, &ext_instance)
                .map_err(|e| PyValueError::new_err(format!("Invalid StripPackingInstance: {e:#}")))?;
            let periodic_instance = jagua_rs::probs::spp::io::import_instance(&importer, &ext_instance_3x)
                .map_err(|e| PyValueError::new_err(format!("Invalid Periodic StripPackingInstance: {e:#}")))?;
            let pad = sparrow::optimizer::periodic::periodic_pad(&orig_instance);

            let init_periodic: Option<(f32, SPSolution)> = ext_initial_solution
                .map(|mut ext_sol| {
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
                    let init_period = ext_sol.strip_width;
                    ext_sol.strip_width = init_period + 2.0 * pad;
                    for pi in &mut ext_sol.layout.placed_items {
                        pi.transformation.translation.0 += pad;
                    }
                    let sol = jagua_rs::probs::spp::io::import_solution(&orig_instance, &ext_sol)
                        .map_err(|e| PyValueError::new_err(format!("Invalid periodic initial_solution: {e:#}")))?;
                    Ok((init_period, sol))
                })
                .transpose()?;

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

            return py.detach(move || {
                let res = sparrow::optimizer::periodic::optimize_periodic(
                    orig_instance,
                    periodic_instance,
                    rng,
                    &mut listener,
                    &mut terminator,
                    &rs_config.expl_cfg,
                    &rs_config.cmpr_cfg,
                    init_periodic.as_ref().map(|(p, s)| (*p, s)),
                )
                .map_err(|e| PyRuntimeError::new_err(format!("{e:#}")))?;

                let exported = jagua_rs::probs::spp::io::export(&res.export_sol, *EPOCH);
                let placed_items: Vec<PlacedItemPy> = exported
                    .layout
                    .placed_items
                    .into_iter()
                    .map(|jpi| PlacedItemPy {
                        id: self.items[jpi.item_id as usize].id.clone(),
                        rotation: jpi.transformation.rotation,
                        translation: (
                            jpi.transformation.translation.0 - res.pad,
                            jpi.transformation.translation.1,
                        ),
                        reflected: jpi.transformation.reflected,
                    })
                    .collect();

                Ok(StripPackingSolutionPy {
                    width: res.period,
                    density: res.density,
                    placed_items,
                })
            });
        }
        let pin_first_n: usize = overrides
            .as_ref()
            .and_then(|m| m.get("pin_first_n"))
            .map(|&v| v.max(0.0) as usize)
            .unwrap_or(0);
        let free_x_min: f32 = overrides
            .as_ref()
            .and_then(|m| m.get("free_x_min"))
            .copied()
            .unwrap_or(0.0);
        if pin_first_n > 0 {
            let ext_sol = ext_initial_solution.ok_or_else(|| {
                PyValueError::new_err("pin_first_n > 0 requires initial_solution")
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
            let init_width = ext_sol.strip_width;
            let placements: Vec<jagua_rs::probs::spp::entities::SPPlacement> = ext_sol
                .layout
                .placed_items
                .iter()
                .map(|ep| {
                    let item_idx = instance
                        .item_idx(ep.item_id)
                        .ok_or_else(|| PyValueError::new_err(format!("Unknown item_id {}", ep.item_id)))?;
                    let ext_dt = jagua_rs::geometry::DTransformation::from(ep.transformation.clone());
                    let item = instance.item(item_idx);
                    let d_transf = jagua_rs::io::import::ext_to_int_transformation(
                        &ext_dt,
                        &item.shape_orig().pre_transform,
                    );
                    Ok(jagua_rs::probs::spp::entities::SPPlacement { item_idx, d_transf })
                })
                .collect::<PyResult<Vec<_>>>()?;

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

            return py.detach(move || {
                let solution = sparrow::optimizer::periodic::optimize_pinned_cap(
                    instance,
                    init_width,
                    placements,
                    pin_first_n,
                    free_x_min,
                    rng,
                    &mut listener,
                    &mut terminator,
                    &rs_config.expl_cfg,
                    &rs_config.cmpr_cfg,
                )
                .map_err(|e| PyRuntimeError::new_err(format!("{e:#}")))?;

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
        let ext_instance = self.to_ext_instance(py, config.min_items_separation)?;"""


def main(spyrrow_root: Path, sparrow_root: Path) -> None:
    # 1. Apply the base spyrrow/sparrow patch (overrides, set_tuning, recover, simd)
    import importlib.util

    spec = importlib.util.spec_from_file_location("base_patch_spyrrow", BASE_PATCH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    mod.main(spyrrow_root, sparrow_root)

    # 2. Make `pair_matrix` pub in sparrow/src/quantify/mod.rs
    qmod = sparrow_root / "src" / "quantify" / "mod.rs"
    qmod.write_text(
        replace_once(qmod.read_text(encoding="utf-8"), "mod pair_matrix;", "pub mod pair_matrix;"),
        encoding="utf-8",
    )

    # 2b. Make `best_samples` and `coord_descent` pub in sparrow/src/sample/mod.rs
    smod = sparrow_root / "src" / "sample" / "mod.rs"
    stext = smod.read_text(encoding="utf-8")
    stext = replace_once(stext, "mod best_samples;", "pub mod best_samples;")
    stext = replace_once(stext, "mod coord_descent;", "pub mod coord_descent;")
    smod.write_text(stext, encoding="utf-8")

    # 3. Make `worker` pub(crate) and expose `pub mod periodic;` in sparrow/src/optimizer/mod.rs
    omod = sparrow_root / "src" / "optimizer" / "mod.rs"
    otext = omod.read_text(encoding="utf-8")
    otext = replace_once(otext, "mod worker;", "pub mod worker;\npub mod periodic;")
    omod.write_text(otext, encoding="utf-8")

    # 4. Copy periodic.rs into sparrow/src/optimizer/periodic.rs
    shutil.copyfile(PERIODIC_RS, sparrow_root / "src" / "optimizer" / "periodic.rs")

    # 5. Allow `"periodic"` key inside overrides match in spyrrow/src/lib.rs & hook periodic dispatch
    lib_rs = spyrrow_root / "src" / "lib.rs"
    ltext = lib_rs.read_text(encoding="utf-8")
    ltext = replace_once(
        ltext,
        '                    "coord_descents" => {',
        '                    "periodic" => {}\n                    "pin_first_n" => {}\n                    "free_x_min" => {}\n                    "coord_descents" => {',
    )
    ltext = replace_once(
        ltext,
        "        let ext_instance = self.to_ext_instance(py, config.min_items_separation)?;",
        PERIODIC_LIB_HOOK,
    )
    lib_rs.write_text(ltext, encoding="utf-8")
    print("[patch_spyrrow_periodic] patched spyrrow + sparrow successfully")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python patch_spyrrow_periodic.py <spyrrow_dir> <sparrow_dir>")
    main(Path(sys.argv[1]), Path(sys.argv[2]))
