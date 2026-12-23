//! Exact 3-Copy Center-Symmetric Periodic-X (Torus-X / Wallpaper) Strip Packing Optimizer.
//!
//! Packs `N` logical items on a cylinder periodic along X with period `P` (`x mod P`) and
//! fixed strip height `W`, using **zero modifications to `jagua-rs`**.
//!
//! Invariant:
//!   - Every logical item `slot in 0..N` has 3 locked copies placed inside a normal Euclidean
//!     container `[0, 3*P + 2*pad] x [0, W]`, where `pad = max_diam + 20.0`:
//!       * Left ghost   (c = 0): `dt - (P, 0)`
//!       * Center item  (c = 1): `dt` with bbox_center_x wrapped into `[pad + P, pad + 2*P)`
//!       * Right ghost  (c = 2): `dt + (P, 0)`
//!   - Because `pad > max_diam`, no copy ever touches the dummy left/right box walls, while
//!     top/bottom walls (`y = 0, W`) are enforced identically to standard Sparrow.
//!   - Because `bbox_center_x(A_1) in [pad + P, pad + 2*P)` and any non-self-overlapping
//!     item has `bbox_width < P`, collisions for `|m| >= 2` are mathematically impossible.
//!   - Evaluating ONLY the Center copy `A_1` against `{B_0, B_1, B_2}` for all `B != A` plus
//!     a single self-wrap check (`A_1` vs `A_1 + (P, 0)`) gives 100% exact translational
//!     symmetry across `x in [0, P)` with only ONE `jagua-rs` CDE query per sample.

use crate::config::{CompressionConfig, ExplorationConfig, ShrinkDecayStrategy};
use crate::consts::{
    GLS_WEIGHT_DECAY, GLS_WEIGHT_MAX, GLS_WEIGHT_MAX_INC_RATIO, GLS_WEIGHT_MIN_INC_RATIO,
    PRE_REFINE_CD_R_STEPS, PRE_REFINE_CD_TL_RATIOS, SND_REFINE_CD_R_STEPS,
    UNIQUE_SAMPLE_THRESHOLD,
};
use crate::eval::sample_eval::{SampleEval, SampleEvaluator};
use crate::eval::sep_evaluator::SeparationEvaluator;
use crate::optimizer::lbf::LBFBuilder;
use crate::optimizer::separator::SeparatorConfig;
use crate::optimizer::worker::SepStats;
use crate::quantify::pair_matrix::PairMatrix;
use crate::quantify::tracker::{CTEntry, CTSnapshot, CollisionTracker};
use crate::quantify::{quantify_collision_poly_container, quantify_collision_poly_poly};
#[cfg(feature = "simd")]
use crate::quantify::simd::circles_soa::CirclesSoA;
#[cfg(feature = "simd")]
use crate::quantify::simd::quantify_collision_poly_poly_simd_bounded;
use crate::sample::best_samples::BestSamples;
use crate::sample::coord_descent::{refine_coord_desc, CDConfig};
use crate::sample::search::{search_placement, SampleConfig};
use crate::sample::uniform_sampler::{convert_sample_to_closest_feasible, UniformBBoxSampler};
use crate::util::listener::{OptimizationPhase, SolutionListener};
use crate::util::terminator::Terminator;
use float_cmp::approx_eq;
use itertools::Itertools;
use jagua_rs::collision_detection::hazards::collector::{BasicHazardCollector, HazardCollector};
use jagua_rs::collision_detection::hazards::filter::NoFilter;
use jagua_rs::collision_detection::hazards::{BasicHazardEntity, HazKey};
use jagua_rs::entities::{Item, Layout, PItemKey};
use jagua_rs::geometry::geo_enums::RotationRange;
use jagua_rs::geometry::geo_traits::{CollidesWith, TransformableFrom};
use jagua_rs::geometry::primitives::{Edge, Rect, SPolygon};
use jagua_rs::geometry::{DTransformation, Transformation};
use jagua_rs::probs::spp::entities::{SPInstance, SPPlacement, SPProblem, SPSolution};
use jagua_rs::Instant;
use log::{debug, info};
use ordered_float::OrderedFloat;
use rand::prelude::{Distribution, IndexedRandom, IteratorRandom, SliceRandom};
use rand::rngs::Xoshiro256PlusPlus;
use rand::{Rng, RngExt, SeedableRng};
use rand_distr::Normal;
use rayon::iter::IntoParallelRefMutIterator;
use rayon::iter::ParallelIterator;
use rayon::ThreadPool;
use slotmap::SecondaryMap;
use std::cmp::Reverse;
use tap::Tap;

/// Exported result of a periodic-X optimization run.
/// `export_sol` is an `SPSolution` on `orig_instance` with strip width `period + 2 * pad`
/// whose placed items have been shifted by `(+pad, 0)` so every primary bbox_center_x lies
/// in `[pad, pad + period)`. The caller exports via `jagua_rs::probs::spp::io::export` and
/// subtracts `pad` from each item's `translation.0`.
pub struct PeriodicResult {
    pub period: f32,
    pub pad: f32,
    pub density: f32,
    pub export_sol: SPSolution,
}

#[derive(Clone)]
struct PeriodicState {
    period: f32,
    /// `(item_idx, dt_center)` where `bbox_center_x(dt_center)` lies in `[pad + period, pad + 2*period)`.
    slots: Vec<(usize, DTransformation)>,
}

/// Wrap `dt` along X so the transformed polygon's bbox center falls inside `[x_base, x_base + period)`.
#[inline]
fn wrap_center_x(
    dt: DTransformation,
    item: &Item,
    x_base: f32,
    period: f32,
    buf: &mut SPolygon,
) -> DTransformation {
    let bbox = buf
        .transform_from(item.shape_cd().as_ref(), &dt.compose())
        .bbox();
    let cx = 0.5 * (bbox.x_min + bbox.x_max);
    let wrapped_cx = x_base + (cx - x_base).rem_euclid(period);
    let dx = wrapped_cx - cx;
    if dx.abs() < 1e-7 {
        dt
    } else {
        let (tx, ty) = dt.translation();
        DTransformation::new(dt.rotation(), (tx + dx, ty))
    }
}

/// Exact simple-polygon vs simple-polygon collision test (used only for rare self-wrap when
/// a single rotated piece has `bbox.width() >= period`).
fn poly_collides_poly(a: &SPolygon, b: &SPolygon) -> bool {
    let Some(ov) = Rect::intersection(a.bbox(), b.bbox()) else {
        return false;
    };
    for pa in &a.surrogate().poles {
        for pb in &b.surrogate().poles {
            if pa.collides_with(pb) {
                return true;
            }
        }
    }
    for ea in a.edge_iter() {
        if !ea.bbox().collides_with(&ov) {
            continue;
        }
        for eb in b.edge_iter() {
            if eb.bbox().collides_with(&ov) && ea.collides_with(&eb) {
                return true;
            }
        }
    }
    a.collides_with(&b.poi().center)
        || b.collides_with(&a.poi().center)
        || a.collides_with(&b.vertex(0))
        || b.collides_with(&a.vertex(0))
}

#[inline]
fn translate_x(dt: DTransformation, dx: f32) -> DTransformation {
    let (tx, ty) = dt.translation();
    DTransformation::new(dt.rotation(), (tx + dx, ty))
}

#[derive(Clone, Debug)]
struct PeriodicTracker {
    size: usize,
    pair_collisions: PairMatrix,
    self_collisions: Vec<CTEntry>,
    container_collisions: Vec<CTEntry>,
}

impl PeriodicTracker {
    fn new(
        size: usize,
        layout: &Layout,
        slot_pks: &[[PItemKey; 3]],
        pk_to_slot: &SecondaryMap<PItemKey, usize>,
    ) -> Self {
        let mut t = Self {
            size,
            pair_collisions: PairMatrix::new(size),
            self_collisions: vec![CTEntry { weight: 1.0, loss: 0.0 }; size],
            container_collisions: vec![CTEntry { weight: 1.0, loss: 0.0 }; size],
        };
        for s in 0..size {
            t.recompute_slot(s, layout, slot_pks, pk_to_slot);
        }
        t
    }

    fn recompute_slot(
        &mut self,
        slot: usize,
        layout: &Layout,
        slot_pks: &[[PItemKey; 3]],
        pk_to_slot: &SecondaryMap<PItemKey, usize>,
    ) {
        for j in 0..self.size {
            self.pair_collisions[(slot, j)].loss = 0.0;
        }
        self.self_collisions[slot].loss = 0.0;
        self.container_collisions[slot].loss = 0.0;

        let pk_c = slot_pks[slot][1];
        let pi_c = &layout.placed_items()[pk_c];
        let shape_c = pi_c.shape();

        let mut collector = BasicHazardCollector::with_capacity(layout.placed_items().len() + 1);
        layout
            .cde()
            .collect_poly_collisions(shape_c, &NoFilter, &mut collector);
        collector.remove_by_entity(&BasicHazardEntity::from((pk_c, pi_c)));

        for (_, haz) in collector.iter() {
            match haz {
                BasicHazardEntity::PlacedItem { pk: other_pk, .. } => {
                    let other_slot = pk_to_slot[*other_pk];
                    let other_shape = layout.placed_items()[*other_pk].shape();
                    let loss = quantify_collision_poly_poly(shape_c, other_shape);
                    if other_slot == slot {
                        if loss > self.self_collisions[slot].loss {
                            self.self_collisions[slot].loss = loss;
                        }
                    } else {
                        self.pair_collisions[(slot, other_slot)].loss += loss;
                    }
                }
                BasicHazardEntity::Exterior => {
                    let loss = quantify_collision_poly_container(
                        shape_c,
                        layout.container().outer_cd().bbox(),
                    );
                    self.container_collisions[slot].loss = loss;
                }
                _ => {}
            }
        }
    }

