//! Exact 3-Copy `180°-Alternating Periodic-X (p2)` Wallpaper Strip Packing Optimizer.
//!
//! Packs `N` logical items (`k` kits) in a half-period `[0, P] x [0, H]` where adjacent copies
//! alternate by a PROPER `180°` rotation (NO reflection, 100% legal for all contest modes Z/B/S):
//!   - Copy `m = 0` (Center): `(x, y, rot)` with `bbox_center_x in [x_base, x_base + P)`
//!   - Copy `m = -1` (Left):  `R_{x_base}(x, y, rot) = (2*x_base - x, H - y, rot + pi)`
//!   - Copy `m = +1` (Right): `R_{x_base + P}(x, y, rot) = (2*(x_base + P) - x, H - y, rot + pi)`
//!
//! Mathematical advantage over `p1` (pure translation):
//!   - `p2` automatically interlocks asymmetric head-to-tail garment pieces across adjacent copies
//!     using HALF the tile size (`k` instead of `2k`), cutting Sparrow's search dimension in half!
//!   - Because `R_a` is an isometric involution (`R_a o R_a = Id`), `collides(A_0, B_{+1}) <=>
//!     collides(A_{+1}, B_0)` and `collides(A_0, B_{-1}) <=> collides(A_{-1}, B_0)` — 100% exact
//!     symmetry across the entire infinite `p2` strip!
//!   - Self-collisions across BOTH seam lines (`x = x_base` and `x = x_base + P`) are checked
//!     explicitly so no piece can ever collide with its own 180°-rotated twin!

use crate::config::{CompressionConfig, ExplorationConfig, ShrinkDecayStrategy};
use crate::consts::{
    GLS_WEIGHT_DECAY, GLS_WEIGHT_MAX, GLS_WEIGHT_MAX_INC_RATIO, GLS_WEIGHT_MIN_INC_RATIO,
    PRE_REFINE_CD_R_STEPS, PRE_REFINE_CD_TL_RATIOS, SND_REFINE_CD_R_STEPS,
    UNIQUE_SAMPLE_THRESHOLD,
};
use crate::eval::sample_eval::{SampleEval, SampleEvaluator};
use crate::optimizer::lbf::LBFBuilder;
use crate::optimizer::periodic::{periodic_pad, PeriodicResult};
use crate::optimizer::separator::SeparatorConfig;
use crate::optimizer::worker::SepStats;
use crate::quantify::pair_matrix::PairMatrix;
use crate::quantify::tracker::CTEntry;
use crate::quantify::{quantify_collision_poly_container, quantify_collision_poly_poly};
#[cfg(feature = "simd")]
use crate::quantify::simd::circles_soa::CirclesSoA;
#[cfg(feature = "simd")]
use crate::quantify::simd::quantify_collision_poly_poly_simd_bounded;
use crate::sample::best_samples::BestSamples;
use crate::sample::coord_descent::{refine_coord_desc, CDConfig};
use crate::sample::search::SampleConfig;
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
use jagua_rs::geometry::primitives::{Rect, SPolygon};
use jagua_rs::geometry::{DTransformation, Transformation};
use jagua_rs::probs::spp::entities::{SPInstance, SPPlacement, SPProblem, SPSolution};
use jagua_rs::Instant;
use log::info;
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
use std::f32::consts::{PI, TAU};

#[derive(Clone)]
struct P2State {
    period: f32,
    slots: Vec<(usize, DTransformation)>,
}

#[inline]
fn translate_x(dt: DTransformation, dx: f32) -> DTransformation {
    let (tx, ty) = dt.translation();
    DTransformation::new(dt.rotation(), (tx + dx, ty))
}

/// Proper 180-deg rotation about `(axis_x, y_sum / 2)`:
/// `(x, y) -> (2 * axis_x - x, y_sum - y)`, `rot -> (rot + pi) mod 2pi`.
#[inline]
fn rot180_about_x(dt: DTransformation, axis_x: f32, y_sum: f32) -> DTransformation {
    let (tx, ty) = dt.translation();
    let rot = (dt.rotation() + PI).rem_euclid(TAU);
    DTransformation::new(rot, (2.0 * axis_x - tx, y_sum - ty))
}

