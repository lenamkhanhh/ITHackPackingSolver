//! wp23 (Round 3, Spearhead 1): warm-start continuous-angle strip compactor.
//!
//! `optimize_continuous_compact` starts from a FEASIBLE layout and returns the best feasible layout it
//! reached, so the returned strip is never wider than the start. Every attempt:
//!   1. restores the best feasible layout and shrinks the strip by `step` mm at one or more vertical cuts:
//!      every item whose centroid lies right of a cut moves left rigidly. With `split_smart` the cut is
//!      picked among the cheapest of `n_split_cands` stratified candidates, where the cost is the exact
//!      overlap the rigid shift creates (CDE query + sparrow's overlap proxy); a zero-cost cut is a free
//!      shrink and needs no separation at all. Without it the cut is uniform random (sparrow's rule);
//!   2. resolves the remaining overlap with sparrow's guided local search (GLS weights, strikes), where
//!      each colliding item either runs sparrow's own sampler (16-angle grid, container and focussed
//!      samples) or, with `local_sampler`, searches a continuous `(dx, dy, dθ)` neighbourhood of its
//!      current pose (rotation only when the item's rotation range is continuous, i.e. Mode Z);
//!   3. on success keeps the layout and grows the step, on failure shrinks the step.
//!
//! The orientation rules of each item (`AllowedOrientations`) are never bypassed: the local sampler only
//! rotates continuous items, sparrow's sampler maps samples to allowed rotations, and the coordinate
//! descent only wiggles continuous items.

use crate::consts::{SND_REFINE_CD_R_STEPS, UNIQUE_SAMPLE_THRESHOLD};
use crate::eval::sample_eval::{SampleEval, SampleEvaluator};
use crate::eval::sep_evaluator::SeparationEvaluator;
use crate::optimizer::separator::{Separator, SeparatorConfig};
use crate::optimizer::worker::{SepStats, SeparatorWorker};
use crate::quantify::tracker::{CTSnapshot, CollisionTracker};
use crate::quantify::{quantify_collision_poly_container, quantify_collision_poly_poly};
use crate::sample::best_samples::BestSamples;
use crate::sample::coord_descent::{refine_coord_desc, CDConfig};
use crate::sample::search::SampleConfig;
use crate::sample::uniform_sampler::UniformBBoxSampler;
use crate::util::listener::{OptimizationPhase, SolutionListener};
use crate::util::terminator::Terminator;
use itertools::Itertools;
use jagua_rs::collision_detection::hazards::collector::BasicHazardCollector;
use jagua_rs::collision_detection::hazards::filter::HazardFilter;
use jagua_rs::collision_detection::hazards::{BasicHazardEntity, HazKey};
use jagua_rs::entities::{Item, Layout, PItemKey};
use jagua_rs::geometry::geo_enums::RotationRange;
use jagua_rs::geometry::geo_traits::TransformableFrom;
use jagua_rs::geometry::primitives::{Rect, SPolygon};
use jagua_rs::geometry::DTransformation;
use jagua_rs::probs::spp::entities::{SPInstance, SPProblem, SPSolution};
use jagua_rs::Instant;
use ordered_float::OrderedFloat;
use rand::prelude::SliceRandom;
use rand::rngs::Xoshiro256PlusPlus;
use rand::{Rng, RngExt, SeedableRng};
use rayon::iter::{IntoParallelRefMutIterator, ParallelIterator};
use slotmap::SecondaryMap;
use std::collections::HashMap;
use std::time::Duration;

/// Knobs of the compactor. All lengths in mm (strip units), angles in radians.
#[derive(Debug, Clone, Copy)]
pub struct CCConfig {
    /// Pick the cut among the cheapest candidates (exact overlap cost) instead of uniformly at random.
    pub split_smart: bool,
    /// Continuous local `(dx, dy, dθ)` sampler instead of sparrow's sampler during separation.
    pub local_sampler: bool,
    /// Number of cuts that share one shrink step (1..=3).
    pub n_cuts: usize,
    /// Number of stratified candidate cut positions scored per attempt (`split_smart`).
    pub n_split_cands: usize,
    /// The chosen cut is drawn uniformly among this many cheapest candidates (diversity).
    pub top_k: usize,
    pub step0: f32,
    pub step_min: f32,
    pub step_max: f32,
    pub grow: f32,
    pub decay: f32,
    /// Local sampler: samples per move, fine and coarse translation radius, rotation cap, container samples.
    pub n_local: usize,
    pub t_fine: f32,
    pub t_coarse: f32,
    pub r_cap: f32,
    pub n_container: usize,
}