    fn restore_losses_keep_weights(&mut self, snap: &PeriodicTracker) {
        for (a, b) in self
            .pair_collisions
            .data
            .iter_mut()
            .zip(snap.pair_collisions.data.iter())
        {
            a.loss = b.loss;
        }
        for (a, b) in self
            .self_collisions
            .iter_mut()
            .zip(snap.self_collisions.iter())
        {
            a.loss = b.loss;
        }
        for (a, b) in self
            .container_collisions
            .iter_mut()
            .zip(snap.container_collisions.iter())
        {
            a.loss = b.loss;
        }
    }

    fn update_weights(&mut self) {
        let max_loss = self
            .pair_collisions
            .data
            .iter()
            .chain(self.self_collisions.iter())
            .chain(self.container_collisions.iter())
            .map(|e| e.loss)
            .fold(0.0_f32, f32::max);
        if max_loss <= 0.0 {
            return;
        }
        for e in self
            .pair_collisions
            .data
            .iter_mut()
            .chain(self.self_collisions.iter_mut())
            .chain(self.container_collisions.iter_mut())
        {
            let mult = if e.loss == 0.0 {
                GLS_WEIGHT_DECAY
            } else {
                GLS_WEIGHT_MIN_INC_RATIO
                    + (GLS_WEIGHT_MAX_INC_RATIO - GLS_WEIGHT_MIN_INC_RATIO) * (e.loss / max_loss)
            };
            e.weight = (e.weight * mult).clamp(1.0, GLS_WEIGHT_MAX);
        }
    }

    #[inline]
    fn get_pair_weight(&self, a: usize, b: usize) -> f32 {
        self.pair_collisions[(a, b)].weight
    }

    #[inline]
    fn get_self_weight(&self, s: usize) -> f32 {
        self.self_collisions[s].weight
    }

    #[inline]
    fn get_container_weight(&self, s: usize) -> f32 {
        self.container_collisions[s].weight
    }

    fn get_slot_loss(&self, s: usize) -> f32 {
        let pair_l: f32 = (0..self.size)
            .filter(|&j| j != s)
            .map(|j| self.pair_collisions[(s, j)].loss)
            .sum();
        pair_l + self.self_collisions[s].loss + self.container_collisions[s].loss
    }

    fn get_total_loss(&self) -> f32 {
        let mut pair_l = 0.0_f32;
        for i in 0..self.size {
            for j in (i + 1)..self.size {
                pair_l += self.pair_collisions[(i, j)].loss;
            }
        }
        let self_l: f32 = self.self_collisions.iter().map(|e| e.loss).sum();
        let cont_l: f32 = self.container_collisions.iter().map(|e| e.loss).sum();
        pair_l + self_l + cont_l
    }

    fn get_total_weighted_loss(&self) -> f32 {
        let mut pair_wl = 0.0_f32;
        for i in 0..self.size {
            for j in (i + 1)..self.size {
                pair_wl += self.pair_collisions[(i, j)].weighted_loss();
            }
        }
        let self_wl: f32 = self.self_collisions.iter().map(|e| e.weighted_loss()).sum();
        let cont_wl: f32 = self
            .container_collisions
            .iter()
            .map(|e| e.weighted_loss())
            .sum();
        pair_wl + self_wl + cont_wl
    }
}

struct PeriodicSepEvaluator<'a> {
    layout: &'a Layout,
    item: &'a Item,
    slot: usize,
    x_base: f32,
    period: f32,
    ct: &'a PeriodicTracker,
    pk_to_slot: &'a SecondaryMap<PItemKey, usize>,
    ignored_hazards: [(HazKey, BasicHazardEntity); 3],
    collector: BasicHazardCollector,
    shape_buff: SPolygon,
    shift_buff: SPolygon,
    #[cfg(feature = "simd")]
    poles_soa: CirclesSoA,
    n_evals: usize,
}

impl<'a> PeriodicSepEvaluator<'a> {
    fn new(
        layout: &'a Layout,
        item: &'a Item,
        slot: usize,
        pks: [PItemKey; 3],
        x_base: f32,
        period: f32,
        ct: &'a PeriodicTracker,
        pk_to_slot: &'a SecondaryMap<PItemKey, usize>,
    ) -> Self {
        let mk_haz = |pk: PItemKey| {
            let ent = BasicHazardEntity::from((pk, &layout.placed_items()[pk]));
            let hk = layout
                .cde()
                .haz_key(&ent)
                .expect("placed periodic copy should be registered in CDE");
            (hk, ent)
        };
        let ignored_hazards = [mk_haz(pks[0]), mk_haz(pks[1]), mk_haz(pks[2])];
        let base_shape = item.shape_cd().as_ref().clone();
        Self {
            layout,
            item,
            slot,
            x_base,
            period,
            ct,
            pk_to_slot,
            ignored_hazards,
            collector: BasicHazardCollector::with_capacity(layout.placed_items().len() + 1),
            shape_buff: base_shape.clone(),
            shift_buff: base_shape,
            #[cfg(feature = "simd")]
            poles_soa: CirclesSoA::new(),
            n_evals: 0,
        }
    }
}

impl<'a> SampleEvaluator for PeriodicSepEvaluator<'a> {
    fn evaluate_sample(&mut self, dt: DTransformation, upper_bound: Option<SampleEval>) -> SampleEval {
        self.n_evals += 1;
        let cde = self.layout.cde();

        let loss_bound = match upper_bound {
            Some(SampleEval::Collision { loss }) => loss,
            Some(SampleEval::Clear { .. }) => 0.0,
            _ => f32::INFINITY,
        };

        let dt_w = wrap_center_x(dt, self.item, self.x_base, self.period, &mut self.shape_buff);
        let shape = self
            .shape_buff
            .transform_from(self.item.shape_cd().as_ref(), &dt_w.compose());

        let mut acc_loss = 0.0_f32;
        let mut had_collision = false;

        // Exact self-wrap collision check: only possible when rotated bbox width >= period!
        if shape.bbox().width() >= self.period - 1e-3 {
            let dt_right = translate_x(dt_w, self.period);
            let shifted = self
                .shift_buff
                .transform_from(self.item.shape_cd().as_ref(), &dt_right.compose());
            if poly_collides_poly(shape, shifted) {
                had_collision = true;
                acc_loss += quantify_collision_poly_poly(shape, shifted)
                    * self.ct.get_self_weight(self.slot);
                if acc_loss > loss_bound {
                    return SampleEval::Invalid;
                }
            }
        }

        self.collector.clear();
        for &(hk, ent) in &self.ignored_hazards {
            self.collector.insert(hk, ent);
        }
        let n_ignored = self.collector.len();

        #[cfg(feature = "simd")]
        self.poles_soa.load(&shape.surrogate().poles);

        let layout = self.layout;
        let ct = self.ct;
        let pk_to_slot = self.pk_to_slot;
        let slot = self.slot;
        #[cfg(feature = "simd")]
        let poles_soa = &self.poles_soa;

        let mut should_stop = |hazard: BasicHazardEntity| -> bool {
            let remaining = if loss_bound == f32::INFINITY {
                f32::INFINITY
            } else {
                loss_bound - acc_loss
            };
            let extra = match hazard {
                BasicHazardEntity::PlacedItem { pk: other_pk, .. } => {
                    let other_slot = pk_to_slot[other_pk];
                    let other_shape = layout.placed_items()[other_pk].shape();
                    let w = ct.get_pair_weight(slot, other_slot);
                    #[cfg(feature = "simd")]
                    {
                        quantify_collision_poly_poly_simd_bounded(
                            other_shape,
                            shape,
                            poles_soa,
                            remaining / w,
                        )
                        .map(|l| l * w)
                    }
                    #[cfg(not(feature = "simd"))]
                    {
                        let l = quantify_collision_poly_poly(other_shape, shape) * w;
                        (l <= remaining).then_some(l)
                    }
                }
                BasicHazardEntity::Exterior => Some(
                    quantify_collision_poly_container(shape, layout.container().outer_cd().bbox())
                        * ct.get_container_weight(slot),
                ),
                _ => Some(0.0),
            };
            let Some(extra_loss) = extra else {
                return true;
            };
            acc_loss += extra_loss;
            acc_loss > loss_bound
        };

        if cde.collect_surrogate_collisions_until(shape, &NoFilter, &mut self.collector, &mut should_stop) {
            return SampleEval::Invalid;
        }
        if cde.collect_poly_collisions_until(shape, &NoFilter, &mut self.collector, &mut should_stop) {
            return SampleEval::Invalid;
        }

        if !had_collision && self.collector.len() == n_ignored {
            SampleEval::Clear { loss: 0.0 }
        } else {
            SampleEval::Collision { loss: acc_loss }
        }
    }

    fn n_evals(&self) -> usize {
        self.n_evals
    }
}

