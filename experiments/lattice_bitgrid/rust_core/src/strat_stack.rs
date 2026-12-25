//! `stack_fill` (Stage 3, task S3-A): kit-proportion Y-band stacking of lattice lanes.
//!
//! * Prep (cached per instance): up to [`MAX_BIG`] big types, for each the best [`MAX_LATS`] lattices
//!   (P1 / P2 / hex) and, per lattice, every band of rows that fits the strip width (a *lane*).
//! * Plan ([`crate::yband::plan`]): an LP over patterns (stacks of 1..4 lanes within `W`) minimizing
//!   the strip length that serves `n * qty` copies of every big type.
//! * Rounding: a pattern of length `x` turns each of its lanes into a block of `rows x cols` lattice
//!   copies (cumulative rounding per type, the last lane of a type takes the remainder).
//! * Placement: patterns left to right. Inside a pattern the lanes are stacked (first lane on the floor
//!   or flush with the top) and every lane block is pushed as one rigid group alternately along -x
//!   (against what is placed) and towards the lane below, so lanes mesh with their neighbours. Copies
//!   that fail `can_place` or leave the sheet go to the fill queue, which also holds every copy of the
//!   small types ([`crate::fill::fill_queue`]). Elastic release: if the fill fails, retry with the 3 / 7
//!   right-most lane copies released.

use crate::bitgrid::TwoLevel;
use crate::fill::{fill_queue, Copy};
use crate::geom::*;
use crate::instance::{Instance, Item};
use crate::lattice::{self, Lattice, LatticeOpts};
use crate::layout::{Layout, Placed};
use crate::solver::{Ctx, Rng};
use crate::strat_lattice::{self, Prep};
use crate::yband::{self, LaneSpec, PlanOpts};
use std::collections::HashMap;
use std::sync::{Arc, Mutex, OnceLock};

/// Types at least this fraction of the largest piece area are lane candidates.
const BIG_MIN_FRAC: f64 = 0.08;
const MAX_BIG: usize = 6;
const MAX_LATS: usize = 3;
/// Planned (and initial physical) gap between stacked lanes.
const GAP_LANE: f64 = 2.0;
/// A plan longer than this multiple of L cannot hold the target (elastic release recovers only a bit).
const MAX_LEN_FRAC: f64 = 1.04;
/// Default junction-aware planning mode (V3_SS_JC overrides): 0 = plain LP, 1 = LP + lane/pattern
/// ordering, 2 = + penalty alternatives, 3 = + 6-lane stacks, 4 = + full-length tracks.
const JC_DEFAULT: u32 = 4;

struct BigType {
    item: usize,
    lats: Vec<Lattice>,
}

#[derive(Clone, Copy, Debug)]
struct LaneInfo {
    ty: usize,
    lat: usize,
    rows: u32,
    spec: LaneSpec,
}

pub struct StackPrep {
    base: Arc<Prep>,
    big: Vec<BigType>,
    lanes: Vec<LaneInfo>,
}

/// Cached [`StackPrep`] for `inst`.
pub fn stack_prep(inst: &Instance) -> Arc<StackPrep> {
    static CACHE: OnceLock<Mutex<HashMap<u64, Arc<OnceLock<Arc<StackPrep>>>>>> = OnceLock::new();
    let key = strat_lattice::fingerprint(inst);
    let cell = {
        let mut m = CACHE.get_or_init(|| Mutex::new(HashMap::new())).lock().unwrap_or_else(|e| e.into_inner());
        m.entry(key).or_insert_with(|| Arc::new(OnceLock::new())).clone()
    };
    cell.get_or_init(|| Arc::new(build_stack_prep(inst))).clone()
}

fn env_f64(name: &str) -> Option<f64> {
    std::env::var(name).ok().and_then(|s| s.parse::<f64>().ok())
}