impl CCConfig {
    /// `mode`: 1 smart cut + sparrow sampler, 2 smart cut + local sampler,
    /// 3 random cut + local sampler, 4 random cut + sparrow sampler (sparrow-like control in mm steps).
    pub fn from_mode(mode: u32) -> Self {
        let (split_smart, local_sampler) = match mode {
            1 => (true, false),
            2 => (true, true),
            3 => (false, true),
            _ => (false, false),
        };
        Self {
            split_smart,
            local_sampler,
            n_cuts: 1,
            n_split_cands: 48,
            top_k: 4,
            step0: 1.5,
            step_min: 0.05,
            step_max: 6.0,
            grow: 1.3,
            decay: 0.6,
            n_local: 48,
            t_fine: 1.0,
            t_coarse: 6.0,
            r_cap: 12.0f32.to_radians(),
            n_container: 16,
        }
    }

    /// Applies the `cc_*` keys of a spyrrow `overrides` map (unknown keys are ignored here; spyrrow rejects them).
    pub fn apply_overrides(&mut self, m: &HashMap<String, f32>) {
        let pos = |v: f32| v.is_finite() && v > 0.0;
        for (k, &v) in m {
            match k.as_str() {
                "cc_cuts" if pos(v) => self.n_cuts = (v.round() as usize).clamp(1, 3),
                "cc_cands" if pos(v) => self.n_split_cands = (v.round() as usize).clamp(4, 512),
                "cc_topk" if pos(v) => self.top_k = (v.round() as usize).clamp(1, 64),
                "cc_step0" if pos(v) => self.step0 = v,
                "cc_step_min" if pos(v) => self.step_min = v,
                "cc_step_max" if pos(v) => self.step_max = v,
                "cc_grow" if v >= 1.0 && v.is_finite() => self.grow = v,
                "cc_decay" if pos(v) && v < 1.0 => self.decay = v,
                "cc_local_n" if v.is_finite() && v >= 0.0 => self.n_local = v.round() as usize,
                "cc_t_fine" if pos(v) => self.t_fine = v,
                "cc_t_coarse" if pos(v) => self.t_coarse = v,
                "cc_rot_cap" if v.is_finite() && v >= 0.0 => self.r_cap = v.to_radians(),
                "cc_cont_n" if v.is_finite() && v >= 0.0 => self.n_container = v.round() as usize,
                _ => {}
            }
        }
        self.step_min = self.step_min.min(self.step0);
        self.step_max = self.step_max.max(self.step0);
    }
}

/// Counters returned with the solution (written to a JSON line by the spyrrow hook when asked).
#[derive(Debug, Clone, Default)]
pub struct CCStats {
    pub init_width: f32,
    pub final_width: f32,
    pub attempts: usize,
    pub successes: usize,
    pub free_shrinks: usize,
    pub sep_evals: usize,
    pub elapsed_s: f32,
    pub last_step: f32,
    pub zero_cost_cuts: usize,
}

impl CCStats {
    pub fn to_json(&self, mode: u32) -> String {
        format!(
            "{{\"mode\":{},\"init_width\":{:.4},\"final_width\":{:.4},\"gain\":{:.4},\"attempts\":{},\"successes\":{},\"free_shrinks\":{},\"zero_cost_cuts\":{},\"sep_evals\":{},\"elapsed_s\":{:.3},\"last_step\":{:.4}}}",
            mode,
            self.init_width,
            self.final_width,
            self.init_width - self.final_width,
            self.attempts,
            self.successes,
            self.free_shrinks,
            self.zero_cost_cuts,
            self.sep_evals,
            self.elapsed_s,
            self.last_step
        )
    }
}