fn periodic_search_placement(
    l: &Layout,
    item: &Item,
    pk_center: PItemKey,
    x_base: f32,
    period: f32,
    mut evaluator: impl SampleEvaluator,
    sample_config: SampleConfig,
    rng: &mut impl Rng,
) -> (Option<(DTransformation, SampleEval)>, usize) {
    let item_min_dim = f32::min(item.shape_cd().bbox().width(), item.shape_cd().bbox().height());
    let mut best_samples = BestSamples::new(
        sample_config.n_coord_descents,
        item_min_dim * UNIQUE_SAMPLE_THRESHOLD,
    );

    let cont_bbox = l.container().outer_cd().bbox();
    let cur_dt = l.placed_items()[pk_center].d_transf();
    let cur_eval = evaluator.evaluate_sample(cur_dt, Some(best_samples.upper_bound()));
    best_samples.report(cur_dt, cur_eval);

    let pi_bbox = l.placed_items()[pk_center].shape().bbox();
    let focussed_sampler = UniformBBoxSampler::new(pi_bbox, item, cont_bbox);
    let torus_bbox = Rect::try_new(x_base, cont_bbox.y_min, x_base + period, cont_bbox.y_max).unwrap();
    let container_sampler = UniformBBoxSampler::new(torus_bbox, item, cont_bbox);

    if let Some(fs) = focussed_sampler {
        for _ in 0..sample_config.n_focussed_samples {
            let dt = fs.sample(rng);
            let eval = evaluator.evaluate_sample(dt, Some(best_samples.upper_bound()));
            best_samples.report(dt, eval);
        }
    }
    if let Some(cs) = container_sampler {
        for _ in 0..sample_config.n_container_samples {
            let dt = cs.sample(rng);
            let eval = evaluator.evaluate_sample(dt, Some(best_samples.upper_bound()));
            best_samples.report(dt, eval);
        }
    }

    let wiggle = item.allowed_orientations().rotations() == &RotationRange::Continuous;
    let pre_cd = CDConfig {
        t_step_init: item_min_dim * PRE_REFINE_CD_TL_RATIOS.0,
        t_step_limit: item_min_dim * PRE_REFINE_CD_TL_RATIOS.1,
        r_step_init: PRE_REFINE_CD_R_STEPS.0,
        r_step_limit: PRE_REFINE_CD_R_STEPS.1,
        wiggle,
    };
    let (snd_t0, snd_t1) = crate::consts::snd_refine_tl();
    let snd_cd = CDConfig {
        t_step_init: item_min_dim * snd_t0,
        t_step_limit: item_min_dim * snd_t1,
        r_step_init: SND_REFINE_CD_R_STEPS.0,
        r_step_limit: SND_REFINE_CD_R_STEPS.1,
        wiggle,
    };

    for start in best_samples.samples.clone() {
        let descended = refine_coord_desc(start, &mut evaluator, pre_cd, rng);
        best_samples.report(descended.0, descended.1);
    }
    let final_sample = best_samples
        .best()
        .map(|s| refine_coord_desc(s, &mut evaluator, snd_cd, rng));

    (final_sample, evaluator.n_evals())
}

struct PeriodicWorker {
    prob: SPProblem,
    period: f32,
    pad: f32,
    slot_item_idx: Vec<usize>,
    slot_pks: Vec<[PItemKey; 3]>,
    pk_to_slot: SecondaryMap<PItemKey, usize>,
    ct: PeriodicTracker,
    rng: Xoshiro256PlusPlus,
    sample_config: SampleConfig,
}

impl PeriodicWorker {
    fn from_state(
        periodic_instance: SPInstance,
        state: &PeriodicState,
        pad: f32,
        rng: Xoshiro256PlusPlus,
        sample_config: SampleConfig,
        existing_ct: Option<&PeriodicTracker>,
    ) -> anyhow::Result<Self> {
        let mut prob = SPProblem::new(periodic_instance)?;
        let box_w = 3.0 * state.period + 2.0 * pad;
        prob.change_strip_width(box_w)?;

        let n = state.slots.len();
        let x_base = pad + state.period;
        let mut slot_item_idx = Vec::with_capacity(n);
        let mut slot_pks = Vec::with_capacity(n);
        let mut pk_to_slot = SecondaryMap::new();

        for (s, &(item_idx, dt_raw)) in state.slots.iter().enumerate() {
            let item = prob.instance().item(item_idx);
            let mut buf = item.shape_cd().as_ref().clone();
            let dt_c = wrap_center_x(dt_raw, item, x_base, state.period, &mut buf);
            let pk0 = prob.place_item(SPPlacement {
                item_idx,
                d_transf: translate_x(dt_c, -state.period),
            });
            let pk1 = prob.place_item(SPPlacement {
                item_idx,
                d_transf: dt_c,
            });
            let pk2 = prob.place_item(SPPlacement {
                item_idx,
                d_transf: translate_x(dt_c, state.period),
            });
            slot_item_idx.push(item_idx);
            slot_pks.push([pk0, pk1, pk2]);
            pk_to_slot.insert(pk0, s);
            pk_to_slot.insert(pk1, s);
            pk_to_slot.insert(pk2, s);
        }

        let ct = match existing_ct {
            Some(c) => c.clone(),
            None => PeriodicTracker::new(n, prob.layout(), &slot_pks, &pk_to_slot),
        };

        Ok(Self {
            prob,
            period: state.period,
            pad,
            slot_item_idx,
            slot_pks,
            pk_to_slot,
            ct,
            rng,
            sample_config,
        })
    }

    fn save_state(&self) -> PeriodicState {
        let slots = self
            .slot_pks
            .iter()
            .enumerate()
            .map(|(s, pks)| {
                let dt = self.prob.layout().placed_items()[pks[1]].d_transf();
                (self.slot_item_idx[s], dt)
            })
            .collect();
        PeriodicState {
            period: self.period,
            slots,
        }
    }

    fn sync_from(&mut self, state: &PeriodicState, ct: &PeriodicTracker) {
        debug_assert!((self.period - state.period).abs() < 1e-4);
        let x_base = self.pad + self.period;
        for (s, &(_, target_dt)) in state.slots.iter().enumerate() {
            let cur_dt = self.prob.layout().placed_items()[self.slot_pks[s][1]].d_transf();
            if cur_dt != target_dt {
                self.place_slot_raw(s, target_dt, x_base);
            }
        }
        self.ct = ct.clone();
    }

    fn place_slot_raw(&mut self, slot: usize, dt_raw: DTransformation, x_base: f32) {
        let item_idx = self.slot_item_idx[slot];
        let mut buf = self.prob.instance().item(item_idx).shape_cd().as_ref().clone();
        let dt_c = wrap_center_x(
            dt_raw,
            self.prob.instance().item(item_idx),
            x_base,
            self.period,
            &mut buf,
        );
        let old = self.slot_pks[slot];
        for pk in old {
            self.pk_to_slot.remove(pk);
            self.prob.remove_item(pk);
        }
        let pk0 = self.prob.place_item(SPPlacement {
            item_idx,
            d_transf: translate_x(dt_c, -self.period),
        });
        let pk1 = self.prob.place_item(SPPlacement {
            item_idx,
            d_transf: dt_c,
        });
        let pk2 = self.prob.place_item(SPPlacement {
            item_idx,
            d_transf: translate_x(dt_c, self.period),
        });
        self.slot_pks[slot] = [pk0, pk1, pk2];
        self.pk_to_slot.insert(pk0, slot);
        self.pk_to_slot.insert(pk1, slot);
        self.pk_to_slot.insert(pk2, slot);
    }

    fn move_slot(&mut self, slot: usize, dt_raw: DTransformation) {
        let x_base = self.pad + self.period;
        self.place_slot_raw(slot, dt_raw, x_base);
        self.ct
            .recompute_slot(slot, self.prob.layout(), &self.slot_pks, &self.pk_to_slot);
    }

    fn move_items(&mut self) -> SepStats {
        let mut candidates: Vec<usize> = (0..self.slot_pks.len())
            .filter(|&s| self.ct.get_slot_loss(s) > 0.0)
            .collect();
        candidates.shuffle(&mut self.rng);

        let mut total_moves = 0;
        let mut total_evals = 0;
        let x_base = self.pad + self.period;

        for slot in candidates {
            if self.ct.get_slot_loss(slot) > 0.0 {
                let pks = self.slot_pks[slot];
                let item = self.prob.layout().placed_items()[pks[1]].item();
                let evaluator = PeriodicSepEvaluator::new(
                    self.prob.layout(),
                    item,
                    slot,
                    pks,
                    x_base,
                    self.period,
                    &self.ct,
                    &self.pk_to_slot,
                );
                let (best_sample, n_evals) = periodic_search_placement(
                    self.prob.layout(),
                    item,
                    pks[1],
                    x_base,
                    self.period,
                    evaluator,
                    self.sample_config,
                    &mut self.rng,
                );
                if let Some((new_dt, _)) = best_sample {
                    self.move_slot(slot, new_dt);
                    total_moves += 1;
                }
                total_evals += n_evals;
            }
        }
        SepStats {
            total_moves,
            total_evals,
        }
    }
}

struct PeriodicSeparator {
    periodic_instance: SPInstance,
    master: PeriodicWorker,
    workers: Vec<PeriodicWorker>,
    rng: Xoshiro256PlusPlus,
    config: SeparatorConfig,
    thread_pool: Option<ThreadPool>,
    total_evals: usize,
}

impl PeriodicSeparator {
    fn new(
        periodic_instance: SPInstance,
        state: &PeriodicState,
        pad: f32,
        mut rng: Xoshiro256PlusPlus,
        config: SeparatorConfig,
    ) -> anyhow::Result<Self> {
        let master = PeriodicWorker::from_state(
            periodic_instance.clone(),
            state,
            pad,
            Xoshiro256PlusPlus::seed_from_u64(rng.random()),
            config.sample_config,
            None,
        )?;
        let mut workers = Vec::with_capacity(config.n_workers);
        for _ in 0..config.n_workers {
            workers.push(PeriodicWorker::from_state(
                periodic_instance.clone(),
                state,
                pad,
                Xoshiro256PlusPlus::seed_from_u64(rng.random()),
                config.sample_config,
                Some(&master.ct),
            )?);
        }
        let thread_pool = if cfg!(target_arch = "wasm32") || config.n_workers <= 1 {
            None
        } else {
            Some(
                rayon::ThreadPoolBuilder::new()
                    .num_threads(config.n_workers)
                    .build()
                    .unwrap(),
            )
        };
        Ok(Self {
            periodic_instance,
            master,
            workers,
            rng,
            config,
            thread_pool,
            total_evals: 0,
        })
    }

    fn rollback(&mut self, state: &PeriodicState, ct_snap: Option<&PeriodicTracker>) {
        if (self.master.period - state.period).abs() > 1e-4 {
            let _ = self.rebuild_at_state(state);
            return;
        }
        let x_base = self.master.pad + self.master.period;
        for (s, &(_, dt)) in state.slots.iter().enumerate() {
            self.master.place_slot_raw(s, dt, x_base);
        }
        match ct_snap {
            Some(snap) => self.master.ct.restore_losses_keep_weights(snap),
            None => {
                self.master.ct = PeriodicTracker::new(
                    self.master.slot_pks.len(),
                    self.master.prob.layout(),
                    &self.master.slot_pks,
                    &self.master.pk_to_slot,
                );
            }
        }
    }

