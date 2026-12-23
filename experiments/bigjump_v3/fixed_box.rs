//! Direct Fixed-Box `[0, target_width] x [0, H]` Feasibility & Pure Collision-Resolution Engine.
//!
//! Unlike standard Strip Packing (`explore`/`compress` which repeatedly shrinks strip width and
//! concentrates compression onto a single random cut), `optimize_fixed_box` solves the EXACT
//! contest feasibility question: "Can these N pieces fit collision-free inside `[0, L_target] x [0, H]`?"
//!
//! Algorithm:
//!   1. Smooth Affine / Multi-Profile X-Contraction:
//!      Maps an initial feasible layout of width `L0 > L_target` into `[0, L_target]` by smoothly
//!      distributing the compression `(L_target / L0)` across ALL items (creating tiny ~0.3-1.2 mm
//!      overlaps distributed everywhere instead of one massive 30 mm collision wall), while clamping
//!      every item's bbox strictly inside `[0, L_target] x [0, H]`.
//!   2. Optional Stepped Midpoint Bridge:
//!      When `L0 - L_target > 40.0 mm`, spends up to 30% of the time budget solving the midpoint
//!      fixed box `0.5 * (L0 + L_target)` first; if resolved, uses that tighter feasible layout as
//!      the new starting point for `L_target`.
//!   3. Pure Locked-Box Multi-Restart GLS Separation:
//!      Locks `strip_width = L_target` HARD (never shrinks, never widens) and runs `Separator::separate`
//!      with `n_workers` parallel workers. Exits the EXACT millisecond `total_loss == 0.0`.
//!   4. Targeted Localized Jam Disruption:
//!      When GLS stalls at `min_loss > 0`, identifies colliding items + their local neighborhood
//!      (within `3.5 * avg_diam`), applies localized pair swaps + small clamped jiggles ONLY inside
//!      the jam zone (alternating with diverse smooth-contraction restarts from `init_sol`), and
//!      resumes GLS separation!

use crate::optimizer::separator::{Separator, SeparatorConfig};
use crate::quantify::tracker::CollisionTracker;
use crate::sample::uniform_sampler::convert_sample_to_closest_feasible;
use crate::util::listener::{OptimizationPhase, SolutionListener};
use crate::util::terminator::Terminator;
use jagua_rs::entities::PItemKey;
use jagua_rs::geometry::geo_traits::TransformableFrom;
use jagua_rs::geometry::DTransformation;
use jagua_rs::probs::spp::entities::{SPInstance, SPPlacement, SPProblem, SPSolution};
use jagua_rs::Instant;
use log::info;
use rand::prelude::IndexedRandom;
use rand::rngs::Xoshiro256PlusPlus;
use rand::{Rng, RngExt, SeedableRng};
use std::time::Duration;