/// Hazard filter for a cut at `s`: hazards of items that move with the cut (centroid right of `s`) are
/// irrelevant, and so is the exterior (the container is checked separately).
struct MovedFilter<'a> {
    cx: &'a SecondaryMap<PItemKey, f32>,
    s: f32,
}

impl HazardFilter<BasicHazardEntity> for MovedFilter<'_> {
    fn is_irrelevant(&self, _key: HazKey, entity: &BasicHazardEntity) -> bool {
        match entity {
            BasicHazardEntity::PlacedItem { pk, .. } => self.cx.get(*pk).is_some_and(|&x| x > self.s),
            BasicHazardEntity::Exterior => true,
            _ => false,
        }
    }
}

/// Exact overlap (sparrow proxy) created by shifting every item with centroid right of `s` by `-delta`
/// while the container loses `delta` of width on the right.
fn cut_cost(
    layout: &Layout,
    cx: &SecondaryMap<PItemKey, f32>,
    reach: f32,
    s: f32,
    delta: f32,
    bufs: &mut [SPolygon],
    collector: &mut BasicHazardCollector,
) -> f32 {
    let cont = layout.container().outer_cd().bbox();
    let shrunk = Rect {
        x_max: cont.x_max - delta,
        ..cont
    };
    let filter = MovedFilter { cx, s };
    let mut cost = 0.0f32;
    for (pk, pi) in layout.placed_items().iter() {
        let bb = pi.shape().bbox();
        if cx[pk] > s {
            if bb.x_min - delta > s + reach {
                continue;
            }
            let dt = pi.d_transf();
            let (tx, ty) = dt.translation();
            let ndt = DTransformation::new(dt.rotation(), (tx - delta, ty)).with_reflection(dt.reflected);
            // one buffer per item type: `transform_from` needs the same vertex count
            let shape = bufs[pi.item().idx()].transform_from(pi.item().shape_cd().as_ref(), &ndt.compose());
            if shape.bbox().x_min < cont.x_min {
                cost += quantify_collision_poly_container(shape, cont);
            }
            collector.clear();
            layout.cde().collect_poly_collisions(shape, &filter, collector);
            for (_, e) in collector.iter() {
                if let BasicHazardEntity::PlacedItem { pk: other, .. } = e {
                    cost += quantify_collision_poly_poly(shape, layout.placed_items()[*other].shape());
                }
            }
        } else if bb.x_max > shrunk.x_max {
            cost += quantify_collision_poly_container(pi.shape(), shrunk);
        }
    }
    cost
}

/// Cut positions (descending) sharing one shrink step; the second value is the cut's cost (NaN if random).
fn choose_cuts(prob: &SPProblem, step: f32, cfg: &CCConfig, rng: &mut impl Rng, stats: &mut CCStats) -> Vec<(f32, f32)> {
    let w = prob.strip_width();
    let k = cfg.n_cuts.max(1);
    let per = step / k as f32;
    let mut chosen: Vec<(f32, f32)> = Vec::with_capacity(k);
    if !cfg.split_smart {
        for _ in 0..k {
            chosen.push((rng.random_range(0.0..w), f32::NAN));
        }
    } else {
        let layout = prob.layout();
        let mut cx: SecondaryMap<PItemKey, f32> = SecondaryMap::new();
        let mut reach = 0.0f32;
        let mut d_max = 0.0f32;
        for (pk, pi) in layout.placed_items().iter() {
            let c = pi.shape().centroid().0;
            cx.insert(pk, c);
            reach = reach.max(pi.shape().bbox().x_max - c);
            d_max = d_max.max(pi.shape().diameter());
        }
        if layout.placed_items().is_empty() {
            return vec![(0.5 * w, f32::NAN)];
        }
        let mut bufs: Vec<SPolygon> = prob
            .instance()
            .items
            .iter()
            .map(|(item, _)| item.shape_cd().as_ref().clone())
            .collect();
        let mut collector = BasicHazardCollector::with_capacity(64);
        let n = cfg.n_split_cands.max(4);
        let mut cands: Vec<(f32, f32)> = (0..n)
            .map(|i| {
                let lo = w * i as f32 / n as f32;
                let hi = w * (i + 1) as f32 / n as f32;
                let s = rng.random_range(lo..hi);
                (s, cut_cost(layout, &cx, reach, s, per, &mut bufs, &mut collector))
            })
            .collect();
        cands.sort_by(|a, b| a.1.total_cmp(&b.1));
        if cands.first().is_some_and(|c| c.1 == 0.0) {
            stats.zero_cost_cuts += 1;
        }
        let spacing = 0.5 * d_max;
        while chosen.len() < k && !cands.is_empty() {
            // zero-cost cuts are taken first; otherwise draw among the `top_k` cheapest
            let pool = cands.iter().take_while(|c| c.1 == 0.0).count().max(cfg.top_k.min(cands.len()));
            let idx = if cands[0].1 == 0.0 { 0 } else { rng.random_range(0..pool) };
            let c = cands.remove(idx);
            chosen.push(c);
            cands.retain(|o| (o.0 - c.0).abs() >= spacing);
        }
    }
    chosen.sort_by(|a, b| b.0.total_cmp(&a.0));
    chosen
}

