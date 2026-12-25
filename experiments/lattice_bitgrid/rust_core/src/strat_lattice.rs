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

use crate::bitgrid::TwoLevel;
use crate::fill::{fill_queue, Copy};
use crate::geom::*;
use crate::instance::Instance;
use crate::lattice::{self, Lattice, LatticeOpts};
use crate::layout::{Layout, Placed};
use crate::solver::{orientations, Ctx, Rng};
use crate::strat_stack::group_push;
use std::collections::HashMap;
use std::sync::{Arc, Mutex, OnceLock};

/// Only types at least this fraction of the largest piece area may become lattice blocks.
const BIG_MIN_FRAC: f64 = 0.15;
/// At most this many big types are prepared.
const MAX_BIG: usize = 5;

/// Stage 4 (S4-C) block-end options. Read once from env (ablation): `V3_S4_ZIP`, `V3_S4_ALIGN`,
/// `V3_S4_FIN`, `V3_S4_TRIM` (each 0 | 1; unset = the default below). Quick bench 30 s, lattice_fill
/// 143 -> 145 and stack_fill 140 -> 147 with zip + align; fin and trim did not help (off).
#[derive(Clone, Copy, Debug)]
pub struct S4Opts {
    /// Row zipper after the rigid push.
    pub zip: bool,
    /// Wrap rows by the real first-copy min x.
    pub align: bool,
    /// Choose the lattice / band by finite-block density.
    pub fin: bool,
    /// Release copies sticking out past the block's median end column.
    pub trim: bool,
}

pub fn s4() -> S4Opts {
    static O: OnceLock<S4Opts> = OnceLock::new();
    *O.get_or_init(|| {
        let f = |name: &str, d: bool| std::env::var(name).ok().map_or(d, |v| v == "1");
        S4Opts { zip: f("V3_S4_ZIP", true), align: f("V3_S4_ALIGN", true), fin: f("V3_S4_FIN", false), trim: f("V3_S4_TRIM", false) }
    })
}

/// Free space test for a candidate copy: valid against the layout and every other block copy except `skip`.
fn cand_free(lay: &Layout, shapes: &[Shape], cand: &Shape, skip: usize) -> bool {
    if !lay.can_place(cand) {
        return false;
    }
    let cb = cand.aabb().expand(GAP);
    shapes.iter().enumerate().all(|(j, s)| j == skip || !s.aabb().overlaps(&cb) || separated(cand, s, GAP_VALID))
}

/// Lower is better: copies off the sheet first, then the longest and the mean row end.
fn block_score(lay_l: f64, shapes: &[Shape], row: &[usize], nrows: usize) -> f64 {
    let mut ends = vec![f64::NEG_INFINITY; nrows];
    let mut out = 0.0;
    for (s, &r) in shapes.iter().zip(row) {
        let x1 = s.aabb().x1;
        if x1 > lay_l + 1e-9 {
            out += 1.0;
        }
        ends[r] = ends[r].max(x1);
    }
    let live: Vec<f64> = ends.into_iter().filter(|e| e.is_finite()).collect();
    if live.is_empty() {
        return 0.0;
    }
    let mx = live.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    out * 1.0e6 + mx + live.iter().sum::<f64>() / live.len() as f64
}

/// (first, last) copy of row `r` by min x.
fn row_ends(shapes: &[Shape], row: &[usize], r: usize) -> Option<(usize, usize)> {
    let mut f: Option<(usize, f64)> = None;
    let mut l: Option<(usize, f64)> = None;
    for (k, s) in shapes.iter().enumerate() {
        if row[k] != r {
            continue;
        }
        let x = s.aabb().x0;
        if f.map_or(true, |(_, v)| x < v) {
            f = Some((k, x));
        }
        if l.map_or(true, |(_, v)| x > v) {
            l = Some((k, x));
        }
    }
    Some((f?.0, l?.0))
}

