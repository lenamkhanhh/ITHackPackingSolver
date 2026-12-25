//! Stage 2 MVP strategies (owner: integration).
//!
//! * [`lattice_fill`]: the big piece types of the `target_n` kits are laid as staggered-row lattice
//!   blocks (P1 / P2 / Hex from [`crate::lattice`], the band of rows that covers the strip width best),
//!   each block is pushed left as one rigid group against what is already placed (exact sweeps, so it
//!   meshes with the previous block's ragged edge), block copies that would leave the sheet plus the
//!   `release` right-most copies are released (Elastic Release), and every other copy is filled
//!   largest-first with 2-level bit-grid candidates + exact snap.
//! * [`grid_fill`]: the same fill with no lattice blocks (ablation and portfolio member).
//!
//! Every placement passes `Layout::can_place`; the driver re-checks the whole layout.

use crate::bitgrid::{Score, TwoLevel};
use crate::geom::*;
use crate::instance::Instance;
use crate::lattice::{self, Lattice, LatticeOpts};
use crate::layout::{Layout, Placed};
use crate::snap::{self, SnapOpts};
use crate::solver::{orientations, Ctx, Rng};
use std::collections::HashMap;
use std::sync::{Arc, Mutex, OnceLock};

/// Bit-grid candidates tried per orientation.
const K_CANDS: usize = 3;
/// Only types at least this fraction of the largest piece area may become lattice blocks.
const BIG_MIN_FRAC: f64 = 0.15;
/// At most this many big types are prepared.
const MAX_BIG: usize = 5;

/// Lattice plan of one big type: the lattice and the band of rows that covers the strip best.
#[derive(Clone, Debug)]
pub struct TypePlan {
    pub item: usize,
    pub lat: Lattice,
    pub rows: u32,
    pub height: f64,
    /// rows * area / (dx * W): share of the full strip width covered per unit length.
    pub strip_density: f64,
}

/// Per-instance precomputation shared by all workers and attempts.
pub struct Prep {
    /// Allowed (angle, rotated local shape) per item, as in the baseline.
    pub orients: Vec<Vec<(f64, Shape)>>,
    /// Big types, largest piece first.
    pub plans: Vec<TypePlan>,
}

fn fingerprint(inst: &Instance) -> u64 {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    let mut mix = |x: u64| {
        h ^= x;
        h = h.wrapping_mul(0x0100_0000_01b3);
    };
    mix(inst.l.to_bits());
    mix(inst.w.to_bits());
    mix(inst.mode as u64);
    mix(inst.tilt.to_bits());
    for it in &inst.items {
        mix(it.qty as u64);
        match &it.shape {
            Shape::Poly(p) => {
                for q in &p.pts {
                    mix(q.x.to_bits());
                    mix(q.y.to_bits());
                }
            }
            Shape::Circle(c) => mix(c.r.to_bits()),
        }
    }
    h
}

/// Cached [`Prep`] for `inst` (built once, other threads wait for it).
pub fn prep(inst: &Instance) -> Arc<Prep> {
    static CACHE: OnceLock<Mutex<HashMap<u64, Arc<OnceLock<Arc<Prep>>>>>> = OnceLock::new();
    let key = fingerprint(inst);
    let cell = {
        let mut m = CACHE.get_or_init(|| Mutex::new(HashMap::new())).lock().unwrap_or_else(|e| e.into_inner());
        m.entry(key).or_insert_with(|| Arc::new(OnceLock::new())).clone()
    };
    cell.get_or_init(|| Arc::new(build_prep(inst))).clone()
}

fn build_prep(inst: &Instance) -> Prep {
    let orients: Vec<Vec<(f64, Shape)>> = (0..inst.items.len())
        .map(|i| orientations(inst, i).into_iter().map(|o| (o.angle, o.shape)).collect())
        .collect();
    let mut order: Vec<usize> = (0..inst.items.len()).collect();
    order.sort_by(|&a, &b| inst.items[b].area.partial_cmp(&inst.items[a].area).unwrap_or(std::cmp::Ordering::Equal));
    let amax = inst.items[order[0]].area;
    let mut plans = Vec::new();
    for &i in order.iter().take(MAX_BIG) {
        let it = &inst.items[i];
        if it.area < BIG_MIN_FRAC * amax {
            break;
        }
        let lats: Vec<Lattice> = match &it.shape {
            Shape::Poly(p) => {
                let opts = LatticeOpts { time_limit_ms: 1500, ..Default::default() };
                lattice::best_lattices(p, inst.mode, inst.tilt, &opts)
            }
            Shape::Circle(c) => vec![lattice::hex_lattice(c.r)],
        };
        let mut best: Option<TypePlan> = None;
        for lat in lats.iter().take(4) {
            for b in lattice::bands(lat, &it.shape, inst.w) {
                let d = b.rows as f64 * it.area / (lat.u.x * inst.w);
                if best.as_ref().map_or(true, |p| d > p.strip_density) {
                    best = Some(TypePlan { item: i, lat: lat.clone(), rows: b.rows, height: b.height, strip_density: d });
                }
            }
        }
        if let Some(p) = best {
            plans.push(p);
        }
    }
    Prep { orients, plans }
}