#[derive(Debug, Clone, Copy)]
struct LocalCfg {
    n_local: usize,
    t_fine: f32,
    t_coarse: f32,
    r_cap: f32,
    n_container: usize,
    n_cd: usize,
}

/// Continuous local search for one colliding item: its pose, `n_local` perturbations of it
/// (translation up to `t_fine`/`t_coarse`, rotation scaled so the farthest vertex moves about as far,
/// capped at `r_cap`, only for continuous items), a few container samples, then two coordinate descents.
fn local_search_placement(
    layout: &Layout,
    item: &Item,
    pk: PItemKey,
    mut evaluator: impl SampleEvaluator,
    lc: &LocalCfg,
    rng: &mut impl Rng,
) -> (DTransformation, usize) {
    let bb = item.shape_cd().bbox();
    let min_dim = f32::min(bb.width(), bb.height());
    let radius = (0.5 * item.shape_cd().diameter()).max(1.0);
    let continuous = item.allowed_orientations().rotations() == &RotationRange::Continuous;
    let mut best = BestSamples::new(lc.n_cd.max(1), min_dim * UNIQUE_SAMPLE_THRESHOLD);

    let cur = layout.placed_items()[pk].d_transf();
    let e0 = evaluator.evaluate_sample(cur, Some(best.upper_bound()));
    best.report(cur, e0);

    let (tx, ty) = cur.translation();
    let r0 = cur.rotation();
    for i in 0..lc.n_local {
        let t = if i % 3 == 2 { lc.t_coarse } else { lc.t_fine };
        let dx = rng.random_range(-t..t);
        let dy = rng.random_range(-t..t);
        let r = if continuous {
            let rr = (t / radius).min(lc.r_cap);
            if rr > 0.0 { r0 + rng.random_range(-rr..rr) } else { r0 }
        } else {
            r0
        };
        let dt = DTransformation::new(r, (tx + dx, ty + dy)).with_reflection(cur.reflected);
        let e = evaluator.evaluate_sample(dt, Some(best.upper_bound()));
        best.report(dt, e);
    }
    if lc.n_container > 0 {
        let cbox = layout.container().outer_cd().bbox();
        if let Some(cs) = UniformBBoxSampler::new(cbox, item, cbox) {
            for _ in 0..lc.n_container {
                let dt = cs.sample(rng);
                let e = evaluator.evaluate_sample(dt, Some(best.upper_bound()));
                best.report(dt, e);
            }
        }
    }

    let pre = CDConfig {
        t_step_init: lc.t_coarse.min(0.25 * min_dim).max(lc.t_fine),
        t_step_limit: (0.25 * lc.t_fine).min(0.02 * min_dim).max(0.005),
        r_step_init: 2.0f32.to_radians(),
        r_step_limit: 0.2f32.to_radians(),
        wiggle: continuous,
    };
    for s in best.samples.clone() {
        let d = refine_coord_desc(s, &mut evaluator, pre, rng);
        best.report(d.0, d.1);
    }
    let (t0, t1) = crate::consts::snd_refine_tl();
    let fin = CDConfig {
        t_step_init: t0 * min_dim,
        t_step_limit: t1 * min_dim,
        r_step_init: SND_REFINE_CD_R_STEPS.0,
        r_step_limit: SND_REFINE_CD_R_STEPS.1,
        wiggle: continuous,
    };
    let start = best.best().unwrap_or((cur, e0));
    let (dt, _eval): (DTransformation, SampleEval) = refine_coord_desc(start, &mut evaluator, fin, rng);
    (dt, evaluator.n_evals())
}