/// Build a fixed-box `SPProblem` at exact `target_width` from an initial feasible `SPSolution`
/// of width `init_width >= target_width` using smooth profile `mode`.
///
/// Modes:
///   0: Uniform affine X-contraction (`u -> u`)
///   1: Left-biased smooth contraction (`u -> u^1.25`, compresses right half gentler)
///   2: Right-biased smooth contraction (`u -> 1 - (1-u)^1.25`, compresses left half gentler)
///   3: Multi-cut 4-zone step contraction (4 equal `-delta/4` cuts at 20%, 40%, 60%, 80%)
///   4: 180-deg reversed uniform contraction (mirrors strip order via proper 180-deg rotation!)
fn build_contracted_problem(
    instance: &SPInstance,
    init_sol: &SPSolution,
    target_width: f32,
    mode: usize,
) -> anyhow::Result<SPProblem> {
    let mut src_prob = SPProblem::new(instance.clone())?;
    src_prob.restore(init_sol);
    let init_w = src_prob.strip_width().max(target_width);
    let delta = (init_w - target_width).max(0.0);
    let cont_bbox = src_prob.layout().container().outer_cd().bbox();
    let y_sum = cont_bbox.y_min + cont_bbox.y_max;

    let mut placements: Vec<SPPlacement> = Vec::with_capacity(src_prob.layout().placed_items().len());

    for pi in src_prob.layout().placed_items().values() {
        let item = pi.item();
        let item_idx = item.idx();
        let mut dt = pi.d_transf();
        let mut shape_buf = item.shape_cd().as_ref().clone();

        // Mode 4: Apply proper 180-deg rotation of the entire strip before uniform contraction
        // (only when item allows rot + PI, which is true for Continuous and symmetric Discrete).
        if mode == 4 {
            let (tx, ty) = dt.translation();
            let dt_rot = DTransformation::new(dt.rotation() + std::f32::consts::PI, (init_w - tx, y_sum - ty));
            dt = convert_sample_to_closest_feasible(dt_rot, item);
        }

        let bbox = shape_buf
            .transform_from(item.shape_cd().as_ref(), &dt.compose())
            .bbox();
        let cx = 0.5 * (bbox.x_min + bbox.x_max);
        let u = (cx / init_w.max(1e-3)).clamp(0.0, 1.0);

        let raw_dx = match mode % 5 {
            1 => -delta * u.powf(1.25),
            2 => -delta * (1.0 - (1.0 - u).powf(1.25)),
            3 => {
                // 4 smooth cuts across the strip
                let cuts = [0.20, 0.40, 0.60, 0.80];
                let passed = cuts.iter().filter(|&&c| u > c).count() as f32;
                -delta * (passed / 4.0)
            }
            _ => -delta * u, // modes 0 & 4: exact uniform affine contraction
        };

        // Clamp dx so the piece stays strictly inside [0, target_width] along X!
        let min_dx = -bbox.x_min;
        let max_dx = target_width - bbox.x_max;
        let dx = if min_dx <= max_dx {
            raw_dx.clamp(min_dx, max_dx)
        } else {
            0.5 * (min_dx + max_dx)
        };

        // Also clamp Y defensively inside [y_min, y_max]
        let mut dy = 0.0_f32;
        if bbox.y_min < cont_bbox.y_min {
            dy = cont_bbox.y_min - bbox.y_min;
        } else if bbox.y_max > cont_bbox.y_max {
            dy = cont_bbox.y_max - bbox.y_max;
        }

        let (tx, ty) = dt.translation();
        let new_dt = DTransformation::new(dt.rotation(), (tx + dx, ty + dy));
        placements.push(SPPlacement {
            item_idx,
            d_transf: new_dt,
        });
    }

    let mut prob = SPProblem::new(instance.clone())?;
    prob.change_strip_width(target_width)?;
    for pl in placements {
        prob.place_item(pl);
    }
    Ok(prob)
}