    fn rebuild_at_state(&mut self, state: &PeriodicState) -> anyhow::Result<()> {
        let pad = self.master.pad;
        self.master = PeriodicWorker::from_state(
            self.periodic_instance.clone(),
            state,
            pad,
            Xoshiro256PlusPlus::seed_from_u64(self.rng.random()),
            self.config.sample_config,
            None,
        )?;
        for w in &mut self.workers {
            *w = PeriodicWorker::from_state(
                self.periodic_instance.clone(),
                state,
                pad,
                Xoshiro256PlusPlus::seed_from_u64(self.rng.random()),
                self.config.sample_config,
                Some(&self.master.ct),
            )?;
        }
        Ok(())
    }

    fn change_period(&mut self, new_period: f32, cut_phase: Option<f32>) -> anyhow::Result<()> {
        let old_p = self.master.period;
        let pad = self.master.pad;
        let old_base = pad + old_p;
        let new_base = pad + new_period;
        let ratio = new_period / old_p;
        let delta = new_period - old_p;

        let old_state = self.master.save_state();
        let new_slots = old_state
            .slots
            .iter()
            .map(|&(item_idx, dt)| {
                let item = self.master.prob.instance().item(item_idx);
                let mut buf = item.shape_cd().as_ref().clone();
                let bbox = buf
                    .transform_from(item.shape_cd().as_ref(), &dt.compose())
                    .bbox();
                let cx = 0.5 * (bbox.x_min + bbox.x_max);
                let x_rel = (cx - old_base).rem_euclid(old_p);
                let new_x_rel = match cut_phase {
                    None => x_rel * ratio,
                    Some(phi) => {
                        // Exact distortion-free single-cut torus compression at phase `phi`:
                        // removes a `|delta|` strip at `phi` while keeping every pairwise distance
                        // outside `[phi, phi + |delta|)` 100% unchanged!
                        let d = (x_rel - phi).rem_euclid(old_p);
                        (phi + (d + delta).max(0.0)).rem_euclid(new_period)
                    }
                };
                let new_cx = new_base + new_x_rel;
                let dx = new_cx - cx;
                (item_idx, translate_x(dt, dx))
            })
            .collect();

        let new_state = PeriodicState {
            period: new_period,
            slots: new_slots,
        };
        self.rebuild_at_state(&new_state)
    }

    fn move_items_multi(&mut self) -> SepStats {
        if self.workers.len() <= 1 {
            return self.master.move_items();
        }
        let master_state = self.master.save_state();
        let master_ct = &self.master.ct;
        let mut run = || -> SepStats {
            self.workers
                .par_iter_mut()
                .map(|w| {
                    w.sync_from(&master_state, master_ct);
                    w.move_items()
                })
                .sum()
        };
        let stats = match self.thread_pool.as_mut() {
            Some(pool) => pool.install(&mut run),
            None => run(),
        };
        let best_idx = self
            .workers
            .iter()
            .enumerate()
            .min_by_key(|(_, w)| OrderedFloat(w.ct.get_total_weighted_loss()))
            .map(|(i, _)| i)
            .unwrap();
        let best_state = self.workers[best_idx].save_state();
        let best_ct = self.workers[best_idx].ct.clone();
        self.master.sync_from(&best_state, &best_ct);
        stats
    }

    fn separate(&mut self, term: &impl Terminator) -> (PeriodicState, PeriodicTracker) {
        let mut min_loss_sol = (self.master.save_state(), self.master.ct.clone());
        let mut min_loss = self.master.ct.get_total_loss();
        if min_loss == 0.0 {
            return min_loss_sol;
        }
        let mut n_strikes = 0;
        let mut sep_stats = SepStats {
            total_moves: 0,
            total_evals: 0,
        };

        'outer: while n_strikes < self.config.strike_limit && !term.kill() {
            let mut n_iter_no_imprv = 0;
            let init_strike_loss = self.master.ct.get_total_loss();

            while n_iter_no_imprv < self.config.iter_no_imprv_limit && !term.kill() {
                sep_stats += self.move_items_multi();
                let loss = self.master.ct.get_total_loss();
                if loss == 0.0 {
                    min_loss_sol = (self.master.save_state(), self.master.ct.clone());
                    break 'outer;
                } else if loss < min_loss {
                    if loss < min_loss * 0.98 {
                        n_iter_no_imprv = 0;
                    }
                    min_loss_sol = (self.master.save_state(), self.master.ct.clone());
                    min_loss = loss;
                } else {
                    n_iter_no_imprv += 1;
                }
                self.master.ct.update_weights();
            }

            if init_strike_loss * 0.98 <= min_loss {
                n_strikes += 1;
            } else {
                n_strikes = 0;
            }
            self.rollback(&min_loss_sol.0, Some(&min_loss_sol.1));
        }

        self.total_evals += sep_stats.total_evals;
        min_loss_sol
    }
}

fn disrupt_periodic(sep: &mut PeriodicSeparator, config: &ExplorationConfig) {
    let n = sep.master.slot_pks.len();
    if n < 2 {
        return;
    }
    let total_ch: f32 = (0..n)
        .map(|s| {
            let pk = sep.master.slot_pks[s][1];
            sep.master.prob.layout().placed_items()[pk]
                .shape()
                .surrogate()
                .convex_hull_area
        })
        .sum();
    let cutoff_area = total_ch * config.large_item_ch_area_cutoff_percentile;
    let mut areas: Vec<f32> = (0..n)
        .map(|s| {
            let pk = sep.master.slot_pks[s][1];
            sep.master.prob.layout().placed_items()[pk]
                .shape()
                .surrogate()
                .convex_hull_area
        })
        .collect();
    areas.sort_by_key(|&a| Reverse(OrderedFloat(a)));
    let mut cum = 0.0;
    let mut ch_cutoff = 0.0;
    for a in areas {
        cum += a;
        if cum > cutoff_area {
            ch_cutoff = a;
            break;
        }
    }

    let large: Vec<usize> = (0..n)
        .filter(|&s| {
            let pk = sep.master.slot_pks[s][1];
            sep.master.prob.layout().placed_items()[pk]
                .shape()
                .surrogate()
                .convex_hull_area
                >= ch_cutoff
        })
        .collect();

    let s1 = *large.choose(&mut sep.rng).unwrap_or(&0);
    let pi1_shape = sep.master.prob.layout().placed_items()[sep.master.slot_pks[s1][1]]
        .shape()
        .clone();
    let s2 = large
        .iter()
        .copied()
        .filter(|&s| {
            let sh = sep.master.prob.layout().placed_items()[sep.master.slot_pks[s][1]].shape();
            s != s1
                && !approx_eq!(f32, sh.area(), pi1_shape.area(), epsilon = pi1_shape.area() * 0.01)
                && !approx_eq!(
                    f32,
                    sh.diameter(),
                    pi1_shape.diameter(),
                    epsilon = pi1_shape.diameter() * 0.01
                )
        })
        .choose(&mut sep.rng)
        .or_else(|| (0..n).filter(|&s| s != s1).choose(&mut sep.rng))
        .unwrap();

    let pk1 = sep.master.slot_pks[s1][1];
    let pk2 = sep.master.slot_pks[s2][1];
    let dt1_old = sep.master.prob.layout().placed_items()[pk1].d_transf();
    let dt2_old = sep.master.prob.layout().placed_items()[pk2].d_transf();
    let item1 = sep.master.prob.instance().item(sep.master.slot_item_idx[s1]).clone();
    let item2 = sep.master.prob.instance().item(sep.master.slot_item_idx[s2]).clone();
    let dt1_new = convert_sample_to_closest_feasible(dt2_old, &item1);
    let dt2_new = convert_sample_to_closest_feasible(dt1_old, &item2);

    sep.master.move_slot(s1, dt1_new);
    sep.master.move_slot(s2, dt2_new);

    // Move slots whose POI is practically contained in s1 or s2 after the swap
    for &(moved_s, other_s, dt_o, dt_n) in &[(s1, s2, dt1_old, dt1_new), (s2, s1, dt2_old, dt2_new)] {
        let conv = dt_n.compose().inverse().transform(&dt_o.compose());
        let pk_c = sep.master.slot_pks[moved_s][1];
        let pi_c_shape = sep.master.prob.layout().placed_items()[pk_c].shape().clone();
        let mut collector = BasicHazardCollector::new();
        sep.master
            .prob
            .layout()
            .cde()
            .collect_poly_collisions(&pi_c_shape, &NoFilter, &mut collector);
        let contained_slots: Vec<usize> = collector
            .iter()
            .filter_map(|(_, he)| match he {
                BasicHazardEntity::PlacedItem { pk, .. } => Some(sep.master.pk_to_slot[*pk]),
                _ => None,
            })
            .filter(|&cs| cs != moved_s && cs != other_s)
            .unique()
            .filter(|&cs| {
                let poi = sep.master.prob.layout().placed_items()[sep.master.slot_pks[cs][1]]
                    .shape()
                    .poi();
                pi_c_shape.collides_with(&poi.center)
            })
            .collect();
        for cs in contained_slots {
            let cur_dt = sep.master.prob.layout().placed_items()[sep.master.slot_pks[cs][1]].d_transf();
            let it = sep.master.prob.instance().item(sep.master.slot_item_idx[cs]).clone();
            let cand = cur_dt.compose().transform(&conv).decompose();
            let feas = convert_sample_to_closest_feasible(cand, &it);
            sep.master.move_slot(cs, feas);
        }
    }
}