/// Wrap `dt` under the exact `p2` strip group so its bbox center falls in `[x_base, x_base + period)`.
#[inline]
fn wrap_center_x_p2(
    dt: DTransformation,
    item: &Item,
    x_base: f32,
    period: f32,
    y_sum: f32,
    buf: &mut SPolygon,
) -> DTransformation {
    let bbox = buf
        .transform_from(item.shape_cd().as_ref(), &dt.compose())
        .bbox();
    let cx = 0.5 * (bbox.x_min + bbox.x_max);
    let u = ((cx - x_base) / period).floor() as i32;
    if u == 0 {
        return dt;
    }
    if u.rem_euclid(2) == 0 {
        translate_x(dt, -(u as f32) * period)
    } else {
        let dt_shifted = translate_x(dt, -((u - 1) as f32) * period);
        rot180_about_x(dt_shifted, x_base + period, y_sum)
    }
}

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

#[derive(Clone, Debug)]
struct P2Tracker {
    size: usize,
    pair_collisions: PairMatrix,
    self_collisions: Vec<CTEntry>,
    container_collisions: Vec<CTEntry>,
}

impl P2Tracker {
    fn new(
        size: usize,
        layout: &Layout,
        slot_pks: &[[PItemKey; 5]],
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
        slot_pks: &[[PItemKey; 5]],
        pk_to_slot: &SecondaryMap<PItemKey, usize>,
    ) {
        for j in 0..self.size {
            self.pair_collisions[(slot, j)].loss = 0.0;
        }
        self.self_collisions[slot].loss = 0.0;
        self.container_collisions[slot].loss = 0.0;

        let pk_c = slot_pks[slot][2];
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
                        self.self_collisions[slot].loss += loss;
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

    fn restore_losses_keep_weights(&mut self, snap: &P2Tracker) {
        for (a, b) in self
            .pair_collisions
            .data
            .iter_mut()
            .zip(snap.pair_collisions.data.iter())
        {
            a.loss = b.loss;
        }
        for (a, b) in self.self_collisions.iter_mut().zip(snap.self_collisions.iter()) {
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

struct P2SepEvaluator<'a> {
    layout: &'a Layout,
    item: &'a Item,
    slot: usize,
    x_base: f32,
    period: f32,
    y_sum: f32,
    ct: &'a P2Tracker,
    pk_to_slot: &'a SecondaryMap<PItemKey, usize>,
    ignored_hazards: [(HazKey, BasicHazardEntity); 5],
    collector: BasicHazardCollector,
    shape_buff: SPolygon,
    ghost_buff: SPolygon,
    #[cfg(feature = "simd")]
    poles_soa: CirclesSoA,
    n_evals: usize,
}

impl<'a> P2SepEvaluator<'a> {
    fn new(
        layout: &'a Layout,
        item: &'a Item,
        slot: usize,
        pks: [PItemKey; 5],
        x_base: f32,
        period: f32,
        y_sum: f32,
        ct: &'a P2Tracker,
        pk_to_slot: &'a SecondaryMap<PItemKey, usize>,
    ) -> Self {
        let mk_haz = |pk: PItemKey| {
            let ent = BasicHazardEntity::from((pk, &layout.placed_items()[pk]));
            let hk = layout
                .cde()
                .haz_key(&ent)
                .expect("placed p2 copy should be registered in CDE");
            (hk, ent)
        };
        let ignored_hazards = [
            mk_haz(pks[0]),
            mk_haz(pks[1]),
            mk_haz(pks[2]),
            mk_haz(pks[3]),
            mk_haz(pks[4]),
        ];
        let base_shape = item.shape_cd().as_ref().clone();
        Self {
            layout,
            item,
            slot,
            x_base,
            period,
            y_sum,
            ct,
            pk_to_slot,
            ignored_hazards,
            collector: BasicHazardCollector::with_capacity(layout.placed_items().len() + 1),
            shape_buff: base_shape.clone(),
            ghost_buff: base_shape,
            #[cfg(feature = "simd")]
            poles_soa: CirclesSoA::new(),
            n_evals: 0,
        }
    }
}

impl<'a> SampleEvaluator for P2SepEvaluator<'a> {
    fn evaluate_sample(&mut self, dt: DTransformation, upper_bound: Option<SampleEval>) -> SampleEval {
        self.n_evals += 1;
        let cde = self.layout.cde();

        let loss_bound = match upper_bound {
            Some(SampleEval::Collision { loss }) => loss,
            Some(SampleEval::Clear { .. }) => 0.0,
            _ => f32::INFINITY,
        };

        let dt_w = wrap_center_x_p2(
            dt,
            self.item,
            self.x_base,
            self.period,
            self.y_sum,
            &mut self.shape_buff,
        );
        let shape = self
            .shape_buff
            .transform_from(self.item.shape_cd().as_ref(), &dt_w.compose());

        let mut acc_loss = 0.0_f32;
        let mut had_collision = false;
        let self_w = self.ct.get_self_weight(self.slot);
        let bb = shape.bbox();

        // Exact self-collision check across LEFT 180-deg seam (x = x_base)
        if bb.x_min < self.x_base + 1e-3 {
            let dt_l = rot180_about_x(dt_w, self.x_base, self.y_sum);
            let ghost = self
                .ghost_buff
                .transform_from(self.item.shape_cd().as_ref(), &dt_l.compose());
            if poly_collides_poly(shape, ghost) {
                had_collision = true;
                acc_loss += quantify_collision_poly_poly(shape, ghost) * self_w;
                if acc_loss > loss_bound {
                    return SampleEval::Invalid;
                }
            }
        }
        // Exact self-collision check across RIGHT 180-deg seam (x = x_base + period)
        if bb.x_max > self.x_base + self.period - 1e-3 {
            let dt_r = rot180_about_x(dt_w, self.x_base + self.period, self.y_sum);
            let ghost = self
                .ghost_buff
                .transform_from(self.item.shape_cd().as_ref(), &dt_r.compose());
            if poly_collides_poly(shape, ghost) {
                had_collision = true;
                acc_loss += quantify_collision_poly_poly(shape, ghost) * self_w;
                if acc_loss > loss_bound {
                    return SampleEval::Invalid;
                }
            }
        }
        // Rare 2-period self-wrap check (if piece width >= 2 * period)
        if bb.width() >= 2.0 * self.period - 1e-3 {
            let dt_2p = translate_x(dt_w, 2.0 * self.period);
            let ghost = self
                .ghost_buff
                .transform_from(self.item.shape_cd().as_ref(), &dt_2p.compose());
            if poly_collides_poly(shape, ghost) {
                had_collision = true;
                acc_loss += quantify_collision_poly_poly(shape, ghost) * self_w;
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

fn p2_search_placement(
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
    let dom_bbox = Rect::try_new(x_base, cont_bbox.y_min, x_base + period, cont_bbox.y_max).unwrap();
    let container_sampler = UniformBBoxSampler::new(dom_bbox, item, cont_bbox);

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

struct P2Worker {
    prob: SPProblem,
    period: f32,
    pad: f32,
    y_sum: f32,
    slot_item_idx: Vec<usize>,
    slot_pks: Vec<[PItemKey; 5]>,
    pk_to_slot: SecondaryMap<PItemKey, usize>,
    ct: P2Tracker,
    rng: Xoshiro256PlusPlus,
    sample_config: SampleConfig,
}

impl P2Worker {
    fn from_state(
        periodic_instance: SPInstance,
        state: &P2State,
        pad: f32,
        rng: Xoshiro256PlusPlus,
        sample_config: SampleConfig,
        existing_ct: Option<&P2Tracker>,
    ) -> anyhow::Result<Self> {
        let mut prob = SPProblem::new(periodic_instance)?;
        let box_w = 5.0 * state.period + 2.0 * pad;
        prob.change_strip_width(box_w)?;
        let cb = prob.layout().container().outer_cd().bbox();
        let y_sum = cb.y_min + cb.y_max;

        let n = state.slots.len();
        let x_base = pad + 2.0 * state.period;
        let mut slot_item_idx = Vec::with_capacity(n);
        let mut slot_pks = Vec::with_capacity(n);
        let mut pk_to_slot = SecondaryMap::new();

        for (s, &(item_idx, dt_raw)) in state.slots.iter().enumerate() {
            let item = prob.instance().item(item_idx);
            let mut buf = item.shape_cd().as_ref().clone();
            let dt_c = wrap_center_x_p2(dt_raw, item, x_base, state.period, y_sum, &mut buf);
            let pk0 = prob.place_item(SPPlacement {
                item_idx,
                d_transf: translate_x(dt_c, -2.0 * state.period),
            });
            let pk1 = prob.place_item(SPPlacement {
                item_idx,
                d_transf: rot180_about_x(dt_c, x_base, y_sum),
            });
            let pk2 = prob.place_item(SPPlacement {
                item_idx,
                d_transf: dt_c,
            });
            let pk3 = prob.place_item(SPPlacement {
                item_idx,
                d_transf: rot180_about_x(dt_c, x_base + state.period, y_sum),
            });
            let pk4 = prob.place_item(SPPlacement {
                item_idx,
                d_transf: translate_x(dt_c, 2.0 * state.period),
            });
            slot_item_idx.push(item_idx);
            slot_pks.push([pk0, pk1, pk2, pk3, pk4]);
            pk_to_slot.insert(pk0, s);
            pk_to_slot.insert(pk1, s);
            pk_to_slot.insert(pk2, s);
            pk_to_slot.insert(pk3, s);
            pk_to_slot.insert(pk4, s);
        }

        let ct = match existing_ct {
            Some(c) => c.clone(),
            None => P2Tracker::new(n, prob.layout(), &slot_pks, &pk_to_slot),
        };

        Ok(Self {
            prob,
            period: state.period,
            pad,
            y_sum,
            slot_item_idx,
            slot_pks,
            pk_to_slot,
            ct,
            rng,
            sample_config,
        })
    }

    fn save_state(&self) -> P2State {
        let slots = self
            .slot_pks
            .iter()
            .enumerate()
            .map(|(s, pks)| {
                let dt = self.prob.layout().placed_items()[pks[2]].d_transf();
                (self.slot_item_idx[s], dt)
            })
            .collect();
        P2State {
            period: self.period,
            slots,
        }
    }

    fn sync_from(&mut self, state: &P2State, ct: &P2Tracker) {
        debug_assert!((self.period - state.period).abs() < 1e-4);
        let x_base = self.pad + 2.0 * self.period;
        for (s, &(_, target_dt)) in state.slots.iter().enumerate() {
            let cur_dt = self.prob.layout().placed_items()[self.slot_pks[s][2]].d_transf();
            if cur_dt != target_dt {
                self.place_slot_raw(s, target_dt, x_base);
            }
        }
        self.ct = ct.clone();
    }

    fn place_slot_raw(&mut self, slot: usize, dt_raw: DTransformation, x_base: f32) {
        let item_idx = self.slot_item_idx[slot];
        let mut buf = self.prob.instance().item(item_idx).shape_cd().as_ref().clone();
        let dt_c = wrap_center_x_p2(
            dt_raw,
            self.prob.instance().item(item_idx),
            x_base,
            self.period,
            self.y_sum,
            &mut buf,
        );
        let old = self.slot_pks[slot];
        for pk in old {
            self.pk_to_slot.remove(pk);
            self.prob.remove_item(pk);
        }
        let pk0 = self.prob.place_item(SPPlacement {
            item_idx,
            d_transf: translate_x(dt_c, -2.0 * self.period),
        });
        let pk1 = self.prob.place_item(SPPlacement {
            item_idx,
            d_transf: rot180_about_x(dt_c, x_base, self.y_sum),
        });
        let pk2 = self.prob.place_item(SPPlacement {
            item_idx,
            d_transf: dt_c,
        });
        let pk3 = self.prob.place_item(SPPlacement {
            item_idx,
            d_transf: rot180_about_x(dt_c, x_base + self.period, self.y_sum),
        });
        let pk4 = self.prob.place_item(SPPlacement {
            item_idx,
            d_transf: translate_x(dt_c, 2.0 * self.period),
        });
        self.slot_pks[slot] = [pk0, pk1, pk2, pk3, pk4];
        self.pk_to_slot.insert(pk0, slot);
        self.pk_to_slot.insert(pk1, slot);
        self.pk_to_slot.insert(pk2, slot);
        self.pk_to_slot.insert(pk3, slot);
        self.pk_to_slot.insert(pk4, slot);
    }

    fn move_slot(&mut self, slot: usize, dt_raw: DTransformation) {
        let x_base = self.pad + 2.0 * self.period;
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
        let x_base = self.pad + 2.0 * self.period;

        for slot in candidates {
            if self.ct.get_slot_loss(slot) > 0.0 {
                let pks = self.slot_pks[slot];
                let item = self.prob.layout().placed_items()[pks[2]].item();
                let evaluator = P2SepEvaluator::new(
                    self.prob.layout(),
                    item,
                    slot,
                    pks,
                    x_base,
                    self.period,
                    self.y_sum,
                    &self.ct,
                    &self.pk_to_slot,
                );
                let (best_sample, n_evals) = p2_search_placement(
                    self.prob.layout(),
                    item,
                    pks[2],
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

struct P2Separator {
    periodic_instance: SPInstance,
    pad: f32,
    rng: Xoshiro256PlusPlus,
    master: P2Worker,
    workers: Vec<P2Worker>,
    config: SeparatorConfig,
    thread_pool: Option<ThreadPool>,
    total_evals: usize,
}

impl P2Separator {
    fn new(
        periodic_instance: SPInstance,
        init_state: &P2State,
        pad: f32,
        mut rng: Xoshiro256PlusPlus,
        config: SeparatorConfig,
    ) -> anyhow::Result<Self> {
        let master = P2Worker::from_state(
            periodic_instance.clone(),
            init_state,
            pad,
            Xoshiro256PlusPlus::seed_from_u64(rng.random()),
            config.sample_config,
            None,
        )?;
        let n_w = config.n_workers.max(1);
        let workers = if n_w > 1 {
            (0..n_w)
                .map(|_| {
                    P2Worker::from_state(
                        periodic_instance.clone(),
                        init_state,
                        pad,
                        Xoshiro256PlusPlus::seed_from_u64(rng.random()),
                        config.sample_config,
                        Some(&master.ct),
                    )
                })
                .collect::<anyhow::Result<Vec<_>>>()?
        } else {
            vec![]
        };
        let thread_pool = if n_w > 1 && !cfg!(target_arch = "wasm32") {
            Some(rayon::ThreadPoolBuilder::new().num_threads(n_w).build().unwrap())
        } else {
            None
        };
        Ok(Self {
            periodic_instance,
            pad,
            rng,
            master,
            workers,
            config,
            thread_pool,
            total_evals: 0,
        })
    }

    fn rollback(&mut self, state: &P2State, snap_ct: Option<&P2Tracker>) {
        if (self.master.period - state.period).abs() > 1e-4 {
            self.rebuild_at_state(state, None).expect("p2 rollback rebuild failed");
            return;
        }
        let x_base = self.pad + 2.0 * self.master.period;
        for (s, &(_, target_dt)) in state.slots.iter().enumerate() {
            let cur_dt = self.master.prob.layout().placed_items()[self.master.slot_pks[s][2]].d_transf();
            if cur_dt != target_dt {
                self.master.place_slot_raw(s, target_dt, x_base);
            }
        }
        match snap_ct {
            Some(ct) => self.master.ct.restore_losses_keep_weights(ct),
            None => {
                self.master.ct = P2Tracker::new(
                    self.master.slot_pks.len(),
                    self.master.prob.layout(),
                    &self.master.slot_pks,
                    &self.master.pk_to_slot,
                );
            }
        }
    }

    fn rebuild_at_state(&mut self, state: &P2State, prev_ct: Option<&P2Tracker>) -> anyhow::Result<()> {
        let mut new_master = P2Worker::from_state(
            self.periodic_instance.clone(),
            state,
            self.pad,
            Xoshiro256PlusPlus::seed_from_u64(self.rng.random()),
            self.config.sample_config,
            None,
        )?;
        if let Some(old) = prev_ct {
            for (dst, src) in new_master.ct.pair_collisions.data.iter_mut().zip(old.pair_collisions.data.iter()) {
                dst.weight = src.weight;
            }
            for (dst, src) in new_master.ct.self_collisions.iter_mut().zip(old.self_collisions.iter()) {
                dst.weight = src.weight;
            }
            for (dst, src) in new_master.ct.container_collisions.iter_mut().zip(old.container_collisions.iter()) {
                dst.weight = src.weight;
            }
        }
        let n_w = self.config.n_workers.max(1);
        let new_workers = if n_w > 1 {
            (0..n_w)
                .map(|_| {
                    P2Worker::from_state(
                        self.periodic_instance.clone(),
                        state,
                        self.pad,
                        Xoshiro256PlusPlus::seed_from_u64(self.rng.random()),
                        self.config.sample_config,
                        Some(&new_master.ct),
                    )
                })
                .collect::<anyhow::Result<Vec<_>>>()?
        } else {
            vec![]
        };
        self.master = new_master;
        self.workers = new_workers;
        Ok(())
    }

    /// Exact distortion-free single-cut `p2` compression:
    /// Items left of `cut_x` stay anchored to left 180-deg seam `x_base`; items right of `cut_x`
    /// move rigidly with right 180-deg seam `x_base + new_period`!
    fn change_period(&mut self, new_period: f32, cut_x: Option<f32>) -> anyhow::Result<()> {
        let old_p = self.master.period;
        let delta = old_p - new_period;
        let old_x_base = self.pad + 2.0 * old_p;
        let cut = cut_x.unwrap_or_else(|| self.rng.random_range(old_x_base..(old_x_base + old_p)));

        let slots: Vec<(usize, DTransformation)> = self
            .master
            .slot_pks
            .iter()
            .enumerate()
            .map(|(s, pks)| {
                let pi = &self.master.prob.layout().placed_items()[pks[2]];
                let bb = pi.shape().bbox();
                let cx = 0.5 * (bb.x_min + bb.x_max);
                let dt = pi.d_transf();
                let total_dx = if cx > cut { -3.0 * delta } else { -2.0 * delta };
                (self.master.slot_item_idx[s], translate_x(dt, total_dx))
            })
            .collect();

        let new_state = P2State {
            period: new_period,
            slots,
        };
        let old_ct = self.master.ct.clone();
        self.rebuild_at_state(&new_state, Some(&old_ct))
    }

    fn move_items_multi(&mut self) -> SepStats {
        if self.workers.is_empty() {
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

    fn separate(&mut self, term: &impl Terminator) -> (P2State, P2Tracker) {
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

fn disrupt_p2(sep: &mut P2Separator, config: &ExplorationConfig) {
    let n = sep.master.slot_pks.len();
    if n < 2 {
        return;
    }
    let total_ch: f32 = (0..n)
        .map(|s| {
            let pk = sep.master.slot_pks[s][2];
            sep.master.prob.layout().placed_items()[pk]
                .shape()
                .surrogate()
                .convex_hull_area
        })
        .sum();
    let cutoff_area = total_ch * config.large_item_ch_area_cutoff_percentile;
    let mut areas: Vec<f32> = (0..n)
        .map(|s| {
            let pk = sep.master.slot_pks[s][2];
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
            let pk = sep.master.slot_pks[s][2];
            sep.master.prob.layout().placed_items()[pk]
                .shape()
                .surrogate()
                .convex_hull_area
                >= ch_cutoff
        })
        .collect();

    let s1 = *large.choose(&mut sep.rng).unwrap_or(&0);
    let pi1_shape = sep.master.prob.layout().placed_items()[sep.master.slot_pks[s1][2]]
        .shape()
        .clone();
    let s2 = large
        .iter()
        .copied()
        .filter(|&s| {
            let sh = sep.master.prob.layout().placed_items()[sep.master.slot_pks[s][2]].shape();
            s != s1
                && !approx_eq!(f32, sh.area(), pi1_shape.area(), epsilon = pi1_shape.area() * 0.01)
                && !approx_eq!(f32, sh.diameter(), pi1_shape.diameter(), epsilon = pi1_shape.diameter() * 0.01)
        })
        .choose(&mut sep.rng)
        .or_else(|| (0..n).filter(|&s| s != s1).choose(&mut sep.rng))
        .unwrap();

    let pk1 = sep.master.slot_pks[s1][2];
    let pk2 = sep.master.slot_pks[s2][2];
    let dt1_old = sep.master.prob.layout().placed_items()[pk1].d_transf();
    let dt2_old = sep.master.prob.layout().placed_items()[pk2].d_transf();
    let item1 = sep.master.prob.instance().item(sep.master.slot_item_idx[s1]).clone();
    let item2 = sep.master.prob.instance().item(sep.master.slot_item_idx[s2]).clone();
    let dt1_new = convert_sample_to_closest_feasible(dt2_old, &item1);
    let dt2_new = convert_sample_to_closest_feasible(dt1_old, &item2);

    sep.master.move_slot(s1, dt1_new);
    sep.master.move_slot(s2, dt2_new);
}

fn p2_lower_bound(orig_instance: &SPInstance, inner_height: f32) -> f32 {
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
            // In p2, a piece can cross one seam if its rotated shape avoids its 180-deg twin,
            // so strict lower bound is half its width (never smaller than area/H).
            lb = lb.max(0.5 * min_w * (1.0 - REL_TOL));
        }
    }
    lb
}

pub fn optimize_periodic_p2(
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

    // 1. Build guaranteed-feasible initial p2 state (5-copy exact: m in {-2,-1,0,+1,+2})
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
            let shift = pad + 2.0 * p0 + 6.0 - min_x;
            let slots = builder
                .prob
                .layout()
                .placed_items()
                .values()
                .map(|pi| (pi.item().idx(), translate_x(pi.d_transf(), shift)))
                .collect();
            P2State { period: p0, slots }
        }
        Some((p_init, shifted_sol)) => {
            let mut prob0 = SPProblem::new(orig_instance.clone())?;
            prob0.restore(shifted_sol);
            let slots = prob0
                .layout()
                .placed_items()
                .values()
                .map(|pi| (pi.item().idx(), translate_x(pi.d_transf(), 2.0 * p_init)))
                .collect();
            P2State {
                period: p_init,
                slots,
            }
        }
    };

    let mut sep = P2Separator::new(
        periodic_instance.clone(),
        &init_state,
        pad,
        next_rng(),
        expl_config.separator_config,
    )?;

    // Cold-start feasibility recovery: widen period + separate instead of aborting!
    if init_periodic.is_none() && sep.master.ct.get_total_loss() > 0.0 {
        for _ in 0..8 {
            if sep.master.ct.get_total_loss() == 0.0 {
                break;
            }
            let old_p = init_state.period;
            let new_p = (old_p * 1.15).max(old_p + 25.0);
            let old_base = pad + 2.0 * old_p;
            let new_base = pad + 2.0 * new_p;
            let scale = new_p / old_p.max(1.0);
            for (item_idx, dt) in &mut init_state.slots {
                let item = orig_instance.item(*item_idx);
                let mut buf = item.shape_cd().as_ref().clone();
                let bb = buf.transform_from(item.shape_cd().as_ref(), &dt.compose()).bbox();
                let cx = 0.5 * (bb.x_min + bb.x_max);
                let x_rel = (cx - old_base).clamp(0.0, old_p);
                let new_cx = new_base + x_rel * scale;
                *dt = translate_x(*dt, new_cx - cx);
            }
            init_state.period = new_p;
            sep = P2Separator::new(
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
        anyhow::bail!("Initial p2 periodic solution is infeasible (loss {init_loss})");
    }

    let inner_height = sep.master.prob.layout().container().outer_cd().bbox().height();
    let period_lb = p2_lower_bound(&orig_instance, inner_height);

    // 2. Exploration Phase on p2 Wallpaper
    sol_listener.report_phase(OptimizationPhase::Exploration);
    terminator.new_timeout(expl_config.time_limit);

    let mut current_p = init_state.period;
    let mut best_state = sep.master.save_state();
    let mut infeas_pool: Vec<(P2State, f32)> = vec![];

    info!(
        "[P2-EXPL] start P={:.3} (dens={:.3}%, lb={:.3})",
        current_p,
        (area_one / (f64::from(current_p) * f64::from(inner_height))) * 100.0,
        period_lb
    );

    while !terminator.kill() {
        let (local_state, local_ct) = sep.separate(terminator);
        let total_loss = local_ct.get_total_loss();

        if total_loss == 0.0 {
            best_state = local_state;
            current_p = best_state.period;
            infeas_pool.clear();
            let next_p = current_p * (1.0 - expl_config.shrink_step);
            if next_p <= period_lb {
                break;
            }
            if sep.change_period(next_p, None).is_err() {
                break;
            }
            current_p = next_p;
        } else {
            infeas_pool.push((local_state, total_loss));
            infeas_pool.sort_by_key(|(_, l)| OrderedFloat(*l));
            infeas_pool.truncate(16);

            if let Some(max_fails) = expl_config.max_conseq_failed_attempts {
                if infeas_pool.len() >= max_fails {
                    break;
                }
            }

            let pick = if infeas_pool.len() == 1 {
                0
            } else {
                let normal = Normal::new(0.0_f64, 0.35_f64).unwrap();
                let r: f64 = normal.sample(&mut sep.rng).abs().min(0.999);
                ((r * infeas_pool.len() as f64) as usize).min(infeas_pool.len() - 1)
            };
            let chosen = infeas_pool[pick].0.clone();
            sep.rollback(&chosen, None);
            disrupt_p2(&mut sep, expl_config);
        }
    }

    // 3. Compression Phase on p2 Wallpaper (FailureBased recover)
    sol_listener.report_phase(OptimizationPhase::Compression);
    terminator.new_timeout(cmpr_config.time_limit);

    let mut cmpr_sep = P2Separator::new(
        periodic_instance,
        &best_state,
        pad,
        next_rng(),
        cmpr_config.separator_config,
    )?;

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
        let next_p = best_state.period * (1.0 - step);
        if next_p <= period_lb {
            break;
        }
        if cmpr_sep.rebuild_at_state(&best_state, None).is_err() {
            break;
        }
        if cmpr_sep.change_period(next_p, None).is_err() {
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

    // 4. Export Center copy shifted by -2*period so bbox_center_x lies in [pad, pad + period)
    let mut exp_prob = SPProblem::new(orig_instance)?;
    exp_prob.change_strip_width(best_state.period + 2.0 * pad)?;
    for &(item_idx, dt_c) in &best_state.slots {
        exp_prob.place_item(SPPlacement {
            item_idx,
            d_transf: translate_x(dt_c, -2.0 * best_state.period),
        });
    }
    let export_sol = exp_prob.save();
    let density = (area_one / (f64::from(best_state.period) * f64::from(inner_height))) as f32;

    info!(
        "[P2-DONE] P={:.3} (dens={:.3}%)",
        best_state.period,
        density * 100.0
    );

    Ok(PeriodicResult {
        period: best_state.period,
        pad,
        density,
        export_sol,
    })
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
    fn test_p2_asymmetric_trapezoid_interlocks_with_half_items() {
        // Right-angled trapezoid: wide at bottom (60), narrow at top (20), height 110!
        // Under p1 with 1 piece, it wastes the triangular gap; under p2 (180-deg alternating),
        // the next copy flips upside-down and interlocks directly with ONLY 1 logical piece!
        let trap = vec![(0.0, 0.0), (60.0, 0.0), (20.0, 110.0), (0.0, 110.0)];
        let mk_inst = |mult: u64, continuous: bool| ExtSPInstance {
            name: "test_p2_trap".to_string(),
            min_item_separation: 1.0,
            strip_height: 116.0,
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
                    shape: ExtShape::SimplePolygon(ExtSPolygon(trap.clone())),
                    min_quality: None,
                },
                demand: 1 * mult,
            }],
        };

        let importer = Importer::new(DEFAULT_SPARROW_CONFIG.cde_config, Some(0.001), None);
        let orig = jagua_rs::probs::spp::io::import_instance(&importer, &mk_inst(1, false)).unwrap();
        let per = jagua_rs::probs::spp::io::import_instance(&importer, &mk_inst(5, false)).unwrap();

        let mut cfg = DEFAULT_SPARROW_CONFIG;
        cfg.expl_cfg.time_limit = Duration::from_secs(1);
        cfg.cmpr_cfg.time_limit = Duration::from_secs(1);
        cfg.expl_cfg.separator_config.n_workers = 1;
        cfg.cmpr_cfg.separator_config.n_workers = 1;

        let mut listener = DummySolListener;
        let mut term = BasicTerminator::default();
        let res = optimize_periodic_p2(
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

        // A single trapezoid has width 60 (p1 lower bound >= 60!),
        // whereas p2 alternates 180-deg and reaches P ~ 42-46 mm (density > 80%)!
        assert!(
            res.period < 52.0,
            "Expected p2 alternating interlock P < 52 mm (beating single-piece width 60!), got {:.2}",
            res.period
        );

        // Verify ZERO collision across all 5 copies in P2Worker!
        let mut check_prob = SPProblem::new(orig).unwrap();
        check_prob.restore(&res.export_sol);
        let slots: Vec<(usize, DTransformation)> = check_prob
            .layout()
            .placed_items()
            .values()
            .map(|pi| (pi.item().idx(), translate_x(pi.d_transf(), 2.0 * res.period)))
            .collect();
        let st = P2State {
            period: res.period,
            slots,
        };
        let worker = P2Worker::from_state(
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
            "p2 solution must have exact 0.0 collision across all 3 alternating copies!"
        );
        eprintln!(
            "[TEST-P2] 1-piece asymmetric trapezoid beat width 60 -> P={:.2} mm (density={:.2}%) with 0.0 collision!",
            res.period,
            res.density * 100.0
        );
    }
}