/// One copy of an item still to be placed.
#[derive(Clone, Copy, Debug)]
struct Copy {
    item: usize,
    set: u32,
}

/// Lattice blocks for the first `nblocks` big types, then the bit-grid fill.
pub fn lattice_fill(inst: &Instance, ctx: &Ctx, target_n: u32, seed: u64) -> Option<Layout> {
    if target_n == 0 {
        return Some(Layout::new(inst.l, inst.w));
    }
    let pr = prep(inst);
    if pr.plans.is_empty() {
        return grid_fill(inst, ctx, target_n, seed);
    }
    let mut rng = Rng::new(seed ^ 0x5EED_1A77);
    let nb = 1 + (rng.next_u64() % pr.plans.len().min(3) as u64) as usize;
    let top_alt = rng.next_u64() % 2 == 1;
    for release in [0usize, 3, 7] {
        if ctx.expired() {
            return None;
        }
        let mut r = rng.clone();
        if let Some(l) = build(inst, ctx, target_n, &pr, nb, top_alt, release, &mut r) {
            return Some(l);
        }
    }
    None
}

/// Bit-grid fill of every copy, largest first (no lattice blocks).
pub fn grid_fill(inst: &Instance, ctx: &Ctx, target_n: u32, seed: u64) -> Option<Layout> {
    if target_n == 0 {
        return Some(Layout::new(inst.l, inst.w));
    }
    let pr = prep(inst);
    let mut rng = Rng::new(seed ^ 0x6A1D_F111);
    build(inst, ctx, target_n, &pr, 0, false, 0, &mut rng)
}