fn periodic_lower_bound(orig_instance: &SPInstance, inner_height: f32) -> f32 {
    const REL_TOL: f32 = 1e-6;
    let area: f64 = orig_instance
        .items
        .iter()
        .map(|(item, qty)| f64::from(item.shape_cd().area()) * *qty as f64)
        .sum();
    let mut lb = (area / f64::from(inner_height)) as f32 * (1.0 - REL_TOL);
    for (item, _) in &orig_instance.items {
        let rotations = match item.allowed_orientations().rotations() {
            RotationRange::None => &[0.0][..],
            RotationRange::Discrete(r) => r.as_slice(),
            RotationRange::Continuous => continue,
        };
        let mut shape = item.shape_cd().as_ref().clone();
        let min_w = rotations
            .iter()
            .filter_map(|&r| {
                let bb = shape
                    .transform_from(item.shape_cd().as_ref(), &Transformation::from_rotation(r))
                    .bbox();
                (bb.height() <= inner_height * (1.0 + 1e-4)).then_some(bb.width())
            })
            .fold(f32::INFINITY, f32::min);
        if min_w.is_finite() {
            lb = lb.max(min_w * (1.0 - REL_TOL));
        }
    }
    lb
}

/// Optimize a strip-packing instance under exact Periodic-X (`x mod P`) boundary conditions.
///
/// If `init_periodic_sol` is `Some((init_period, shifted_sol))`, `shifted_sol` must be an
/// `SPSolution` on `orig_instance` where every placed item was shifted right by `+pad` (using
/// the exact `pad = max_item_diameter(orig_instance) + 20.0`).
pub fn periodic_pad(orig_instance: &SPInstance) -> f32 {
    let max_diam = orig_instance
        .items
        .iter()
        .map(|(item, _)| item.shape_cd().diameter())
        .fold(0.0_f32, f32::max);
    max_diam + 20.0
}

pub fn optimize_periodic(
    orig_instance: SPInstance,
    periodic_instance: SPInstance,
    mut rng: Xoshiro256PlusPlus,
    sol_listener: &mut impl SolutionListener,
    terminator: &mut impl Terminator,
    expl_config: &ExplorationConfig,
    cmpr_config: &CompressionConfig,
    init_periodic: Option<(f32, &SPSolution)>,
) -> anyhow::Result<PeriodicResult> {
    let mut next_rng = || Xoshiro256PlusPlus::seed_from_u64(rng.next_u64());
    let pad = periodic_pad(&orig_instance);

    let area_one: f64 = orig_instance
        .items
        .iter()
        .map(|(item, qty)| f64::from(item.shape_cd().area()) * *qty as f64)
        .sum();

    // 1. Build guaranteed-feasible initial periodic state
    let mut init_state = match init_periodic {
        None => {
            let builder = LBFBuilder::new(
                orig_instance.clone(),
                next_rng(),
                crate::consts::LBF_SAMPLE_CONFIG,
            )?
            .construct()?;
            let mut min_x = f32::INFINITY;
            let mut max_x = f32::NEG_INFINITY;
            for pi in builder.prob.layout().placed_items().values() {
                let bb = pi.shape().bbox();
                min_x = min_x.min(bb.x_min);
                max_x = max_x.max(bb.x_max);
            }
            let span = if min_x.is_finite() && max_x.is_finite() {
                (max_x - min_x).max(builder.prob.strip_width())
            } else {
                min_x = 0.0;
                builder.prob.strip_width()
            };
            let p0 = span + 12.0;
            let shift = pad + p0 + 6.0 - min_x;
            let slots = builder
                .prob
                .layout()
                .placed_items()
                .values()
                .map(|pi| (pi.item().idx(), translate_x(pi.d_transf(), shift)))
                .collect();
            PeriodicState { period: p0, slots }
        }
        Some((p_init, shifted_sol)) => {
            let mut prob0 = SPProblem::new(orig_instance.clone())?;
            prob0.restore(shifted_sol);
            // Items in shifted_sol are already shifted by +pad; add +p_init to land in Center [pad+P, pad+2P)
            let slots = prob0
                .layout()
                .placed_items()
                .values()
                .map(|pi| (pi.item().idx(), translate_x(pi.d_transf(), p_init)))
                .collect();
            PeriodicState {
                period: p_init,
                slots,
            }
        }
    };

    let mut sep = PeriodicSeparator::new(
        periodic_instance.clone(),
        &init_state,
        pad,
        next_rng(),
        expl_config.separator_config,
    )?;

    // Cold-start feasibility recovery: if LBFBuilder had residual overlap or wide pieces,
    // widen period and run brief separation instead of aborting the entire run!
    if init_periodic.is_none() && sep.master.ct.get_total_loss() > 0.0 {
        for _ in 0..8 {
            if sep.master.ct.get_total_loss() == 0.0 {
                break;
            }
            let old_p = init_state.period;
            let new_p = (old_p * 1.15).max(old_p + 25.0);
            let old_base = pad + old_p;
            let new_base = pad + new_p;
            let scale = new_p / old_p.max(1.0);
            for (item_idx, dt) in &mut init_state.slots {
                let item = orig_instance.item(*item_idx);
                let mut buf = item.shape_cd().as_ref().clone();
                let bb = buf.transform_from(item.shape_cd().as_ref(), &dt.compose()).bbox();
                let cx = 0.5 * (bb.x_min + bb.x_max);
                let x_rel = (cx - old_base).rem_euclid(old_p);
                let new_cx = new_base + x_rel * scale;
                *dt = translate_x(*dt, new_cx - cx);
            }
            init_state.period = new_p;
            sep = PeriodicSeparator::new(
                periodic_instance.clone(),
                &init_state,
                pad,
                next_rng(),
                expl_config.separator_config,
            )?;
            if sep.master.ct.get_total_loss() > 0.0 {
                terminator.new_timeout(std::time::Duration::from_secs(2));
                let (cand_s, cand_ct) = sep.separate(terminator);
                init_state = cand_s;
                if cand_ct.get_total_loss() == 0.0 {
                    break;
                }
            }
        }
    }

    let init_loss = sep.master.ct.get_total_loss();
    if init_loss > 0.0 {
        anyhow::bail!(
            "Initial periodic solution is infeasible (periodic collision loss {init_loss})"
        );
    }

    let inner_height = sep.master.prob.layout().container().outer_cd().bbox().height();
    let period_lb = periodic_lower_bound(&orig_instance, inner_height);

    // 2. Exploration Phase on Torus-X
    sol_listener.report_phase(OptimizationPhase::Exploration);
    terminator.new_timeout(expl_config.time_limit);

    let mut current_p = init_state.period;
    let mut best_state = sep.master.save_state();
    let mut infeas_pool: Vec<(PeriodicState, f32)> = vec![];

    info!(
        "[PER-EXPL] start P={:.3} (dens={:.3}%, lb={:.3})",
        current_p,
        (area_one / (f64::from(current_p) * f64::from(inner_height))) * 100.0,
        period_lb
    );

    while !terminator.kill() {
        let (local_state, local_ct) = sep.separate(terminator);
        let total_loss = local_ct.get_total_loss();

        if total_loss == 0.0 {
            if current_p < best_state.period {
                best_state = local_state.clone();
                debug!(
                    "[PER-EXPL] feasible P={:.3} (dens={:.3}%)",
                    current_p,
                    (area_one / (f64::from(current_p) * f64::from(inner_height))) * 100.0
                );
            }
            let next_p = current_p * (1.0 - expl_config.shrink_step);
            if next_p < period_lb || next_p >= current_p {
                break;
            }
            if sep.change_period(next_p, None).is_err() {
                break;
            }
            current_p = next_p;
            infeas_pool.clear();
        } else {
            match infeas_pool.binary_search_by(|(_, l)| l.partial_cmp(&total_loss).unwrap()) {
                Ok(idx) | Err(idx) => infeas_pool.insert(idx, (local_state, total_loss)),
            }
            if infeas_pool.len() >= expl_config.max_conseq_failed_attempts.unwrap_or(usize::MAX) {
                break;
            }
            let dist = Normal::new(0.0, expl_config.solution_pool_distribution_stddev).unwrap();
            let sample = dist.sample(&mut sep.rng).abs().min(0.999);
            let idx = (sample * infeas_pool.len() as f32) as usize;
            let chosen = infeas_pool[idx].0.clone();
            sep.rollback(&chosen, None);
            disrupt_periodic(&mut sep, expl_config);
        }
    }

    // 3. Compression Phase on Torus-X (with adaptive FailureBased recover support!)
    sol_listener.report_phase(OptimizationPhase::Compression);
    terminator.new_timeout(cmpr_config.time_limit);

    let mut cmpr_sep = PeriodicSeparator::new(
        periodic_instance,
        &best_state,
        pad,
        next_rng(),
        cmpr_config.separator_config,
    )?;

    let start_c = Instant::now();
    let mut n_failed: i32 = 0;
    let mut attempt_idx: usize = 0;

    let step_fn = |nf: i32| -> f32 {
        match cmpr_config.shrink_decay {
            ShrinkDecayStrategy::TimeBased => {
                let range = cmpr_config.shrink_range.1 - cmpr_config.shrink_range.0;
                let ratio = start_c.elapsed().as_secs_f32()
                    / cmpr_config.time_limit.as_secs_f32().max(1e-3);
                cmpr_config.shrink_range.0 + ratio * range
            }
            ShrinkDecayStrategy::FailureBased(r) => {
                let s = cmpr_config.shrink_range.0 * r.powi(nf);
                if cmpr_config.recover > 0 {
                    s.clamp(cmpr_config.shrink_range.1, 0.02)
                } else {
                    s
                }
            }
        }
    };

    while !terminator.kill() {
        let step = step_fn(n_failed);
        if step < cmpr_config.shrink_range.1 {
            break;
        }
        let next_p = best_state.period * (1.0 - step);
        if next_p < period_lb || next_p >= best_state.period {
            break;
        }
        if cmpr_sep.rebuild_at_state(&best_state).is_err() {
            break;
        }
        let cut = if attempt_idx % 2 == 0 {
            None
        } else {
            Some(cmpr_sep.rng.random_range(0.0..best_state.period))
        };
        attempt_idx += 1;
        if cmpr_sep.change_period(next_p, cut).is_err() {
            break;
        }
        let (cand_state, cand_ct) = cmpr_sep.separate(terminator);
        if cand_ct.get_total_loss() == 0.0 {
            best_state = cand_state;
            if step < 0.02 {
                n_failed -= cmpr_config.recover;
            }
        } else if cmpr_config.recover == 0 || step > cmpr_config.shrink_range.1 {
            n_failed += 1;
        }
    }

    // 4. Export primary items onto orig_instance shifted by (+pad, 0) in [0, best_P + 2*pad]
    let best_p = best_state.period;
    let mut export_prob = SPProblem::new(orig_instance)?;
    export_prob.change_strip_width(best_p + 2.0 * pad)?;
    for &(item_idx, dt_center) in &best_state.slots {
        // Center copy lives in [pad + best_p, pad + 2*best_p) -> shift by -best_p into [pad, pad + best_p)
        export_prob.place_item(SPPlacement {
            item_idx,
            d_transf: translate_x(dt_center, -best_p),
        });
    }
    let density = (area_one / (f64::from(best_p) * f64::from(inner_height))) as f32;

    Ok(PeriodicResult {
        period: best_p,
        pad,
        density,
        export_sol: export_prob.save(),
    })
}