/// Apply a targeted localized jam kick ONLY to items near active collisions inside `[0, target_width] x [0, H]`.
fn localized_jam_kick(sep: &mut Separator, target_width: f32, kick_strength: usize) {
    let layout = sep.prob.layout();
    let cont_bbox = layout.container().outer_cd().bbox();

    let colliding: Vec<(PItemKey, (f32, f32))> = layout
        .placed_items()
        .iter()
        .filter(|(pk, _)| sep.ct.get_loss(*pk) > 0.0)
        .map(|(pk, pi)| {
            let b = pi.shape().bbox();
            (pk, (0.5 * (b.x_min + b.x_max), 0.5 * (b.y_min + b.y_max)))
        })
        .collect();

    if colliding.is_empty() {
        return;
    }

    let avg_diam: f32 = {
        let mut sum = 0.0_f32;
        let mut cnt = 0usize;
        for pi in layout.placed_items().values() {
            sum += pi.shape().diameter();
            cnt += 1;
        }
        if cnt > 0 { sum / (cnt as f32) } else { 150.0 }
    };
    let radius = (3.5 * avg_diam).max(250.0);
    let r2 = radius * radius;

    // Collect neighborhood of active collisions
    let mut zone: Vec<PItemKey> = layout
        .placed_items()
        .iter()
        .filter(|(_, pi)| {
            let b = pi.shape().bbox();
            let cx = 0.5 * (b.x_min + b.x_max);
            let cy = 0.5 * (b.y_min + b.y_max);
            colliding.iter().any(|&(_, (qx, qy))| {
                let dx = cx - qx;
                let dy = cy - qy;
                dx * dx + dy * dy <= r2
            })
        })
        .map(|(pk, _)| pk)
        .collect();

    if zone.len() < 2 {
        zone = layout.placed_items().keys().collect();
    }

    // 1. Perform `kick_strength` (1..=3) localized swaps inside the jam zone
    let n_swaps = kick_strength.clamp(1, 3);
    for _ in 0..n_swaps {
        if zone.len() < 2 {
            break;
        }
        let pk1 = *zone.choose(&mut sep.rng).unwrap();
        let Some(&pk2) = zone.iter().filter(|&&pk| pk != pk1).collect::<Vec<_>>().choose(&mut sep.rng).copied() else {
            break;
        };
        if !sep.prob.layout().placed_items().contains_key(pk1)
            || !sep.prob.layout().placed_items().contains_key(pk2)
        {
            continue;
        }
        let dt1 = sep.prob.layout().placed_items()[pk1].d_transf();
        let dt2 = sep.prob.layout().placed_items()[pk2].d_transf();
        let it1 = sep.prob.layout().placed_items()[pk1].item().clone();
        let it2 = sep.prob.layout().placed_items()[pk2].item().clone();

        let mut d1n = convert_sample_to_closest_feasible(dt2, &it1);
        let mut d2n = convert_sample_to_closest_feasible(dt1, &it2);

        // Clamp both swapped items inside [0, target_width] x [y_min, y_max]
        for (dt_mut, it) in [(&mut d1n, &it1), (&mut d2n, &it2)] {
            let mut buf = it.shape_cd().as_ref().clone();
            let b = buf.transform_from(it.shape_cd().as_ref(), &dt_mut.compose()).bbox();
            let (mut tx, mut ty) = dt_mut.translation();
            if b.x_min < 0.0 {
                tx += -b.x_min;
            } else if b.x_max > target_width {
                tx -= b.x_max - target_width;
            }
            if b.y_min < cont_bbox.y_min {
                ty += cont_bbox.y_min - b.y_min;
            } else if b.y_max > cont_bbox.y_max {
                ty -= b.y_max - cont_bbox.y_max;
            }
            *dt_mut = DTransformation::new(dt_mut.rotation(), (tx, ty));
        }

        let p1 = sep.prob.remove_item(pk1);
        let new_pk1 = sep.prob.place_item(SPPlacement { item_idx: p1.item_idx, d_transf: d1n });
        let p2 = sep.prob.remove_item(pk2);
        let new_pk2 = sep.prob.place_item(SPPlacement { item_idx: p2.item_idx, d_transf: d2n });

        // Update zone keys so subsequent swaps stay valid
        for k in &mut zone {
            if *k == pk1 {
                *k = new_pk1;
            } else if *k == pk2 {
                *k = new_pk2;
            }
        }
    }

    // Rebuild tracker fresh (clears stale high GLS weights that locked the jam!)
    sep.ct = CollisionTracker::new(sep.prob.layout());
}