#[allow(clippy::too_many_arguments)]
fn build(inst: &Instance, ctx: &Ctx, n: u32, pr: &Prep, nblocks: usize, top_alt: bool, release: usize, rng: &mut Rng) -> Option<Layout> {
    let mut lay = Layout::new(inst.l, inst.w);
    let mut queue: Vec<Copy> = Vec::new();
    let mut in_block = vec![false; inst.items.len()];
    for (bi, plan) in pr.plans.iter().take(nblocks).enumerate() {
        if ctx.expired() {
            return None;
        }
        let i = plan.item;
        let it = &inst.items[i];
        in_block[i] = true;
        let m = (n * it.qty) as usize;
        let rows = (plan.rows as usize).min(m).max(1);
        let cols = (m + rows - 1) / rows;
        let poses = lattice::block_poses(&plan.lat, &it.shape, rows as u32, cols as u32, 0.0, 0.0);
        // keep m copies: drop the extras from the last column, top rows first
        let extra = rows * cols - m;
        let mut keep: Vec<(f64, V2)> = Vec::with_capacity(m);
        for r in 0..rows {
            for c in 0..cols {
                if c == cols - 1 && r >= rows - extra {
                    continue;
                }
                keep.push(poses[r * cols + c]);
            }
        }
        // box of the kept copies at the origin
        let mut bb = Aabb::EMPTY;
        let shapes: Vec<Shape> = keep.iter().map(|(a, p)| it.shape.transformed(cos_sin_deg(*a), *p)).collect();
        for s in &shapes {
            bb = bb.union(&s.aabb());
        }
        let top = top_alt && bi % 2 == 1;
        let dy = if top { inst.w - bb.y1 } else { -bb.y0 };
        let dx = lay.max_x() + 2.0 * GAP - bb.x0;
        let shift = V2::new(dx, dy);
        let moved: Vec<Shape> = shapes.iter().map(|s| s.translated(shift)).collect();
        // rigid push left of the whole block (frontier meshing against the previous block)
        let mut t = f64::INFINITY;
        for s in &moved {
            t = t.min(lay.push_limit(s, V2::new(-1.0, 0.0), dx.max(0.0) + bb.width()));
            if t <= 0.0 {
                break;
            }
        }
        if !t.is_finite() {
            t = 0.0;
        }
        let back = V2::new(-t, 0.0);
        // copies leaving the sheet + the `release` right-most ones of the last block are released
        let mut order: Vec<usize> = (0..moved.len()).collect();
        if bi + 1 == nblocks && release > 0 {
            order.sort_by(|&a, &b| moved[b].aabb().x1.partial_cmp(&moved[a].aabb().x1).unwrap_or(std::cmp::Ordering::Equal));
        }
        let mut released = 0usize;
        for &k in &order {
            let (a, p) = keep[k];
            let s = moved[k].translated(back);
            let set = (k as u32) / it.qty;
            let pos = p + shift + back;
            let out = s.aabb().x1 > inst.l + 1e-9;
            let rel = bi + 1 == nblocks && released < release;
            if out || rel || !lay.can_place(&s) {
                queue.push(Copy { item: i, set });
                if rel {
                    released += 1;
                }
                continue;
            }
            lay.add(Placed { item: i, set_id: set, angle_deg: norm_deg(a), pos, shape: s });
        }
    }
    // block copies carry set = k / qty (k = copy index in the block), released ones keep theirs; every
    // copy of a non-block item goes to the fill
    for (i, it) in inst.items.iter().enumerate() {
        if in_block[i] {
            continue;
        }
        for j in 0..n * it.qty {
            queue.push(Copy { item: i, set: j / it.qty });
        }
    }
    let eps = [0.0, 0.0, 0.1, 0.25][(rng.next_u64() % 4) as usize];
    let mut keyed: Vec<(f64, Copy)> =
        queue.into_iter().map(|c| (inst.items[c.item].area * (1.0 + eps * (rng.f64() - 0.5)), c)).collect();
    keyed.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal).then(a.1.item.cmp(&b.1.item)));
    let mut tl = TwoLevel::auto(inst.l, inst.w);
    for p in &lay.placed {
        tl.mark(&p.shape);
    }
    let sopts = SnapOpts::left_down();
    for (_, c) in keyed {
        if ctx.expired() {
            return None;
        }
        let mut best: Option<(f64, f64, f64, V2, Shape)> = None;
        for (a, s) in &pr.orients[c.item] {
            for cand in tl.find(s, K_CANDS, Score::BottomLeft) {
                let Some(t) = snap::snap(&lay, s, cand.t, &sopts) else { continue };
                let w = s.translated(t);
                let b = w.aabb();
                let better = match &best {
                    None => true,
                    Some((x1, y0, ..)) => b.x1 < *x1 - 1e-9 || ((b.x1 - *x1).abs() <= 1e-9 && b.y0 < *y0),
                };
                if better {
                    best = Some((b.x1, b.y0, *a, t, w));
                }
            }
        }
        let (_, _, a, t, w) = best?;
        if !lay.can_place(&w) {
            return None;
        }
        tl.mark(&w);
        lay.add(Placed { item: c.item, set_id: c.set, angle_deg: a, pos: t, shape: w });
    }
    Some(lay)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::instance::complete_sets;
    use std::sync::atomic::AtomicBool;
    use std::time::{Duration, Instant};

    fn ctx(secs: f64) -> Ctx {
        Ctx { deadline: Instant::now() + Duration::from_secs_f64(secs), cancel: Arc::new(AtomicBool::new(false)) }
    }
    fn dev(file: &str) -> Instance {
        let p = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../bench/data/dev").join(file);
        Instance::from_file(&p, None, 0.0).unwrap()
    }

    #[test]
    fn small_instance_lattice_and_grid_fill_are_valid() {
        let text = r#"{"L": 2000, "W": 500, "pieces": [
            {"id": "big", "quantity": 2, "vertices": [[0,0],[200,0],[200,120],[60,120],[0,60]]},
            {"id": "mid", "quantity": 1, "vertices": [[0,0],[80,0],[40,70]]},
            {"id": "c", "quantity": 1, "radius": 30}]}"#;
        let inst = Instance::from_str(text, None, 0.0).unwrap();
        for f in [lattice_fill as fn(&Instance, &Ctx, u32, u64) -> Option<Layout>, grid_fill] {
            let lay = f(&inst, &ctx(10.0), 6, 7).expect("6 kits must fit");
            assert!(lay.self_check().is_ok());
            assert_eq!(complete_sets(&inst, &lay).len(), 6);
        }
    }

    #[test]
    fn real_case_lattice_fill_is_valid_and_complete() {
        let inst = dev("set_000018.json");
        let n = (inst.ub() as f64 * 0.6).floor() as u32;
        let lay = lattice_fill(&inst, &ctx(30.0), n, 3).expect("60% of ub must fit");
        assert!(lay.self_check().is_ok());
        assert_eq!(complete_sets(&inst, &lay).len() as u32, n);
    }
}