// ============================================================================
// Pinned-Core End-Cap Flattener (zero seam loss against Periodic-X interior!)
// ============================================================================

struct PinnedCapEvaluator<'a> {
    inner: SeparationEvaluator<'a>,
    item: &'a Item,
    free_x_min: f32,
    shape_buf: SPolygon,
}

impl<'a> PinnedCapEvaluator<'a> {
    fn new(layout: &'a Layout, item: &'a Item, pk: PItemKey, ct: &'a CollisionTracker, free_x_min: f32) -> Self {
        Self {
            inner: SeparationEvaluator::new(layout, item, pk, ct),
            item,
            free_x_min,
            shape_buf: item.shape_cd().as_ref().clone(),
        }
    }
}

impl<'a> SampleEvaluator for PinnedCapEvaluator<'a> {
    fn evaluate_sample(&mut self, dt: DTransformation, upper_bound: Option<SampleEval>) -> SampleEval {
        if self.free_x_min > 0.0 {
            let bb = self
                .shape_buf
                .transform_from(self.item.shape_cd().as_ref(), &dt.compose())
                .bbox();
            if bb.x_min < self.free_x_min {
                return SampleEval::Invalid;
            }
        }
        self.inner.evaluate_sample(dt, upper_bound)
    }

    fn n_evals(&self) -> usize {
        self.inner.n_evals()
    }
}

struct PinnedCapWorker {
    prob: SPProblem,
    ct: CollisionTracker,
    pinned: SecondaryMap<PItemKey, ()>,
    free_x_min: f32,
    rng: Xoshiro256PlusPlus,
    sample_config: SampleConfig,
}

impl PinnedCapWorker {
    fn load(&mut self, sol: &SPSolution, ct: &CollisionTracker) {
        self.prob.restore(sol);
        self.ct = ct.clone();
    }

    fn move_items(&mut self) -> SepStats {
        let mut candidates: Vec<PItemKey> = self
            .prob
            .layout()
            .placed_items()
            .keys()
            .filter(|pk| !self.pinned.contains_key(*pk) && self.ct.get_loss(*pk) > 0.0)
            .collect();
        candidates.shuffle(&mut self.rng);

        let mut total_moves = 0;
        let mut total_evals = 0;

        for pk in candidates {
            if self.ct.get_loss(pk) > 0.0 {
                let item = self.prob.layout().placed_items()[pk].item();
                let evaluator =
                    PinnedCapEvaluator::new(self.prob.layout(), item, pk, &self.ct, self.free_x_min);
                let (best_sample, n_evals) = search_placement(
                    self.prob.layout(),
                    item,
                    Some(pk),
                    evaluator,
                    self.sample_config,
                    &mut self.rng,
                );
                if let Some((new_dt, _)) = best_sample {
                    let old_pl = self.prob.remove_item(pk);
                    let new_pk = self.prob.place_item(SPPlacement {
                        d_transf: new_dt,
                        item_idx: old_pl.item_idx,
                    });
                    self.ct.register_item_move(self.prob.layout(), pk, new_pk);
                    total_moves += 1;
                }
                total_evals += n_evals;
            }
        }
        SepStats {
            total_moves,
            total_evals,
        }
    }
}

struct PinnedCapSeparator {
    prob: SPProblem,
    ct: CollisionTracker,
    pinned: SecondaryMap<PItemKey, ()>,
    pinned_max_x: f32,
    free_x_min: f32,
    workers: Vec<PinnedCapWorker>,
    rng: Xoshiro256PlusPlus,
    config: SeparatorConfig,
    thread_pool: Option<ThreadPool>,
}

impl PinnedCapSeparator {
    fn new(
        prob: SPProblem,
        pinned: SecondaryMap<PItemKey, ()>,
        free_x_min: f32,
        mut rng: Xoshiro256PlusPlus,
        config: SeparatorConfig,
    ) -> Self {
        let ct = CollisionTracker::new(prob.layout());
        let pinned_max_x = prob
            .layout()
            .placed_items()
            .iter()
            .filter(|(pk, _)| pinned.contains_key(*pk))
            .map(|(_, pi)| pi.shape().bbox().x_max)
            .fold(0.0_f32, f32::max);
        let workers = (0..config.n_workers)
            .map(|_| PinnedCapWorker {
                prob: prob.clone(),
                ct: ct.clone(),
                pinned: pinned.clone(),
                free_x_min,
                rng: Xoshiro256PlusPlus::seed_from_u64(rng.random()),
                sample_config: config.sample_config,
            })
            .collect();
        let thread_pool = if cfg!(target_arch = "wasm32") || config.n_workers <= 1 {
            None
        } else {
            Some(
                rayon::ThreadPoolBuilder::new()
                    .num_threads(config.n_workers)
                    .build()
                    .unwrap(),
            )
        };
        Self {
            prob,
            ct,
            pinned,
            pinned_max_x,
            free_x_min,
            workers,
            rng,
            config,
            thread_pool,
        }
    }

    fn rollback(&mut self, sol: &SPSolution, ots: Option<&CTSnapshot>) {
        self.prob.restore(sol);
        match ots {
            Some(snap) => self.ct.restore_but_keep_weights(snap, self.prob.layout()),
            None => self.ct = CollisionTracker::new(self.prob.layout()),
        }
    }

    fn change_strip_width(&mut self, new_width: f32, split_pos: Option<f32>) -> anyhow::Result<()> {
        if new_width <= self.pinned_max_x.max(self.free_x_min) + 1.0 {
            anyhow::bail!("new_width would clip pinned core");
        }
        let old_width = self.prob.strip_width();
        let delta = new_width - old_width;
        let lo = self.pinned_max_x.max(self.free_x_min);
        let split = split_pos.unwrap_or_else(|| 0.5 * (lo + old_width));

        // Shift ONLY non-pinned (free cap) items right of `split`, never crossing `free_x_min`!
        let to_shift: Vec<(PItemKey, DTransformation, f32)> = self
            .prob
            .layout()
            .placed_items()
            .iter()
            .filter(|(pk, pi)| !self.pinned.contains_key(*pk) && pi.shape().centroid().0 > split)
            .map(|(pk, pi)| (pk, pi.d_transf(), pi.shape().bbox().x_min))
            .collect();

        self.prob.change_strip_width(new_width)?;
        for (pk, dt, cur_x_min) in to_shift {
            let safe_delta = if self.free_x_min > 0.0 && delta < 0.0 {
                delta.max(self.free_x_min - cur_x_min).min(0.0)
            } else {
                delta
            };
            if safe_delta.abs() > 1e-6 {
                let shifted = dt.compose().translate((safe_delta, 0.0)).decompose();
                let pl = self.prob.remove_item(pk);
                self.prob.place_item(SPPlacement {
                    item_idx: pl.item_idx,
                    d_transf: shifted,
                });
            }
        }
        self.ct = CollisionTracker::new(self.prob.layout());
        for w in &mut self.workers {
            *w = PinnedCapWorker {
                prob: self.prob.clone(),
                ct: self.ct.clone(),
                pinned: self.pinned.clone(),
                free_x_min: self.free_x_min,
                rng: Xoshiro256PlusPlus::seed_from_u64(self.rng.random()),
                sample_config: self.config.sample_config,
            };
        }
        Ok(())
    }

    fn move_items_multi(&mut self) -> SepStats {
        if self.workers.len() <= 1 {
            let mut w = PinnedCapWorker {
                prob: self.prob.clone(),
                ct: self.ct.clone(),
                pinned: self.pinned.clone(),
                free_x_min: self.free_x_min,
                rng: Xoshiro256PlusPlus::seed_from_u64(self.rng.random()),
                sample_config: self.config.sample_config,
            };
            let st = w.move_items();
            self.prob = w.prob;
            self.ct = w.ct;
            return st;
        }
        let master_sol = self.prob.save();
        let master_ct = &self.ct;
        let mut run = || -> SepStats {
            self.workers
                .par_iter_mut()
                .map(|w| {
                    w.load(&master_sol, master_ct);
                    w.move_items()
                })
                .sum()
        };
        let stats = match self.thread_pool.as_mut() {
            Some(pool) => pool.install(&mut run),
            None => run(),
        };
        let (best_sol, best_ct) = self
            .workers
            .iter()
            .min_by_key(|w| OrderedFloat(w.ct.get_total_weighted_loss()))
            .map(|w| (w.prob.save(), w.ct.clone()))
            .unwrap();
        self.prob.restore(&best_sol);
        self.ct = best_ct;
        stats
    }