/// Copy of `SeparatorWorker::move_items` that runs `local_search_placement`.
fn cc_move_items(w: &mut SeparatorWorker, lc: &LocalCfg) -> SepStats {
    let mut candidates = w
        .prob
        .layout()
        .placed_items()
        .keys()
        .filter(|pk| w.ct.get_loss(*pk) > 0.0)
        .collect_vec();
    candidates.shuffle(&mut w.rng);
    let mut total_moves = 0;
    let mut total_evals = 0;
    for pk in candidates {
        if w.ct.get_loss(pk) > 0.0 {
            let item = w.prob.layout().placed_items()[pk].item().clone();
            let (new_dt, n_evals) = {
                let evaluator = SeparationEvaluator::new(w.prob.layout(), &item, pk, &w.ct);
                local_search_placement(w.prob.layout(), &item, pk, evaluator, lc, &mut w.rng)
            };
            w.move_item(pk, new_dt);
            total_moves += 1;
            total_evals += n_evals;
        }
    }
    SepStats { total_moves, total_evals }
}

/// Copy of `Separator::move_items_multi` for `cc_move_items`.
fn cc_move_items_multi(sep: &mut Separator, lc: &LocalCfg) -> SepStats {
    let master_sol = sep.prob.save();
    let stats: SepStats = {
        let ct = &sep.ct;
        let master = &master_sol;
        let workers = &mut sep.workers;
        let mut run = || -> SepStats {
            workers
                .par_iter_mut()
                .map(|w| {
                    w.load(master, ct);
                    cc_move_items(w, lc)
                })
                .sum()
        };
        match sep.thread_pool.as_mut() {
            Some(pool) => pool.install(&mut run),
            None => run(),
        }
    };
    let (best_sol, best_ct) = sep
        .workers
        .iter()
        .min_by_key(|w| OrderedFloat(w.ct.get_total_weighted_loss()))
        .map(|w| (w.prob.save(), w.ct.clone()))
        .expect("at least one worker");
    sep.prob.restore(&best_sol);
    sep.ct = best_ct;
    stats
}

/// Copy of `Separator::separate` (Algorithm 9 of sparrow) with the local sampler.
fn cc_separate(sep: &mut Separator, lc: &LocalCfg, term: &impl Terminator, stats: &mut CCStats) -> (SPSolution, CTSnapshot) {
    let mut min_loss_sol = (sep.prob.save(), sep.ct.save());
    let mut min_loss = sep.ct.get_total_loss();
    let mut n_strikes = 0;
    'outer: while n_strikes < sep.config.strike_limit && !term.kill() {
        let mut n_iter_no_improvement = 0;
        let initial_strike_loss = sep.ct.get_total_loss();
        while n_iter_no_improvement < sep.config.iter_no_imprv_limit {
            let st = cc_move_items_multi(sep, lc);
            stats.sep_evals += st.total_evals;
            let loss = sep.ct.get_total_loss();
            if loss == 0.0 {
                min_loss_sol = (sep.prob.save(), sep.ct.save());
                break 'outer;
            } else if loss < min_loss {
                if loss < min_loss * 0.98 {
                    n_iter_no_improvement = 0;
                }
                min_loss_sol = (sep.prob.save(), sep.ct.save());
                min_loss = loss;
            } else {
                n_iter_no_improvement += 1;
            }
            sep.ct.update_weights();
            if term.kill() {
                break 'outer;
            }
        }
        if initial_strike_loss * 0.98 <= min_loss {
            n_strikes += 1;
        } else {
            n_strikes = 0;
        }
        sep.rollback(&min_loss_sol.0, Some(&min_loss_sol.1));
    }
    min_loss_sol
}