fn build_stack_prep(inst: &Instance) -> StackPrep {
    let base = strat_lattice::prep(inst);
    let mut order: Vec<usize> = (0..inst.items.len()).collect();
    order.sort_by(|&a, &b| inst.items[b].area.partial_cmp(&inst.items[a].area).unwrap_or(std::cmp::Ordering::Equal));
    let amax = inst.items[order[0]].area;
    let frac = env_f64("V3_SS_FRAC").unwrap_or(BIG_MIN_FRAC);
    let mut big: Vec<BigType> = Vec::new();
    let mut lanes: Vec<LaneInfo> = Vec::new();
    for &i in order.iter().take(MAX_BIG) {
        let it = &inst.items[i];
        if it.area < frac * amax {
            break;
        }
        let lats: Vec<Lattice> = match &it.shape {
            Shape::Poly(p) => {
                let opts = LatticeOpts { time_limit_ms: 1200, ..Default::default() };
                lattice::best_lattices(p, inst.mode, inst.tilt, &opts).into_iter().take(MAX_LATS).collect()
            }
            Shape::Circle(c) => vec![lattice::hex_lattice(c.r)],
        };
        let ty = big.len();
        let mut any = false;
        for (li, lat) in lats.iter().enumerate() {
            for b in lattice::bands(lat, &it.shape, inst.w) {
                lanes.push(LaneInfo { ty, lat: li, rows: b.rows, spec: LaneSpec { ty, height: b.height, rate: b.copies_per_mm } });
                any = true;
            }
        }
        if any {
            if std::env::var("V3_SS_DEBUG").is_ok() {
                for (li, lat) in lats.iter().enumerate() {
                    let mut s = String::new();
                    for b in lattice::bands(lat, &it.shape, inst.w) {
                        let a = row_amp(lat, &it.shape, b.rows);
                        s.push_str(&format!(" r{}:{:.0}", b.rows, a));
                    }
                    eprintln!("type {ty} lat {li} {:?} dens {:.3} dx {:.0} ang {:.1} v=({:.0},{:.0}) amp:{s}", lat.kind, lat.density, lat.u.x, lat.angle_deg, lat.v.x, lat.v.y);
                }
            }
            big.push(BigType { item: i, lats });
        }
    }
    StackPrep { base, big, lanes }
}

/// Ragged-end amplitude (mm) of a block of `rows` rows: spread of the left ends of the rows after the
/// stagger is wrapped modulo dx.
fn row_amp(lat: &Lattice, local: &Shape, rows: u32) -> f64 {
    let poses = lattice::block_poses(lat, local, rows, 2, 0.0, 0.0);
    let mut lo = f64::INFINITY;
    let mut hi = f64::NEG_INFINITY;
    for r in 0..rows as usize {
        let (a, p) = poses[r * 2];
        let x0 = local.transformed(cos_sin_deg(a), p).aabb().x0;
        lo = lo.min(x0);
        hi = hi.max(x0);
    }
    hi - lo
}

/// Seed-dependent configuration.
struct Cfg {
    /// Per big type: Some(k) = only lattice k, None = all.
    lat_pick: Vec<Option<usize>>,
    credit: f64,
    /// 0 = every segment stacks from the floor, 1 = alternate floor / top, 2 = every segment from the top.
    top_mode: u32,
    flip: bool,
    type_rank: Vec<u64>,
}

fn make_cfg(sp: &StackPrep, rng: &mut Rng) -> Cfg {
    let all = rng.next_u64() % 2 == 0;
    let mut lat_pick = Vec::new();
    for b in &sp.big {
        if all || b.lats.len() == 1 {
            lat_pick.push(None);
        } else {
            // best lattice twice as likely as the others
            let r = (rng.next_u64() % (b.lats.len() as u64 + 1)) as usize;
            lat_pick.push(Some(r.saturating_sub(1).min(b.lats.len() - 1)));
        }
    }
    let credit = [0.0, 0.0, 0.25, 0.5][(rng.next_u64() % 4) as usize];
    let top_mode = [0u32, 1, 2, 2][(rng.next_u64() % 4) as usize];
    let flip = rng.next_u64() % 2 == 1;
    let type_rank: Vec<u64> = (0..sp.big.len()).map(|_| rng.next_u64()).collect();
    let mut cfg = Cfg { lat_pick, credit, top_mode, flip, type_rank };
    // ablation knobs (unset in production)
    if let Some(v) = env_f64("V3_SS_CREDIT") {
        cfg.credit = v;
    }
    if let Some(v) = env_f64("V3_SS_TOP") {
        cfg.top_mode = v as u32;
    }
    if let Some(v) = env_f64("V3_SS_LAT") {
        if v >= 0.0 {
            for (k, p) in cfg.lat_pick.iter_mut().enumerate() {
                *p = Some((v as usize).min(sp.big[k].lats.len() - 1));
            }
        } else {
            cfg.lat_pick.iter_mut().for_each(|p| *p = None);
        }
    }
    cfg
}