    fn separate(&mut self, term: &impl Terminator) -> (SPSolution, CTSnapshot) {
        let mut min_sol = (self.prob.save(), self.ct.save());
        let mut min_loss = self.ct.get_total_loss();
        if min_loss == 0.0 {
            return min_sol;
        }
        let mut n_strikes = 0;
        'outer: while n_strikes < self.config.strike_limit && !term.kill() {
            let mut n_no_imprv = 0;
            let init_loss = self.ct.get_total_loss();
            while n_no_imprv < self.config.iter_no_imprv_limit && !term.kill() {
                self.move_items_multi();
                let loss = self.ct.get_total_loss();
                if loss == 0.0 {
                    min_sol = (self.prob.save(), self.ct.save());
                    break 'outer;
                } else if loss < min_loss {
                    if loss < min_loss * 0.98 {
                        n_no_imprv = 0;
                    }
                    min_sol = (self.prob.save(), self.ct.save());
                    min_loss = loss;
                } else {
                    n_no_imprv += 1;
                }
                self.ct.update_weights();
            }
            if init_loss * 0.98 <= min_loss {
                n_strikes += 1;
            } else {
                n_strikes = 0;
            }
            self.rollback(&min_sol.0, Some(&min_sol.1));
        }
        min_sol
    }
}