/// Core fixed-box separation loop at exact `target_width` within `time_limit`.
/// Returns `Ok(Some(feasible_sol))` as soon as `total_loss == 0.0`, or `Ok(None)` if time runs out.
fn solve_fixed_box_single_target(
    instance: &SPInstance,
    init_sol: &SPSolution,
    target_width: f32,
    time_limit: Duration,
    mut sep_cfg: SeparatorConfig,
    rng: &mut Xoshiro256PlusPlus,
    sol_listener: &mut impl SolutionListener,
    terminator: &mut impl Terminator,
) -> anyhow::Result<Option<(SPSolution, f32)>> {
    if time_limit.is_zero() {
        return Ok(None);
    }
    // Use tighter strike limit per restart so we can execute multiple diverse restarts + jam kicks!
    sep_cfg.strike_limit = sep_cfg.strike_limit.min(5).max(3);
    sep_cfg.iter_no_imprv_limit = sep_cfg.iter_no_imprv_limit.min(180).max(80);

    terminator.new_timeout(time_limit);
    let mut global_best: Option<(SPSolution, f32)> = None;
    let mut restart_idx = 0usize;

    while !terminator.kill() {
        let prob = if restart_idx < 5 && (restart_idx == 0 || restart_idx % 2 == 0) {
            // Diverse smooth contraction initializations from `init_sol`
            let mode = match restart_idx {
                0 => 0, // uniform affine
                2 => 4, // 180-deg reversed uniform affine
                4 => 3, // 4-cut progressive
                _ => restart_idx % 5,
            };
            build_contracted_problem(instance, init_sol, target_width, mode)?
        } else if let Some((ref best_sol, _)) = global_best {
            // Resume from best lowest-loss fixed-box state + targeted localized jam disruption!
            let mut p = SPProblem::new(instance.clone())?;
            p.restore(best_sol);
            p
        } else {
            build_contracted_problem(instance, init_sol, target_width, restart_idx % 5)?
        };

        let mut sep = Separator::new(
            prob,
            Xoshiro256PlusPlus::seed_from_u64(rng.next_u64()),
            sep_cfg,
        );

        if restart_idx > 0 && !(restart_idx < 5 && restart_idx % 2 == 0) {
            let strength = 1 + (restart_idx % 3);
            localized_jam_kick(&mut sep, target_width, strength);
        }

        // Quick zero-loss check before even starting GLS!
        if sep.ct.get_total_loss() == 0.0 {
            return Ok(Some((sep.prob.save(), 0.0)));
        }

        let (cand_sol, cand_ct) = sep.separate(terminator, sol_listener);
        let cand_loss = cand_ct.get_total_loss();

        if cand_loss == 0.0 {
            // Double-check exact zero loss in a fresh CollisionTracker!
            let mut verify_prob = SPProblem::new(instance.clone())?;
            verify_prob.restore(&cand_sol);
            let verify_loss = CollisionTracker::new(verify_prob.layout()).get_total_loss();
            if verify_loss == 0.0 {
                return Ok(Some((cand_sol, 0.0)));
            }
        }

        let improved = match &global_best {
            None => true,
            Some((_, best_l)) => cand_loss < *best_l,
        };
        if improved {
            global_best = Some((cand_sol, cand_loss));
        }

        restart_idx += 1;
    }

    let min_l = global_best.as_ref().map(|(_, l)| *l).unwrap_or(f32::INFINITY);
    info!("[FIXED_BOX] target={target_width:.2} did not converge after {restart_idx} restarts (min_loss={min_l:.4})");
    Ok(None)
}