/// A lane block with its copies at the origin.
struct Block {
    keep: Vec<(f64, V2)>,
    /// column of each kept copy and the number of columns
    col: Vec<usize>,
    row_of: Vec<usize>,
    cols: usize,
    shapes: Vec<Shape>,
    bb: Aabb,
}

fn make_block(it: &Item, lat: &Lattice, rows: usize, m: usize) -> Block {
    let rows = rows.min(m).max(1);
    let cols = (m + rows - 1) / rows;
    let poses = lattice::block_poses_opt(lat, &it.shape, rows as u32, cols as u32, 0.0, 0.0, strat_lattice::s4().align);
    let extra = rows * cols - m;
    let mut keep = Vec::with_capacity(m);
    let mut col = Vec::with_capacity(m);
    let mut row_of = Vec::with_capacity(m);
    for r in 0..rows {
        for c in 0..cols {
            if c == cols - 1 && r >= rows - extra {
                continue;
            }
            keep.push(poses[r * cols + c]);
            col.push(c);
            row_of.push(r);
        }
    }
    let mut bb = Aabb::EMPTY;
    let shapes: Vec<Shape> = keep.iter().map(|(a, p)| it.shape.transformed(cos_sin_deg(*a), *p)).collect();
    for s in &shapes {
        bb = bb.union(&s.aabb());
    }
    Block { keep, col, row_of, cols, shapes, bb }
}

pub(crate) fn group_push(lay: &Layout, shapes: &[Shape], d: V2, tmax: f64) -> f64 {
    let mut t = tmax;
    for s in shapes {
        t = t.min(lay.push_limit(s, d, t));
        if t <= 0.0 {
            return 0.0;
        }
    }
    if t.is_finite() {
        t
    } else {
        0.0
    }
}

/// Orders patterns so that neighbours share lanes in the same slot.
fn order_patterns(pats: &[Vec<usize>], rng: &mut Rng) -> Vec<usize> {
    let n = pats.len();
    if n <= 1 {
        return (0..n).collect();
    }
    let score = |a: usize, b: usize| -> usize { prefix_eq(&pats[a], &pats[b]) };
    let mut left: Vec<usize> = (0..n).collect();
    let first = left.remove((rng.next_u64() % n as u64) as usize);
    let mut out = vec![first];
    while !left.is_empty() {
        let last = *out.last().unwrap();
        let mut best = (0usize, 0usize, 0u64);
        for (k, &c) in left.iter().enumerate() {
            let sc = (score(last, c), rng.next_u64());
            if k == 0 || sc > (best.1, best.2) {
                best = (k, sc.0, sc.1);
            }
        }
        out.push(left.remove(best.0));
    }
    out
}

struct SegLane {
    li: usize,
    copies: usize,
    /// Set when this lane continues the block of an earlier segment (same stack prefix): nothing is
    /// placed here, its copies were added to the owner `(segment, index)`.
    owner: Option<(usize, usize)>,
}

struct Seg {
    up: bool,
    lanes: Vec<SegLane>,
}

/// Number of leading equal entries.
fn prefix_eq(a: &[usize], b: &[usize]) -> usize {
    a.iter().zip(b).take_while(|(x, y)| x == y).count()
}