/// Row zipper. A lattice row shifted by any multiple of `dx` still interlocks with its neighbour rows,
/// so after a block was pushed rigidly into place each row may move its last copy to the front
/// (position first - dx; fills the teeth of the previous block's ragged edge, shortens the row) or its
/// first copy to the back (lets the whole block settle further left, kept only when the block score
/// improves after `settle`). Every moved copy is checked exactly against the layout and the other block
/// copies. `off[k]` accumulates the translation applied to copy k. Returns the number of moves.
pub(crate) fn zipper(
    lay: &Layout,
    shapes: &mut Vec<Shape>,
    off: &mut Vec<V2>,
    row: &[usize],
    dx: f64,
    settle: &dyn Fn(&mut Vec<Shape>, &mut Vec<V2>),
    ctx: &Ctx,
) -> usize {
    let nrows = row.iter().cloned().max().map_or(0, |m| m + 1);
    let mut moves = 0;
    for _round in 0..8 {
        let mut changed = false;
        for r in 0..nrows {
            // last -> front while it fits
            for _ in 0..64 {
                if ctx.expired() {
                    return moves;
                }
                let (first, last) = match row_ends(shapes, row, r) {
                    Some(e) => e,
                    None => break,
                };
                if first == last {
                    break;
                }
                let cand = shapes[first].translated(V2::new(-dx, 0.0));
                if !cand_free(lay, shapes, &cand, last) {
                    break;
                }
                let o = off[first] + V2::new(-dx, 0.0);
                shapes[last] = cand;
                off[last] = o;
                moves += 1;
                changed = true;
            }
        }
        if changed {
            settle(shapes, off);
        }
        let mut cur = block_score(lay.l, shapes, row, nrows);
        let mut rev = false;
        for r in 0..nrows {
            if ctx.expired() {
                return moves;
            }
            let (first, last) = match row_ends(shapes, row, r) {
                Some(e) => e,
                None => continue,
            };
            if first == last {
                continue;
            }
            let cand = shapes[last].translated(V2::new(dx, 0.0));
            if !cand_free(lay, shapes, &cand, first) {
                continue;
            }
            let mut s2 = shapes.clone();
            let mut o2 = off.clone();
            s2[first] = cand;
            o2[first] = off[last] + V2::new(dx, 0.0);
            settle(&mut s2, &mut o2);
            let sc = block_score(lay.l, &s2, row, nrows);
            if sc < cur - 1e-6 {
                *shapes = s2;
                *off = o2;
                cur = sc;
                moves += 1;
                rev = true;
            }
        }
        if !changed && !rev {
            break;
        }
    }
    moves
}

/// Indices of the copies sticking out past the median row end by more than `tol` (end trimming).
pub(crate) fn trim_ends(shapes: &[Shape], row: &[usize], tol: f64) -> Vec<usize> {
    let nrows = row.iter().cloned().max().map_or(0, |m| m + 1);
    let mut ends = vec![f64::NEG_INFINITY; nrows];
    for (s, &r) in shapes.iter().zip(row) {
        ends[r] = ends[r].max(s.aabb().x1);
    }
    let mut live: Vec<f64> = ends.into_iter().filter(|e| e.is_finite()).collect();
    if live.len() < 3 {
        return Vec::new();
    }
    live.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    let med = live[live.len() / 2];
    (0..shapes.len()).filter(|&k| shapes[k].aabb().x1 > med + tol).collect()
}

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

pub(crate) fn fingerprint(inst: &Instance) -> u64 {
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
                let mut d = b.rows as f64 * it.area / (lat.u.x * inst.w);
                if s4().fin {
                    // finite r x c block (about 75% of the upper bound of kits): copies area / (x range * W)
                    let m = ((inst.ub() as f64 * 0.75).floor().max(1.0) as usize) * it.qty as usize;
                    let rows = (b.rows as usize).min(m).max(1);
                    let cols = (m + rows - 1) / rows;
                    let poses = lattice::block_poses_opt(lat, &it.shape, rows as u32, cols as u32, 0.0, 0.0, s4().align);
                    let mut bb = Aabb::EMPTY;
                    for (a, p) in poses.iter().take(m) {
                        bb = bb.union(&it.shape.transformed(cos_sin_deg(*a), *p).aabb());
                    }
                    d = m as f64 * it.area / (bb.width().max(1.0) * inst.w);
                }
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
    let mut nb = 1 + (rng.next_u64() % pr.plans.len().min(3) as u64) as usize;
    let mut top_alt = rng.next_u64() % 2 == 1;
    // ablation knobs (unset in production): V3_NB = number of lattice blocks, V3_TOPALT = 0|1
    if let Some(v) = std::env::var("V3_NB").ok().and_then(|s| s.parse::<usize>().ok()) {
        nb = v.clamp(1, pr.plans.len());
    }
    if let Some(v) = std::env::var("V3_TOPALT").ok().and_then(|s| s.parse::<u8>().ok()) {
        top_alt = v == 1;
    }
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
    build_in(inst, ctx, n, pr, nblocks, top_alt, release, rng, inst.l)
}