/// Direct Fixed-Box `[0, target_width] x [0, H]` Feasibility Solver.
///
/// Uses `expl_config.time_limit + cmpr_config.time_limit` as total wall-time budget.
/// If `init_width - target_width > 40.0`, uses an optional 30%-budget stepped midpoint bridge first.
/// Returns `Ok(feasible_sol)` at exact `strip_width == target_width` with `total_loss == 0.0`,
/// or `Err` if feasibility could not be reached within the time budget.
pub fn optimize_fixed_box(
    instance: SPInstance,
    init_sol: SPSolution,
    target_width: f32,
    mut rng: Xoshiro256PlusPlus,
    sol_listener: &mut impl SolutionListener,
    terminator: &mut impl Terminator,
    sep_cfg: SeparatorConfig,
    total_time: Duration,
) -> anyhow::Result<SPSolution> {
    let start = Instant::now();
    let init_w = init_sol.strip_width();
    if init_w <= target_width + 1e-4 {
        // Already fits! Verify exact 0 loss and return directly.
        let mut p = SPProblem::new(instance.clone())?;
        p.restore(&init_sol);
        if CollisionTracker::new(p.layout()).get_total_loss() == 0.0 {
            return Ok(init_sol);
        }
    }

    sol_listener.report_phase(OptimizationPhase::Compression);
    let mut cur_init = init_sol;

    // Stepped midpoint bridge when excess > 40 mm and budget >= 12s
    if init_w - target_width > 40.0 && total_time >= Duration::from_secs(12) {
        let mid_w = 0.5 * (init_w + target_width);
        let mid_budget = total_time.mul_f32(0.32);
        if let Some((mid_sol, _)) = solve_fixed_box_single_target(
            &instance,
            &cur_init,
            mid_w,
            mid_budget,
            sep_cfg,
            &mut rng,
            sol_listener,
            terminator,
        )? {
            info!("[FIXED_BOX] midpoint bridge {init_w:.2} -> {mid_w:.2} SUCCEEDED!");
            cur_init = mid_sol;
        }
    }

    let elapsed = start.elapsed();
    let rem_time = total_time.saturating_sub(elapsed);
    if rem_time.is_zero() {
        anyhow::bail!("fixed_box_infeasible: budget exhausted before target {target_width:.2}");
    }

    match solve_fixed_box_single_target(
        &instance,
        &cur_init,
        target_width,
        rem_time,
        sep_cfg,
        &mut rng,
        sol_listener,
        terminator,
    )? {
        Some((sol, _)) => Ok(sol),
        None => anyhow::bail!("fixed_box_infeasible: could not separate at target {target_width:.2}"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::DEFAULT_SPARROW_CONFIG;
    use crate::util::listener::DummySolListener;
    use crate::util::terminator::BasicTerminator;
    use jagua_rs::io::ext_repr::{
        ExtItem as BaseItem, ExtOrientation, ExtRotation, ExtSPolygon, ExtShape,
    };
    use jagua_rs::io::import::Importer;
    use jagua_rs::probs::spp::io::ext_repr::{ExtItem, ExtSPInstance};

    #[test]
    fn test_fixed_box_resolves_smoothly_contracted_layout() {
        // 4 L-shapes packed loosely in 165 mm; demand exact feasibility at target_width = 128 mm!
        let l_shape = vec![
            (0.0, 0.0),
            (60.0, 0.0),
            (60.0, 30.0),
            (30.0, 30.0),
            (30.0, 60.0),
            (0.0, 60.0),
        ];
        let ext_inst = ExtSPInstance {
            name: "test_fixed_box".to_string(),
            min_item_separation: 1.0,
            strip_height: 126.0,
            items: vec![ExtItem {
                base: BaseItem {
                    id: 0,
                    orientation: ExtOrientation {
                        rotation: ExtRotation::Continuous {},
                        reflection_axes: vec![],
                    },
                    shape: ExtShape::SimplePolygon(ExtSPolygon(l_shape)),
                    min_quality: None,
                },
                demand: 4,
            }],
        };
        let importer = Importer::new(DEFAULT_SPARROW_CONFIG.cde_config, None, None);
        let inst = jagua_rs::probs::spp::io::import_instance(&importer, &ext_inst).unwrap();
        let pre = &inst.item(0).shape_orig().pre_transform;
        let to_int = |deg: f32, tx: f32, ty: f32| {
            let ext = DTransformation::new(deg.to_radians(), (tx, ty));
            jagua_rs::io::import::ext_to_int_transformation(&ext, pre)
        };

        let mut prob = SPProblem::new(inst.clone()).unwrap();
        prob.change_strip_width(165.0).unwrap();
        for (tx, ty) in [(2.0, 2.0), (2.0, 64.0), (95.0, 2.0), (95.0, 64.0)] {
            prob.place_item(SPPlacement {
                item_idx: 0,
                d_transf: to_int(0.0, tx, ty),
            });
        }
        let init_sol = prob.save();

        let mut sep_cfg = DEFAULT_SPARROW_CONFIG.cmpr_cfg.separator_config;
        sep_cfg.n_workers = 1;
        let mut listener = DummySolListener;
        let mut term = BasicTerminator::default();

        let sol = optimize_fixed_box(
            inst.clone(),
            init_sol,
            128.0,
            Xoshiro256PlusPlus::seed_from_u64(42),
            &mut listener,
            &mut term,
            sep_cfg,
            Duration::from_secs(2),
        )
        .unwrap();

        assert!(
            (sol.strip_width() - 128.0).abs() < 1e-3,
            "Expected exact target width 128.0, got {}",
            sol.strip_width()
        );
        let mut check = SPProblem::new(inst).unwrap();
        check.restore(&sol);
        assert_eq!(
            CollisionTracker::new(check.layout()).get_total_loss(),
            0.0,
            "Fixed-box solution must have exact 0.0 collision!"
        );
        eprintln!("[TEST-FIXED-BOX] Resolved 165.0 -> exact 128.0 mm with 0.0 collision!");
    }
}