/// Stack-fill strategy.
pub fn stack_fill(inst: &Instance, ctx: &Ctx, n: u32, seed: u64) -> Option<Layout> {
    if n == 0 {
        return Some(Layout::new(inst.l, inst.w));
    }
    let sp = stack_prep(inst);
    if sp.big.is_empty() {
        return strat_lattice::grid_fill(inst, ctx, n, seed);
    }
    let mut rng = Rng::new(seed ^ 0x57AC_0001);
    let cfg = make_cfg(&sp, &mut rng);
    // lanes allowed for this seed
    let allowed: Vec<usize> = (0..sp.lanes.len())
        .filter(|&k| {
            let l = &sp.lanes[k];
            cfg.lat_pick[l.ty].map_or(true, |p| p == l.lat)
        })
        .collect();
    let specs: Vec<LaneSpec> = allowed.iter().map(|&k| sp.lanes[k].spec).collect();
    let demand: Vec<f64> = sp.big.iter().map(|b| (n * inst.items[b.item].qty) as f64).collect();
    let popts = PlanOpts { gap: GAP_LANE, max_k: 4, credit: cfg.credit, lane_pen: 0.0, unit: 0.25 };
    let jc_mode = env_f64("V3_SS_JC").map_or(JC_DEFAULT, |v| v as u32);
    let mut pats: Vec<(Vec<usize>, f64)>;
    let plan_len: f64;
    let plan_pats: usize;
    if jc_mode == 0 {
        let plan = yband::plan(&specs, &demand, inst.w, &popts)?;
        plan_len = plan.length;
        plan_pats = plan.patterns.len();
        // patterns as sorted lane lists (global lane index), lanes ordered by type rank
        pats = plan
            .patterns
            .iter()
            .map(|p| {
                let mut v: Vec<usize> = p.lanes.iter().map(|&k| allowed[k]).collect();
                v.sort_by_key(|&g| (cfg.type_rank[sp.lanes[g].ty], sp.lanes[g].lat, sp.lanes[g].rows));
                (v, p.length)
            })
            .collect();
        let ord = order_patterns(&pats.iter().map(|p| p.0.clone()).collect::<Vec<_>>(), &mut rng);
        pats = ord.iter().map(|&k| pats[k].clone()).collect();
    } else {
        // junction-aware plan: a pool of near-optimal plans, each with the best pattern / lane order
        let ec: Vec<f64> = allowed
            .iter()
            .map(|&k| {
                let l = &sp.lanes[k];
                0.5 * (l.rows as f64 / l.spec.rate) * l.spec.height / inst.w
            })
            .collect();
        let jw = env_f64("V3_SS_JW").unwrap_or(1.0);
        let merge = cfg.top_mode != 1 && std::env::var("V3_SS_MERGE").map_or(true, |v| v != "0");
        // the plan depends on the allowed lanes, credit, n and mode only: cache it (restarts repeat them)
        let mut key = strat_lattice::fingerprint(inst) ^ ((n as u64) << 40) ^ ((jc_mode as u64) << 52) ^ (merge as u64) << 56;
        for (v, x) in [cfg.credit, jw].iter().enumerate() {
            key = key.wrapping_mul(0x0100_0000_01b3) ^ x.to_bits() ^ v as u64;
        }
        for &k in &allowed {
            key = key.wrapping_mul(0x0100_0000_01b3) ^ k as u64;
        }
        static PLANS: OnceLock<Mutex<HashMap<u64, Option<yband::Arranged>>>> = OnceLock::new();
        let hit = PLANS.get_or_init(|| Mutex::new(HashMap::new())).lock().unwrap_or_else(|e| e.into_inner()).get(&key).cloned();
        let a = match hit {
            Some(a) => a?,
            None => {
                let t0 = std::time::Instant::now();
                let a = yband::best_plan(&specs, &ec, &demand, inst.w, &popts, jc_mode, merge, jw, seed ^ 0x9E37_79B9);
                if std::env::var("V3_SS_DEBUG").is_ok() {
                    eprintln!("[stack n={n}] best_plan {:.0} ms", t0.elapsed().as_secs_f64() * 1e3);
                }
                let mut m = PLANS.get_or_init(|| Mutex::new(HashMap::new())).lock().unwrap_or_else(|e| e.into_inner());
                if m.len() > 4096 {
                    m.clear();
                }
                m.insert(key, a.clone());
                a?
            }
        };
        plan_len = a.length;
        plan_pats = a.patterns.len();
        if std::env::var("V3_SS_DEBUG").is_ok() {
            eprintln!("[stack n={n}] jc variant {} len {:.0} junction {:.0}", a.variant, a.length, a.junction);
        }
        pats = a.patterns.iter().map(|p| (p.lanes.iter().map(|&k| allowed[k]).collect(), p.length)).collect();
    }
    if plan_len > MAX_LEN_FRAC * inst.l {
        if std::env::var("V3_SS_DEBUG").is_ok() {
            eprintln!("[stack n={n}] plan too long {:.0}", plan_len);
        }
        return None;
    }

    // copies per lane, cumulative rounding per type
    let nt = sp.big.len();
    let total: Vec<usize> = demand.iter().map(|&d| d as usize).collect();
    let mut last_seen = vec![(usize::MAX, usize::MAX); nt];
    for (si, (v, _)) in pats.iter().enumerate() {
        for (j, &g) in v.iter().enumerate() {
            last_seen[sp.lanes[g].ty] = (si, j);
        }
    }
    let mut cum = vec![0.0f64; nt];
    let mut assigned = vec![0usize; nt];
    let mut segs: Vec<Seg> = Vec::new();
    let merge = std::env::var("V3_SS_MERGE").map_or(true, |v| v != "0");
    // previous pattern: lanes, direction, and the block owning each slot
    let mut prev: Option<(Vec<usize>, bool, Vec<Option<(usize, usize)>>)> = None;
    for (si, (v, len)) in pats.iter().enumerate() {
        let up = match cfg.top_mode {
            0 => true,
            1 => (si % 2 == 0) != cfg.flip,
            _ => false,
        };
        let cur_idx = segs.len();
        let mut seg: Vec<SegLane> = Vec::new();
        let mut owners: Vec<Option<(usize, usize)>> = vec![None; v.len()];
        for (j, &g) in v.iter().enumerate() {
            let l = &sp.lanes[g];
            let ty = l.ty;
            cum[ty] += l.spec.rate * len;
            let rem = total[ty] - assigned[ty];
            let rows = l.rows as usize;
            let want = if last_seen[ty] == (si, j) {
                rem
            } else {
                let cols = ((cum[ty] - assigned[ty] as f64) / rows as f64 + 0.5).floor().max(0.0) as usize;
                (cols * rows).min(rem)
            };
            assigned[ty] += want;
            let merged = match &prev {
                Some((pv, pup, pown)) if merge && *pup == up && prefix_eq(pv, v) > j => pown[j],
                _ => None,
            };
            if let Some(o) = merged {
                segs[o.0].lanes[o.1].copies += want;
                seg.push(SegLane { li: g, copies: 0, owner: Some(o) });
                owners[j] = Some(o);
            } else if want > 0 {
                owners[j] = Some((cur_idx, seg.len()));
                seg.push(SegLane { li: g, copies: want, owner: None });
            }
        }
        prev = Some((v.clone(), up, owners));
        if !seg.is_empty() {
            segs.push(Seg { up, lanes: seg });
        }
    }

    // placement
    let mut lay = Layout::new(inst.l, inst.w);
    let mut queue: Vec<Copy> = Vec::new();
    let mut cnt = vec![0usize; nt];
    let mut last_col: Vec<usize> = Vec::new();
    let mut first_col: Vec<usize> = Vec::new();
    let mut edges: Vec<Vec<f64>> = segs.iter().map(|s| vec![0.0; s.lanes.len()]).collect();
    for (si, seg) in segs.iter().enumerate() {
        let up = seg.up;
        let mut edge = if up { 0.0 } else { inst.w };
        for (sj, sl) in seg.lanes.iter().enumerate() {
            if ctx.expired() {
                return None;
            }
            if let Some(o) = sl.owner {
                edge = edges[o.0][o.1];
                edges[si][sj] = edge;
                continue;
            }
            let l = &sp.lanes[sl.li];
            let b = &sp.big[l.ty];
            let it = &inst.items[b.item];
            let blk = make_block(it, &b.lats[l.lat], l.rows as usize, sl.copies);
            let dy = if up { edge - blk.bb.y0 } else { edge - blk.bb.y1 };
            let dx = lay.max_x() + 2.0 * GAP - blk.bb.x0;
            let shift = V2::new(dx, dy);
            let mut moved: Vec<Shape> = blk.shapes.iter().map(|s| s.translated(shift)).collect();
            let mut off: Vec<V2> = vec![shift; moved.len()];
            let ydir = if up { -1.0 } else { 1.0 };
            let ycap = 0.5 * blk.bb.height() / (l.rows as f64) + 5.0;
            // rigid settle: alternately along -x (against what is placed) and towards the lane below
            let settle = |moved: &mut Vec<Shape>, off: &mut Vec<V2>| {
                for _ in 0..4 {
                    let tx = group_push(&lay, moved, V2::new(-1.0, 0.0), 1.0e5);
                    if tx > 0.0 {
                        let d = V2::new(-tx, 0.0);
                        for (s, o) in moved.iter_mut().zip(off.iter_mut()) {
                            *s = s.translated(d);
                            *o = *o + d;
                        }
                    }
                    let ty = group_push(&lay, moved, V2::new(0.0, ydir), ycap);
                    if ty > 0.0 {
                        let d = V2::new(0.0, ydir * ty);
                        for (s, o) in moved.iter_mut().zip(off.iter_mut()) {
                            *s = s.translated(d);
                            *o = *o + d;
                        }
                    }
                    if tx < 0.05 && ty < 0.05 {
                        break;
                    }
                }
            };
            settle(&mut moved, &mut off);
            let mut col_of = blk.col.clone();
            if strat_lattice::s4().zip && l.rows > 1 {
                let nz = strat_lattice::zipper(&lay, &mut moved, &mut off, &blk.row_of, b.lats[l.lat].u.x, &settle, ctx);
                if nz > 0 {
                    // columns by x rank inside each row
                    for r in 0..l.rows as usize {
                        let mut ks: Vec<usize> = (0..moved.len()).filter(|&k| blk.row_of[k] == r).collect();
                        ks.sort_by(|&a, &c| moved[a].aabb().x0.partial_cmp(&moved[c].aabb().x0).unwrap_or(std::cmp::Ordering::Equal));
                        for (rank, k) in ks.into_iter().enumerate() {
                            col_of[k] = rank;
                        }
                    }
                }
            }
            let mut bb = Aabb::EMPTY;
            for s in &moved {
                bb = bb.union(&s.aabb());
            }
            edge = if up { bb.y1 + GAP_LANE } else { bb.y0 - GAP_LANE };
            edges[si][sj] = edge;
            let qty = it.qty as usize;
            for (k, s) in moved.into_iter().enumerate() {
                let set = (cnt[l.ty] / qty) as u32;
                cnt[l.ty] += 1;
                if lay.can_place(&s) {
                    let (a, p) = blk.keep[k];
                    let idx = lay.add(Placed { item: b.item, set_id: set, angle_deg: norm_deg(a), pos: p + off[k], shape: s });
                    let c = col_of[k];
                    if blk.cols > 1 && c + 1 == blk.cols {
                        last_col.push(idx);
                    }
                    if blk.cols > 2 && c == 0 {
                        first_col.push(idx);
                    }
                } else {
                    queue.push(Copy { item: b.item, set });
                }
            }
        }
    }
    // safety net: copies of a big type not covered by any lane
    let mut is_big = vec![false; inst.items.len()];
    for (ty, b) in sp.big.iter().enumerate() {
        is_big[b.item] = true;
        let qty = inst.items[b.item].qty as usize;
        for j in cnt[ty]..total[ty] {
            queue.push(Copy { item: b.item, set: (j / qty) as u32 });
        }
    }
    for (i, it) in inst.items.iter().enumerate() {
        if is_big[i] {
            continue;
        }
        for j in 0..n * it.qty {
            queue.push(Copy { item: i, set: j / it.qty });
        }
    }
    // fill, with elastic release of the right-most lane copies
    let nlane = lay.placed.len();
    if std::env::var("V3_SS_DEBUG").is_ok() {
        let big_q = queue.iter().filter(|c| is_big[c.item]).count();
        eprintln!(
            "[stack n={n}] plan len {:.0} pats {} segs {} lanes placed {} big queued {} total queued {} max_x {:.0} credit {} top {}",
            plan_len,
            plan_pats,
            segs.len(),
            nlane,
            big_q,
            queue.len(),
            lay.max_x(),
            cfg.credit,
            cfg.top_mode
        );
        if let Ok(base) = std::env::var("V3_SS_DUMP") {
            let mut pl = Vec::new();
            for p in &lay.placed {
                let pid = &inst.items[p.item].id;
                match &p.shape {
                    Shape::Circle(c) => pl.push(serde_json::json!({"set_id": p.set_id, "piece_id": pid, "center": [c.c.x, c.c.y]})),
                    Shape::Poly(poly) => {
                        let vs: Vec<[f64; 2]> = poly.pts.iter().map(|q| [q.x, q.y]).collect();
                        pl.push(serde_json::json!({"set_id": p.set_id, "piece_id": pid, "vertices": vs}));
                    }
                }
            }
            let _ = std::fs::write(format!("{base}_n{n}.json"), serde_json::json!({ "placements": pl }).to_string());
        }
        for (si, seg) in segs.iter().enumerate() {
            let d: Vec<String> = seg.lanes.iter().map(|s| format!("t{}r{}x{}{}", sp.lanes[s.li].ty, sp.lanes[s.li].rows, s.copies, if s.owner.is_some() { "m" } else { "" })).collect();
            eprintln!("   seg {si}: {}", d.join(" "));
        }
    }
    let relmode = env_f64("V3_SS_REL").unwrap_or(0.0) as u8;
    let mut attempts: Vec<(u8, usize)> = Vec::new();
    if relmode > 0 {
        attempts.push((relmode, 0));
    }
    attempts.extend([(0, 0), (0, 3), (0, 7)]);
    for (mode, release) in attempts {
        if ctx.expired() {
            return None;
        }
        let mut lay2 = lay.clone();
        let mut q2 = queue.clone();
        let mut idx: Vec<usize> = Vec::new();
        if mode >= 1 {
            idx.extend(&last_col);
        }
        if mode >= 2 {
            idx.extend(&first_col);
        }
        if release > 0 {
            let mut all: Vec<usize> = (0..nlane).collect();
            all.sort_by(|&a, &b| lay2.placed[b].shape.aabb().x1.partial_cmp(&lay2.placed[a].shape.aabb().x1).unwrap_or(std::cmp::Ordering::Equal));
            all.truncate(release.min(nlane));
            idx.extend(all);
        }
        if !idx.is_empty() {
            idx.sort_unstable_by(|a, b| b.cmp(a));
            idx.dedup();
            for k in idx {
                let p = lay2.remove(k);
                q2.push(Copy { item: p.item, set: p.set_id });
            }
        }
        let mut tl = TwoLevel::auto(inst.l, inst.w);
        for p in &lay2.placed {
            tl.mark(&p.shape);
        }
        let mut r = rng.clone();
        if fill_queue(inst, ctx, &sp.base.orients, &mut lay2, &mut tl, q2, &mut r).is_some() {
            return Some(lay2);
        }
    }
    None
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

    /// Manual probe: `V3_PROBE_CASE=set_000532.json V3_PROBE_N=21 V3_PROBE_SEEDS=12 cargo test --release --lib probe -- --ignored --nocapture`
    #[test]
    #[ignore]
    fn probe() {
        let case = std::env::var("V3_PROBE_CASE").unwrap_or("set_000532.json".into());
        let n: u32 = std::env::var("V3_PROBE_N").ok().and_then(|s| s.parse().ok()).unwrap_or(20);
        let seeds: u64 = std::env::var("V3_PROBE_SEEDS").ok().and_then(|s| s.parse().ok()).unwrap_or(10);
        let mut inst = dev(&case);
        // V3_PROBE_LSCALE=1.2: longer strip so every seed succeeds and the final max_x is a continuous score
        if let Some(sc) = env_f64("V3_PROBE_LSCALE") {
            inst.l *= sc;
        }
        let mut ok = 0;
        let mut sum_x = 0.0;
        let t = Instant::now();
        for s in 0..seeds {
            let r = stack_fill(&inst, &ctx(20.0), n, s * 7919 + 1);
            let good = r.as_ref().map_or(false, |l| l.self_check().is_ok() && complete_sets(&inst, l).len() as u32 == n);
            if good {
                sum_x += r.as_ref().unwrap().max_x();
            }
            eprintln!("seed {s}: {}", if good { "OK" } else { "fail" });
            ok += good as u32;
        }
        eprintln!("PROBE {case} n={n}: {ok}/{seeds} ok, mean max_x {:.0}, {:.1}s", sum_x / ok.max(1) as f64, t.elapsed().as_secs_f64());
    }

    #[test]
    fn small_instance_stack_fill_is_valid() {
        let text = r#"{"L": 2000, "W": 500, "pieces": [
            {"id": "big", "quantity": 2, "vertices": [[0,0],[200,0],[200,120],[60,120],[0,60]]},
            {"id": "b2", "quantity": 1, "vertices": [[0,0],[150,0],[150,100],[0,100]]},
            {"id": "mid", "quantity": 1, "vertices": [[0,0],[80,0],[40,70]]},
            {"id": "c", "quantity": 1, "radius": 30}]}"#;
        let inst = Instance::from_str(text, None, 0.0).unwrap();
        for seed in 0..4 {
            let lay = stack_fill(&inst, &ctx(10.0), 5, seed).expect("5 kits must fit");
            assert!(lay.self_check().is_ok());
            assert_eq!(complete_sets(&inst, &lay).len(), 5);
        }
    }

    #[test]
    fn real_case_stack_fill_is_valid_and_complete() {
        let inst = dev("set_000018.json");
        let n = (inst.ub() as f64 * 0.6).floor() as u32;
        let lay = stack_fill(&inst, &ctx(30.0), n, 3).expect("60% of ub must fit");
        assert!(lay.self_check().is_ok());
        assert_eq!(complete_sets(&inst, &lay).len() as u32, n);
    }
}