/// Warm-start compactor. Returns the best feasible solution found (never wider than `init_sol`).
pub fn optimize_continuous_compact(
    instance: SPInstance,
    init_sol: SPSolution,
    cfg: CCConfig,
    mut rng: Xoshiro256PlusPlus,
    sol_listener: &mut impl SolutionListener,
    terminator: &mut impl Terminator,
    sep_cfg: SeparatorConfig,
    total_time: Duration,
) -> anyhow::Result<(SPSolution, CCStats)> {
    let start = Instant::now();
    terminator.new_timeout(total_time);
    sol_listener.report_phase(OptimizationPhase::Compression);

    let mut prob = SPProblem::new(instance)?;
    prob.restore(&init_sol);
    anyhow::ensure!(
        CollisionTracker::new(prob.layout()).get_total_loss() == 0.0,
        "continuous_compact needs a feasible initial solution"
    );
    let width_lb = super::strip_width_lower_bound(&prob);

    let mut stats = CCStats {
        init_width: init_sol.strip_width(),
        final_width: init_sol.strip_width(),
        ..Default::default()
    };
    let lc = LocalCfg {
        n_local: cfg.n_local,
        t_fine: cfg.t_fine,
        t_coarse: cfg.t_coarse.max(cfg.t_fine),
        r_cap: cfg.r_cap,
        n_container: cfg.n_container,
        n_cd: sep_cfg.sample_config.n_coord_descents.max(1),
    };
    let mut sep = Separator::new(prob, Xoshiro256PlusPlus::seed_from_u64(rng.next_u64()), sep_cfg);
    let mut best = init_sol;
    let mut step = cfg.step0;

    while !terminator.kill() {
        let w = best.strip_width();
        let target = w - step;
        if !(target > width_lb) {
            if step <= cfg.step_min {
                break;
            }
            step = (step * cfg.decay).max(cfg.step_min);
            continue;
        }
        sep.change_strip_width(w, None)?;
        sep.rollback(&best, None);
        stats.attempts += 1;

        let cuts = choose_cuts(&sep.prob, step, &cfg, &mut sep.rng, &mut stats);
        let per = step / cuts.len() as f32;
        let mut cur_w = w;
        for &(s, _) in &cuts {
            cur_w -= per;
            sep.change_strip_width(cur_w, Some(s))?;
        }

        let success = if sep.ct.get_total_loss() == 0.0 {
            stats.free_shrinks += 1;
            true
        } else if cfg.local_sampler {
            let (sol, ct) = cc_separate(&mut sep, &lc, terminator, &mut stats);
            let ok = ct.get_total_loss() == 0.0;
            if ok {
                sep.rollback(&sol, Some(&ct));
            }
            ok
        } else {
            let evals_before = sep.total_evals;
            let (sol, ct) = sep.separate(terminator, sol_listener);
            stats.sep_evals += sep.total_evals - evals_before;
            let ok = ct.get_total_loss() == 0.0;
            if ok {
                sep.rollback(&sol, Some(&ct));
            }
            ok
        };

        if success {
            debug_assert!(CollisionTracker::new(sep.prob.layout()).get_total_loss() == 0.0);
            best = sep.prob.save();
            stats.successes += 1;
            step = (step * cfg.grow).min(cfg.step_max);
        } else {
            step = (step * cfg.decay).max(cfg.step_min);
        }
    }

    // Defensive: a fresh tracker must agree that the returned layout is feasible.
    let mut check = SPProblem::new(sep.prob.instance().clone())?;
    check.restore(&best);
    anyhow::ensure!(
        CollisionTracker::new(check.layout()).get_total_loss() == 0.0,
        "continuous_compact produced an infeasible layout"
    );
    stats.final_width = best.strip_width();
    stats.elapsed_s = start.elapsed().as_secs_f32();
    stats.last_step = step;
    Ok((best, stats))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::DEFAULT_SPARROW_CONFIG;
    use crate::util::listener::DummySolListener;
    use crate::util::terminator::BasicTerminator;
    use jagua_rs::io::ext_repr::{ExtItem as BaseItem, ExtOrientation, ExtRotation, ExtSPolygon, ExtShape};
    use jagua_rs::io::import::Importer;
    use jagua_rs::probs::spp::entities::SPPlacement;
    use jagua_rs::probs::spp::io::ext_repr::{ExtItem, ExtSPInstance};

    fn l_instance(rotation: ExtRotation) -> SPInstance {
        let l_shape = vec![(0.0, 0.0), (60.0, 0.0), (60.0, 30.0), (30.0, 30.0), (30.0, 60.0), (0.0, 60.0)];
        let ext_inst = ExtSPInstance {
            name: "test_cc".to_string(),
            min_item_separation: 1.0,
            strip_height: 126.0,
            items: vec![ExtItem {
                base: BaseItem {
                    id: 0,
                    orientation: ExtOrientation { rotation, reflection_axes: vec![] },
                    shape: ExtShape::SimplePolygon(ExtSPolygon(l_shape)),
                    min_quality: None,
                },
                demand: 4,
            }],
        };
        let importer = Importer::new(DEFAULT_SPARROW_CONFIG.cde_config, None, None);
        jagua_rs::probs::spp::io::import_instance(&importer, &ext_inst).unwrap()
    }

    fn loose_solution(inst: &SPInstance) -> SPSolution {
        let pre = &inst.item(0).shape_orig().pre_transform;
        let to_int = |tx: f32, ty: f32| {
            let ext = DTransformation::new(0.0, (tx, ty));
            jagua_rs::io::import::ext_to_int_transformation(&ext, pre)
        };
        let mut prob = SPProblem::new(inst.clone()).unwrap();
        prob.change_strip_width(165.0).unwrap();
        for (tx, ty) in [(2.0, 2.0), (2.0, 64.0), (95.0, 2.0), (95.0, 64.0)] {
            prob.place_item(SPPlacement { item_idx: 0, d_transf: to_int(tx, ty) });
        }
        prob.save()
    }

    fn run_mode(mode: u32, rotation: ExtRotation) -> (f32, f32) {
        let inst = l_instance(rotation);
        let init = loose_solution(&inst);
        let w0 = init.strip_width();
        let mut sep_cfg = DEFAULT_SPARROW_CONFIG.cmpr_cfg.separator_config;
        sep_cfg.n_workers = 1;
        let (sol, stats) = optimize_continuous_compact(
            inst.clone(),
            init,
            CCConfig::from_mode(mode),
            Xoshiro256PlusPlus::seed_from_u64(7),
            &mut DummySolListener,
            &mut BasicTerminator::default(),
            sep_cfg,
            Duration::from_millis(1500),
        )
        .unwrap();
        let mut check = SPProblem::new(inst).unwrap();
        check.restore(&sol);
        assert_eq!(CollisionTracker::new(check.layout()).get_total_loss(), 0.0, "mode {mode}: infeasible");
        for pi in check.layout().placed_items().values() {
            assert!(pi.item().allowed_orientations().allows(&pi.d_transf()), "mode {mode}: orientation rule broken");
        }
        assert!(sol.strip_width() <= w0, "mode {mode}: wider than the start");
        assert!(stats.attempts > 0);
        (w0, sol.strip_width())
    }

    #[test]
    fn compacts_loose_layout_and_stays_feasible_all_modes() {
        for mode in 1..=4 {
            let (w0, w1) = run_mode(mode, ExtRotation::Continuous {});
            assert!(w1 < w0 - 10.0, "mode {mode}: expected a real shrink, got {w0} -> {w1}");
        }
    }

    #[test]
    fn discrete_items_keep_their_angles() {
        let (w0, w1) = run_mode(2, ExtRotation::Discrete { angles: vec![0.0] });
        assert!(w1 <= w0);
    }
}