/// [`build`] in a strip of length `strip_l` (>= `inst.l` for the ruin-and-recreate strategy): the layout
/// has length `strip_l`, copies leaving that strip are released and the bit-grid covers it.
#[allow(clippy::too_many_arguments)]
pub(crate) fn build_in(
    inst: &Instance,
    ctx: &Ctx,
    n: u32,
    pr: &Prep,
    nblocks: usize,
    top_alt: bool,
    release: usize,
    rng: &mut Rng,
    strip_l: f64,
) -> Option<Layout> {
    let mut lay = Layout::new(strip_l, inst.w);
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
        let o4 = s4();
        let poses = lattice::block_poses_opt(&plan.lat, &it.shape, rows as u32, cols as u32, 0.0, 0.0, o4.align);
        // keep m copies: drop the extras from the last column, top rows first
        let extra = rows * cols - m;
        let mut keep: Vec<(f64, V2)> = Vec::with_capacity(m);
        let mut row_of: Vec<usize> = Vec::with_capacity(m);
        for r in 0..rows {
            for c in 0..cols {
                if c == cols - 1 && r >= rows - extra {
                    continue;
                }
                keep.push(poses[r * cols + c]);
                row_of.push(r);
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
        let mut moved: Vec<Shape> = moved.iter().map(|s| s.translated(back)).collect();
        let mut off: Vec<V2> = vec![shift + back; moved.len()];
        if o4.zip && rows > 1 {
            let settle = |s: &mut Vec<Shape>, o: &mut Vec<V2>| {
                let t = group_push(&lay, s, V2::new(-1.0, 0.0), 1.0e5);
                if t > 0.0 {
                    let d = V2::new(-t, 0.0);
                    for x in s.iter_mut() {
                        *x = x.translated(d);
                    }
                    for x in o.iter_mut() {
                        *x = *x + d;
                    }
                }
            };
            zipper(&lay, &mut moved, &mut off, &row_of, plan.lat.u.x, &settle, ctx);
        }
        let trim: Vec<usize> = if o4.trim {
            let tol = std::env::var("V3_S4_TRIMTOL").ok().and_then(|s| s.parse::<f64>().ok()).unwrap_or(0.5);
            trim_ends(&moved, &row_of, tol * plan.lat.u.x)
        } else {
            Vec::new()
        };
        // copies leaving the sheet + the `release` right-most ones of the last block are released
        let mut order: Vec<usize> = (0..moved.len()).collect();
        if bi + 1 == nblocks && release > 0 {
            order.sort_by(|&a, &b| moved[b].aabb().x1.partial_cmp(&moved[a].aabb().x1).unwrap_or(std::cmp::Ordering::Equal));
        }
        let mut released = 0usize;
        for &k in &order {
            let (a, p) = keep[k];
            let s = moved[k].clone();
            let set = (k as u32) / it.qty;
            let pos = p + off[k];
            let out = s.aabb().x1 > strip_l + 1e-9;
            let rel = bi + 1 == nblocks && released < release;
            if out || rel || trim.contains(&k) || !lay.can_place(&s) {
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
    let mut tl = TwoLevel::auto(strip_l, inst.w);
    for p in &lay.placed {
        tl.mark(&p.shape);
    }
    fill_queue(inst, ctx, &pr.orients, &mut lay, &mut tl, queue, rng)?;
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

    fn block_shapes(inst: &Instance, plan: &TypePlan, cols: usize, aligned: bool) -> (Vec<Shape>, Vec<usize>) {
        let rows = plan.rows as usize;
        let poses = lattice::block_poses_opt(&plan.lat, &inst.items[plan.item].shape, rows as u32, cols as u32, 0.0, 0.0, aligned);
        let shapes = poses.iter().map(|(a, p)| inst.items[plan.item].shape.transformed(cos_sin_deg(*a), *p)).collect();
        (shapes, (0..rows * cols).map(|k| k / cols).collect())
    }

    #[test]
    fn zipper_keeps_block_valid_and_never_worsens_the_score() {
        let ctx = ctx(20.0);
        for case in ["set_000532.json", "set_000153.json"] {
            let inst = dev(case);
            let pr = prep(&inst);
            for (pi, plan) in pr.plans.iter().take(2).enumerate() {
                for aligned in [false, true] {
                    let mut lay = Layout::new(inst.l, inst.w);
                    let (s0, _) = block_shapes(&inst, &pr.plans[0], 4, aligned);
                    for (k, s) in s0.into_iter().enumerate() {
                        let s = s.translated(V2::new(10.0, 0.0));
                        assert!(lay.can_place(&s), "{case} first block copy {k}");
                        lay.add(Placed { item: pr.plans[0].item, set_id: 0, angle_deg: 0.0, pos: V2::default(), shape: s });
                    }
                    let (s1, row) = block_shapes(&inst, plan, 5, aligned);
                    let mut moved: Vec<Shape> = s1.into_iter().map(|s| s.translated(V2::new(lay.max_x() + 3.0, 0.0))).collect();
                    let t = group_push(&lay, &moved, V2::new(-1.0, 0.0), 1.0e5);
                    for s in moved.iter_mut() {
                        *s = s.translated(V2::new(-t, 0.0));
                    }
                    let mut off = vec![V2::default(); moved.len()];
                    let n0 = moved.len();
                    let nrows = plan.rows as usize;
                    let before = block_score(inst.l, &moved, &row, nrows);
                    let lay_ref = &lay;
                    let settle = |s: &mut Vec<Shape>, o: &mut Vec<V2>| {
                        let t = group_push(lay_ref, s, V2::new(-1.0, 0.0), 1.0e5);
                        if t > 0.0 {
                            for (x, y) in s.iter_mut().zip(o.iter_mut()) {
                                *x = x.translated(V2::new(-t, 0.0));
                                *y = *y + V2::new(-t, 0.0);
                            }
                        }
                    };
                    zipper(&lay, &mut moved, &mut off, &row, plan.lat.u.x, &settle, &ctx);
                    assert_eq!(moved.len(), n0);
                    let after = block_score(inst.l, &moved, &row, nrows);
                    assert!(after <= before + 1e-6, "{case} plan {pi}: score {before} -> {after}");
                    for s in &moved {
                        assert!(lay.can_place(s), "{case} plan {pi}: copy invalid against layout");
                    }
                    for i in 0..moved.len() {
                        for j in (i + 1)..moved.len() {
                            assert!(separated(&moved[i], &moved[j], GAP_VALID), "{case} plan {pi}: copies {i},{j} too close");
                        }
                    }
                }
            }
        }
    }

    /// Manual probe of block-end quality at a fixed n (success rate and mean max_x over seeds):
    /// `V3_PROBE_CASE=set_000532.json V3_PROBE_N=20 V3_PROBE_SEEDS=16 V3_PROBE_STRAT=lattice cargo test --release --lib probe_ends -- --ignored --nocapture`
    #[test]
    #[ignore]
    fn probe_ends() {
        let case = std::env::var("V3_PROBE_CASE").unwrap_or("set_000532.json".into());
        let n: u32 = std::env::var("V3_PROBE_N").ok().and_then(|s| s.parse().ok()).unwrap_or(20);
        let seeds: u64 = std::env::var("V3_PROBE_SEEDS").ok().and_then(|s| s.parse().ok()).unwrap_or(10);
        let strat = std::env::var("V3_PROBE_STRAT").unwrap_or("lattice".into());
        let inst = dev(&case);
        let (mut ok, mut sum) = (0u32, 0.0f64);
        for s in 0..seeds {
            let c = ctx(5.0);
            let r = if strat == "stack" { crate::strat_stack::stack_fill(&inst, &c, n, s * 7919 + 1) } else { lattice_fill(&inst, &c, n, s * 7919 + 1) };
            if let Some(l) = r {
                if l.self_check().is_ok() && complete_sets(&inst, &l).len() as u32 == n {
                    ok += 1;
                    sum += l.max_x();
                }
            }
        }
        eprintln!("PROBE {case} {strat} n={n} {:?}: ok {ok}/{seeds} mean max_x {:.0}", s4(), if ok > 0 { sum / ok as f64 } else { f64::NAN });
    }

    #[test]
    fn aligned_block_poses_keep_every_pair_apart() {
        let inst = dev("set_000532.json");
        let pr = prep(&inst);
        for plan in &pr.plans {
            let (shapes, _) = block_shapes(&inst, plan, 4, true);
            for i in 0..shapes.len() {
                for j in (i + 1)..shapes.len() {
                    assert!(separated(&shapes[i], &shapes[j], GAP_VALID), "aligned block copies {i},{j} too close");
                }
            }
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