/// Flatten a free end-cap while keeping the first `pin_first_n` placements BIT-FOR-BIT immovable.
/// `placements` must contain the pinned interior copy FIRST (`0..pin_first_n`), followed by
/// the free end-cap items (`pin_first_n..`).
pub fn optimize_pinned_cap(
    instance: SPInstance,
    init_width: f32,
    placements: Vec<SPPlacement>,
    pin_first_n: usize,
    free_x_min: f32,
    mut rng: Xoshiro256PlusPlus,
    sol_listener: &mut impl SolutionListener,
    terminator: &mut impl Terminator,
    expl_config: &ExplorationConfig,
    cmpr_config: &CompressionConfig,
) -> anyhow::Result<SPSolution> {
    if pin_first_n == 0 || pin_first_n >= placements.len() {
        anyhow::bail!(
            "pin_first_n ({pin_first_n}) must be in 1..{}",
            placements.len()
        );
    }

    let mut prob = SPProblem::new(instance)?;
    prob.change_strip_width(init_width)?;
    let mut pinned = SecondaryMap::new();
    for (idx, pl) in placements.into_iter().enumerate() {
        let pk = prob.place_item(pl);
        if idx < pin_first_n {
            pinned.insert(pk, ());
        } else if free_x_min > 0.0 {
            let x0 = prob.layout().placed_items()[pk].shape().bbox().x_min;
            if x0 < free_x_min - 1e-2 {
                anyhow::bail!(
                    "Initial free item {idx} violates free_x_min ({x0:.3} < {free_x_min:.3})"
                );
            }
        }
    }

    let init_ct = CollisionTracker::new(prob.layout());
    let init_loss = init_ct.get_total_loss();
    if init_loss > 0.0 {
        anyhow::bail!("Initial pinned-cap layout is infeasible (loss {init_loss})");
    }

    let mut best_sol = prob.save();
    let mut next_rng = || Xoshiro256PlusPlus::seed_from_u64(rng.next_u64());

    // Optional short exploration phase (shrinks right wall while keeping pinned core fixed!)
    if !expl_config.time_limit.is_zero() {
        sol_listener.report_phase(OptimizationPhase::Exploration);
        terminator.new_timeout(expl_config.time_limit);
        let mut sep = PinnedCapSeparator::new(
            prob.clone(),
            pinned.clone(),
            free_x_min,
            next_rng(),
            expl_config.separator_config,
        );
        let mut cur_w = best_sol.strip_width();
        let mut fails = 0usize;
        while !terminator.kill() {
            let next_w = cur_w * (1.0 - expl_config.shrink_step);
            if next_w <= sep.pinned_max_x.max(free_x_min) + 1.0 || next_w >= cur_w {
                break;
            }
            if sep.change_strip_width(next_w, None).is_err() {
                break;
            }
            let (cand, ct_snap) = sep.separate(terminator);
            if ct_snap.get_total_loss() == 0.0 {
                best_sol = cand;
                cur_w = next_w;
                fails = 0;
            } else {
                fails += 1;
                if fails >= expl_config.max_conseq_failed_attempts.unwrap_or(8) {
                    break;
                }
                if sep.change_strip_width(best_sol.strip_width(), None).is_err() {
                    break;
                }
                sep.rollback(&best_sol, None);
                // Small random kick on two free items (only if swap respects free_x_min!)
                let free_pks: Vec<PItemKey> = sep
                    .prob
                    .layout()
                    .placed_items()
                    .keys()
                    .filter(|pk| !sep.pinned.contains_key(*pk))
                    .collect();
                if free_pks.len() >= 2 {
                    let pk1 = *free_pks.choose(&mut sep.rng).unwrap();
                    let pk2 = *free_pks
                        .iter()
                        .filter(|&&pk| pk != pk1)
                        .choose(&mut sep.rng)
                        .unwrap();
                    let dt1 = sep.prob.layout().placed_items()[pk1].d_transf();
                    let dt2 = sep.prob.layout().placed_items()[pk2].d_transf();
                    let it1 = sep.prob.layout().placed_items()[pk1].item().clone();
                    let it2 = sep.prob.layout().placed_items()[pk2].item().clone();
                    let d1n = convert_sample_to_closest_feasible(dt2, &it1);
                    let d2n = convert_sample_to_closest_feasible(dt1, &it2);
                    let mut b1 = it1.shape_cd().as_ref().clone();
                    let mut b2 = it2.shape_cd().as_ref().clone();
                    let x1_ok = b1.transform_from(it1.shape_cd().as_ref(), &d1n.compose()).bbox().x_min >= free_x_min;
                    let x2_ok = b2.transform_from(it2.shape_cd().as_ref(), &d2n.compose()).bbox().x_min >= free_x_min;
                    if x1_ok && x2_ok {
                        let p1 = sep.prob.remove_item(pk1);
                        sep.prob.place_item(SPPlacement { item_idx: p1.item_idx, d_transf: d1n });
                        let p2 = sep.prob.remove_item(pk2);
                        sep.prob.place_item(SPPlacement { item_idx: p2.item_idx, d_transf: d2n });
                        sep.ct = CollisionTracker::new(sep.prob.layout());
                    }
                }
            }
        }
    }

    // Main Compression Phase (adaptive FailureBased recover, random split right of pinned core!)
    sol_listener.report_phase(OptimizationPhase::Compression);
    terminator.new_timeout(cmpr_config.time_limit);

    let mut cmpr_prob = prob;
    cmpr_prob.restore(&best_sol);
    let mut cmpr_sep = PinnedCapSeparator::new(
        cmpr_prob,
        pinned,
        free_x_min,
        next_rng(),
        cmpr_config.separator_config,
    );

    let start_c = Instant::now();
    let mut n_failed: i32 = 0;
    let step_fn = |nf: i32| -> f32 {
        match cmpr_config.shrink_decay {
            ShrinkDecayStrategy::TimeBased => {
                let range = cmpr_config.shrink_range.1 - cmpr_config.shrink_range.0;
                let ratio = start_c.elapsed().as_secs_f32()
                    / cmpr_config.time_limit.as_secs_f32().max(1e-3);
                cmpr_config.shrink_range.0 + ratio * range
            }
            ShrinkDecayStrategy::FailureBased(r) => {
                let s = cmpr_config.shrink_range.0 * r.powi(nf);
                if cmpr_config.recover > 0 {
                    s.clamp(cmpr_config.shrink_range.1, 0.02)
                } else {
                    s
                }
            }
        }
    };

    while !terminator.kill() {
        let step = step_fn(n_failed);
        if step < cmpr_config.shrink_range.1 {
            break;
        }
        let cur_w = best_sol.strip_width();
        let next_w = cur_w * (1.0 - step);
        if next_w <= cmpr_sep.pinned_max_x + 1.0 || next_w >= cur_w {
            break;
        }
        if cmpr_sep.change_strip_width(cur_w, None).is_err() {
            break;
        }
        cmpr_sep.rollback(&best_sol, None);
        let lo = cmpr_sep.pinned_max_x.min(cur_w - 1e-3);
        let split = cmpr_sep.rng.random_range(lo..cur_w);
        if cmpr_sep.change_strip_width(next_w, Some(split)).is_err() {
            break;
        }
        let (cand, ct_snap) = cmpr_sep.separate(terminator);
        if ct_snap.get_total_loss() == 0.0 {
            best_sol = cand;
            if step < 0.02 {
                n_failed -= cmpr_config.recover;
            }
        } else if cmpr_config.recover == 0 || step > cmpr_config.shrink_range.1 {
            n_failed += 1;
        }
    }

    Ok(best_sol)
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
    use std::time::Duration;

    #[test]
    fn test_periodic_l_shapes_interlock_seamlessly() {
        // Two complementary L-shapes in a strip of height 120; periodically they pack tighter
        // than flat walls with ZERO overlap across all 3 periodic copies!
        let l_shape = vec![
            (0.0, 0.0),
            (60.0, 0.0),
            (60.0, 30.0),
            (30.0, 30.0),
            (30.0, 60.0),
            (0.0, 60.0),
        ];
        let mk_inst = |mult: u64| ExtSPInstance {
            name: "test_per".to_string(),
            min_item_separation: 1.0,
            strip_height: 126.0,
            items: vec![ExtItem {
                base: BaseItem {
                    id: 0,
                    orientation: ExtOrientation {
                        rotation: ExtRotation::Discrete {
                            angles: vec![0.0, 90.0, 180.0, 270.0],
                        },
                        reflection_axes: vec![],
                    },
                    shape: ExtShape::SimplePolygon(ExtSPolygon(l_shape.clone())),
                    min_quality: None,
                },
                demand: 4 * mult,
            }],
        };
        let importer = Importer::new(DEFAULT_SPARROW_CONFIG.cde_config, Some(0.001), None);
        let orig = jagua_rs::probs::spp::io::import_instance(&importer, &mk_inst(1)).unwrap();
        let per = jagua_rs::probs::spp::io::import_instance(&importer, &mk_inst(3)).unwrap();

        let mut cfg = DEFAULT_SPARROW_CONFIG;
        cfg.expl_cfg.time_limit = Duration::from_secs(2);
        cfg.cmpr_cfg.time_limit = Duration::from_secs(1);
        cfg.expl_cfg.separator_config.n_workers = 1;
        cfg.cmpr_cfg.separator_config.n_workers = 1;

        let mut listener = DummySolListener;
        let mut term = BasicTerminator::default();
        let res = optimize_periodic(
            orig.clone(),
            per.clone(),
            Xoshiro256PlusPlus::seed_from_u64(42),
            &mut listener,
            &mut term,
            &cfg.expl_cfg,
            &cfg.cmpr_cfg,
            None,
        )
        .unwrap();

        assert!(res.period > 0.0 && res.density > 0.80, "P={} density={}", res.period, res.density);
        eprintln!(
            "[TEST-L] Periodic-X 4x L-shape: P={:.2} mm, density={:.2}%",
            res.period,
            res.density * 100.0
        );
        // Independently verify 0.0 collision across all 3 periodic copies in jagua-rs!
        let mut check_prob = SPProblem::new(orig.clone()).unwrap();
        check_prob.restore(&res.export_sol);
        let slots: Vec<(usize, DTransformation)> = check_prob
            .layout()
            .placed_items()
            .values()
            .map(|pi| (pi.item().idx(), translate_x(pi.d_transf(), res.period)))
            .collect();
        let st = PeriodicState {
            period: res.period,
            slots,
        };
        let worker = PeriodicWorker::from_state(
            per,
            &st,
            res.pad,
            Xoshiro256PlusPlus::seed_from_u64(1),
            cfg.expl_cfg.separator_config.sample_config,
            None,
        )
        .unwrap();
        assert_eq!(
            worker.ct.get_total_loss(),
            0.0,
            "Periodic solution MUST have 0.0 collision across all 3 periodic copies!"
        );
    }

    #[test]
    fn test_periodic_continuous_warmstart_roundtrip() {
        // Exercises the EXACT export -> (+pad) -> import_solution -> continuous 360 periodic
        // micro-squeeze round-trip used by spyrrow's PERIODIC_LIB_HOOK!
        let l_shape = vec![
            (0.0, 0.0),
            (60.0, 0.0),
            (60.0, 30.0),
            (30.0, 30.0),
            (30.0, 60.0),
            (0.0, 60.0),
        ];
        let mk_inst = |mult: u64, continuous: bool| ExtSPInstance {
            name: "test_per_ws".to_string(),
            min_item_separation: 1.0,
            strip_height: 126.0,
            items: vec![ExtItem {
                base: BaseItem {
                    id: 0,
                    orientation: ExtOrientation {
                        rotation: if continuous {
                            ExtRotation::Continuous {}
                        } else {
                            ExtRotation::Discrete {
                                angles: vec![0.0, 90.0, 180.0, 270.0],
                            }
                        },
                        reflection_axes: vec![],
                    },
                    shape: ExtShape::SimplePolygon(ExtSPolygon(l_shape.clone())),
                    min_quality: None,
                },
                demand: 4 * mult,
            }],
        };
        let importer = Importer::new(DEFAULT_SPARROW_CONFIG.cde_config, Some(0.001), None);
        let orig_disc = jagua_rs::probs::spp::io::import_instance(&importer, &mk_inst(1, false)).unwrap();
        let per_disc = jagua_rs::probs::spp::io::import_instance(&importer, &mk_inst(3, false)).unwrap();

        let mut cfg = DEFAULT_SPARROW_CONFIG;
        cfg.expl_cfg.time_limit = Duration::from_secs(1);
        cfg.cmpr_cfg.time_limit = Duration::from_secs(1);
        cfg.expl_cfg.separator_config.n_workers = 1;
        cfg.cmpr_cfg.separator_config.n_workers = 1;

        let mut listener = DummySolListener;
        let mut term = BasicTerminator::default();
        let res1 = optimize_periodic(
            orig_disc,
            per_disc,
            Xoshiro256PlusPlus::seed_from_u64(42),
            &mut listener,
            &mut term,
            &cfg.expl_cfg,
            &cfg.cmpr_cfg,
            None,
        )
        .unwrap();

        // Simulate spyrrow export (-pad) then warm-start import (+pad) onto a Continuous instance!
        let mut ext_sol = jagua_rs::probs::spp::io::export(&res1.export_sol, *crate::EPOCH);
        for pi in &mut ext_sol.layout.placed_items {
            pi.transformation.translation.0 -= res1.pad;
        }
        ext_sol.strip_width = res1.period;

        let orig_cont = jagua_rs::probs::spp::io::import_instance(&importer, &mk_inst(1, true)).unwrap();
        let per_cont = jagua_rs::probs::spp::io::import_instance(&importer, &mk_inst(3, true)).unwrap();
        let pad2 = periodic_pad(&orig_cont);
        let init_period = ext_sol.strip_width;
        ext_sol.strip_width = init_period + 2.0 * pad2;
        for pi in &mut ext_sol.layout.placed_items {
            pi.transformation.translation.0 += pad2;
        }
        let ws_sol = jagua_rs::probs::spp::io::import_solution(&orig_cont, &ext_sol).unwrap();

        let mut cfg2 = DEFAULT_SPARROW_CONFIG;
        cfg2.expl_cfg.time_limit = Duration::from_secs(0);
        cfg2.cmpr_cfg.time_limit = Duration::from_secs(1);
        cfg2.expl_cfg.separator_config.n_workers = 1;
        cfg2.cmpr_cfg.separator_config.n_workers = 1;

        let mut term2 = BasicTerminator::default();
        let res2 = optimize_periodic(
            orig_cont.clone(),
            per_cont.clone(),
            Xoshiro256PlusPlus::seed_from_u64(7),
            &mut listener,
            &mut term2,
            &cfg2.expl_cfg,
            &cfg2.cmpr_cfg,
            Some((init_period, &ws_sol)),
        )
        .unwrap();

        assert!(
            res2.period <= res1.period + 1e-3,
            "Continuous warm-start must not worsen period: {} vs {}",
            res2.period,
            res1.period
        );
        // Verify 0.0 collision across all 3 periodic copies
        let mut check_prob = SPProblem::new(orig_cont).unwrap();
        check_prob.restore(&res2.export_sol);
        let slots: Vec<(usize, DTransformation)> = check_prob
            .layout()
            .placed_items()
            .values()
            .map(|pi| (pi.item().idx(), translate_x(pi.d_transf(), res2.period)))
            .collect();
        let st = PeriodicState {
            period: res2.period,
            slots,
        };
        let worker = PeriodicWorker::from_state(
            per_cont,
            &st,
            res2.pad,
            Xoshiro256PlusPlus::seed_from_u64(1),
            cfg2.cmpr_cfg.separator_config.sample_config,
            None,
        )
        .unwrap();
        assert_eq!(worker.ct.get_total_loss(), 0.0);
        eprintln!(
            "[TEST] disc P={:.2} (dens={:.2}%) -> cont warm-start P={:.2} (dens={:.2}%)",
            res1.period,
            res1.density * 100.0,
            res2.period,
            res2.density * 100.0
        );
    }

    #[test]
    fn test_pinned_cap_flattens_without_moving_core() {
        let l_shape = vec![
            (0.0, 0.0),
            (60.0, 0.0),
            (60.0, 30.0),
            (30.0, 30.0),
            (30.0, 60.0),
            (0.0, 60.0),
        ];
        let ext_inst = ExtSPInstance {
            name: "test_pin".to_string(),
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
        // 2 pinned items on left, 2 free items placed loosely to the right with big slack!
        let placements = vec![
            SPPlacement { item_idx: 0, d_transf: to_int(0.0, 2.0, 2.0) },
            SPPlacement { item_idx: 0, d_transf: to_int(0.0, 2.0, 64.0) },
            SPPlacement { item_idx: 0, d_transf: to_int(0.0, 95.0, 2.0) },
            SPPlacement { item_idx: 0, d_transf: to_int(0.0, 95.0, 64.0) },
        ];
        let pinned_orig = vec![placements[0].d_transf, placements[1].d_transf];

        let mut cfg = DEFAULT_SPARROW_CONFIG;
        cfg.expl_cfg.time_limit = Duration::from_secs(0);
        cfg.cmpr_cfg.time_limit = Duration::from_secs(1);
        cfg.cmpr_cfg.shrink_range = (0.01, 0.0001);
        cfg.cmpr_cfg.shrink_decay = ShrinkDecayStrategy::FailureBased(0.8);
        cfg.cmpr_cfg.recover = 2;
        cfg.cmpr_cfg.separator_config.n_workers = 1;

        let mut listener = DummySolListener;
        let mut term = BasicTerminator::default();
        let sol = optimize_pinned_cap(
            inst.clone(),
            165.0,
            placements,
            2,
            55.0,
            Xoshiro256PlusPlus::seed_from_u64(42),
            &mut listener,
            &mut term,
            &cfg.expl_cfg,
            &cfg.cmpr_cfg,
        )
        .unwrap();

        assert!(
            sol.strip_width() < 150.0,
            "Expected pinned cap to compress well below 150 mm, got {}",
            sol.strip_width()
        );
        let mut check = SPProblem::new(inst).unwrap();
        check.restore(&sol);
        assert_eq!(CollisionTracker::new(check.layout()).get_total_loss(), 0.0);
        // Verify BOTH pinned items stayed bit-for-bit identical AND free items respected free_x_min >= 55.0!
        let actual_dts: Vec<DTransformation> = check
            .layout()
            .placed_items()
            .values()
            .map(|pi| pi.d_transf())
            .collect();
        for orig in &pinned_orig {
            assert!(
                actual_dts.iter().any(|dt| *dt == *orig),
                "Pinned item moved! Expected {:?} in {:?}",
                orig,
                actual_dts
            );
        }
        for pi in check.layout().placed_items().values() {
            if !pinned_orig.contains(&pi.d_transf()) {
                assert!(
                    pi.shape().bbox().x_min >= 55.0 - 1e-3,
                    "Free item crossed free_x_min barrier: x_min={}",
                    pi.shape().bbox().x_min
                );
            }
        }
        eprintln!(
            "[TEST-PIN] Pinned-core cap compressed 165.0 -> {:.2} mm with 0.000000 core drift!",
            sol.strip_width()
        );
    }
}
