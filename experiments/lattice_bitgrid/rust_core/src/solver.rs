//! Solver driver (Stage 1 baseline + framework; owner: solver task; Stage 2 adds Target-(N+1)-First,
//! lattice blocks and Elastic Release as further strategies).
//!
//! CONTRACT (keep these names and signatures; add helpers freely; see `CONTRACTS.md`):
//!
//! * `solve` never panics on valid input, never runs past `t0 + budget_s - safety_s`, and whenever it
//!   finds a better layout (more complete sets, ties broken by smaller max x) it writes it atomically
//!   to `opts.output` (`instance::write_atomic` + `instance::solution_value`), after
//!   `Layout::self_check` passed. The returned layout is the best one and passed `self_check`.
//! * Threads: `opts.threads` (default 3) workers with different seeds / orders; std::thread only.
//! * Events: JSON lines appended to `opts.events` ({"t": seconds, "event": ..., ...}).
//!
//! # Strategy framework
//!
//! A strategy is `fn(&Instance, &Ctx, target_n: u32, seed: u64) -> Option<Layout>`. It must return a
//! layout that holds `target_n` COMPLETE sets (set ids `0..target_n`, every item exactly `qty` times per
//! set) or `None` when it cannot. Rules for a strategy:
//!
//! * It checks `ctx.expired()` inside its loops and returns `None` once it is true (deadline passed or
//!   `ctx.cancel` set). It never writes files and never spawns work that outlives the call.
//! * Every piece it places must pass `Layout::can_place`; the driver re-runs `Layout::self_check` and
//!   drops a layout that fails, so a buggy strategy costs time but never validity.
//! * The seed makes the run deterministic; the driver passes a different seed per thread and attempt.
//!
//! To add a strategy: write the function (see [`bl_greedy`]) and add one `Strategy { name, run }` entry
//! to [`STRATEGIES`]. For each attempt the driver tries the strategies in registry order and takes the
//! first `Some`, so put better (usually slower) strategies first and keep [`bl_greedy`] last as the
//! always-works fallback. The driver (binary search over `target_n`, threads, deadline, best-so-far,
//! atomic writes, events) needs no change.

use crate::geom::*;
use crate::instance::{complete_sets, solution_value, write_atomic, Instance, Mode};
use crate::layout::{Layout, Placed};
use serde_json::json;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};
use std::time::{Duration, Instant};

#[derive(Clone, Debug)]
pub struct SolveOptions {
    pub budget_s: f64,
    /// Seconds kept free before the budget ends (writes, process exit).
    pub safety_s: f64,
    pub seed: u64,
    pub threads: usize,
    pub output: Option<PathBuf>,
    pub events: Option<PathBuf>,
    pub t0: Instant,
}

impl SolveOptions {
    pub fn new(budget_s: f64) -> SolveOptions {
        SolveOptions { budget_s, safety_s: 6.0, seed: 42, threads: 3, output: None, events: None, t0: Instant::now() }
    }
}

#[derive(Clone, Debug)]
pub struct SolveResult {
    pub layout: Layout,
    pub n_sets: u32,
    pub stats: serde_json::Value,
}

// ------------------------------------------------------------------------------------------------
// Framework
// ------------------------------------------------------------------------------------------------

/// What every strategy receives: the hard deadline and a cancel flag shared by all workers.
#[derive(Clone, Debug)]
pub struct Ctx {
    pub deadline: Instant,
    pub cancel: Arc<AtomicBool>,
}

impl Ctx {
    /// True once the deadline has passed or the run was cancelled.
    #[inline]
    pub fn expired(&self) -> bool {
        self.cancel.load(Ordering::Relaxed) || Instant::now() >= self.deadline
    }
}

pub type StrategyFn = fn(&Instance, &Ctx, u32, u64) -> Option<Layout>;

#[derive(Clone, Copy)]
pub struct Strategy {
    pub name: &'static str,
    pub run: StrategyFn,
    /// Primary strategies form the portfolio: attempt k of worker tid runs primary (tid + k) mod P.
    /// Non-primary ones are fallbacks, run only while nothing has been found yet.
    pub primary: bool,
    /// In the default portfolio (env `V3_STRATEGIES` unset). Opt-in strategies (false) run only when named
    /// in `V3_STRATEGIES` (ablation waves), so a new strategy never changes the default before it has won.
    pub in_default: bool,
}

/// Registry. Primaries rotate across workers and attempts (a portfolio over threads); fallbacks run
/// only until the first success.
pub static STRATEGIES: &[Strategy] = &[
    // default since GHA seq 3 (300 s, 30 DEV30 cases: 539 vs 535 sets, 4 wins / 26 ties / 0 losses vs the
    // old default) and the S4-C row zipper (local 8 cases 30 s: 147 vs 145)
    Strategy { name: "stack_fill", run: crate::strat_stack::stack_fill, primary: true, in_default: true },
    Strategy { name: "lattice_rr", run: crate::strat_rr::lattice_rr, primary: true, in_default: false },
    Strategy { name: "rr_next", run: crate::strat_next::rr_next, primary: true, in_default: false },
    Strategy { name: "lattice_fill", run: crate::strat_lattice::lattice_fill, primary: true, in_default: true },
    Strategy { name: "grid_fill", run: crate::strat_lattice::grid_fill, primary: true, in_default: true },
    Strategy { name: "bl_greedy", run: bl_greedy, primary: false, in_default: true },
];

/// Registry entries in use: the default portfolio, or the names listed in `V3_STRATEGIES` (comma
/// separated, unknown names ignored) plus every fallback. An empty selection falls back to the default.
pub fn select_strategies(env: Option<&str>) -> Vec<&'static Strategy> {
    let default: Vec<&'static Strategy> = STRATEGIES.iter().filter(|s| s.in_default).collect();
    let Some(v) = env.map(str::trim).filter(|v| !v.is_empty()) else { return default };
    let want: Vec<&str> = v.split(',').map(str::trim).filter(|s| !s.is_empty()).collect();
    let mut out: Vec<&'static Strategy> = STRATEGIES.iter().filter(|s| want.contains(&s.name)).collect();
    if !out.iter().any(|s| s.primary) {
        return default;
    }
    for s in STRATEGIES.iter().filter(|s| !s.primary) {
        if !out.iter().any(|o| o.name == s.name) {
            out.push(s);
        }
    }
    out
}

/// Small deterministic generator (splitmix64); the crate has no `rand` dependency.
#[derive(Clone, Debug)]
pub struct Rng(u64);

impl Rng {
    pub fn new(seed: u64) -> Rng {
        Rng(seed ^ 0x9E37_79B9_7F4A_7C15)
    }
    pub fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    /// Uniform in [0, 1).
    pub fn f64(&mut self) -> f64 {
        (self.next_u64() >> 11) as f64 / (1u64 << 53) as f64
    }
}

// ------------------------------------------------------------------------------------------------
// Baseline strategy: bottom-left greedy
// ------------------------------------------------------------------------------------------------

/// Convex hull (monotone chain), counter-clockwise, no repeated first point.
fn convex_hull(pts: &[V2]) -> Vec<V2> {
    let mut p: Vec<V2> = pts.to_vec();
    p.sort_by(|a, b| a.x.partial_cmp(&b.x).unwrap_or(std::cmp::Ordering::Equal).then(a.y.partial_cmp(&b.y).unwrap_or(std::cmp::Ordering::Equal)));
    p.dedup_by(|a, b| a.x == b.x && a.y == b.y);
    if p.len() < 3 {
        return p;
    }
    let mut h: Vec<V2> = Vec::with_capacity(2 * p.len());
    for &q in &p {
        while h.len() >= 2 && (h[h.len() - 1] - h[h.len() - 2]).cross(q - h[h.len() - 2]) <= 0.0 {
            h.pop();
        }
        h.push(q);
    }
    let lower = h.len() + 1;
    for &q in p.iter().rev().skip(1) {
        while h.len() >= lower && (h[h.len() - 1] - h[h.len() - 2]).cross(q - h[h.len() - 2]) <= 0.0 {
            h.pop();
        }
        h.push(q);
    }
    h.pop();
    h
}

/// Rotation (degrees) that puts a convex-hull edge on the x axis with the smallest bounding box.
fn mbr_angle(poly: &Polygon) -> Option<f64> {
    let h = convex_hull(&poly.pts);
    if h.len() < 3 {
        return None;
    }
    let mut best: Option<(f64, f64)> = None;
    for i in 0..h.len() {
        let e = h[(i + 1) % h.len()] - h[i];
        let len = e.norm();
        if len <= 1e-12 {
            continue;
        }
        let cs = (e.x / len, -e.y / len); // rotation by -theta
        let b = Aabb::of_points(&h.iter().map(|p| p.rotate(cs)).collect::<Vec<_>>());
        let area = b.width() * b.height();
        if best.map_or(true, |(a, _)| area < a) {
            best = Some((area, (-e.y).atan2(e.x).to_degrees()));
        }
    }
    best.map(|(_, a)| a)
}

/// Allowed pose angles (degrees) of item `i` under the instance mode.
fn allowed_angles(inst: &Instance, i: usize) -> Vec<f64> {
    let it = &inst.items[i];
    if it.is_circle() {
        return vec![0.0];
    }
    match inst.mode {
        Mode::Z => {
            let mut v = vec![0.0, 90.0, 180.0, 270.0];
            if let Shape::Poly(p) = &it.shape {
                if let Some(m) = mbr_angle(p) {
                    let m = norm_deg(m);
                    let r = m.rem_euclid(90.0);
                    if r > 1e-6 && 90.0 - r > 1e-6 {
                        for k in 0..4 {
                            v.push(norm_deg(m + 90.0 * k as f64));
                        }
                    }
                }
            }
            v
        }
        mode => {
            let mut v = Vec::new();
            for &b in mode.base_angles() {
                v.push(b);
                if inst.tilt > 0.0 {
                    for o in [-1.0, 1.0, -0.5, 0.5] {
                        v.push(norm_deg(b + o * inst.tilt));
                    }
                }
            }
            v.retain(|a| mode.allows(*a, inst.tilt));
            v
        }
    }
}

/// One pre-rotated orientation of an item.
pub(crate) struct Orient {
    pub(crate) angle: f64,
    pub(crate) shape: Shape,
    /// Lower-left corner of the rotated shape's box and its size.
    bx0: f64,
    by0: f64,
    w: f64,
    h: f64,
}

pub(crate) fn orientations(inst: &Instance, i: usize) -> Vec<Orient> {
    let mut out = Vec::new();
    for a in allowed_angles(inst, i) {
        let s = inst.items[i].shape.rotated_deg(a);
        let b = s.aabb();
        out.push(Orient { angle: norm_deg(a), shape: s, bx0: b.x0, by0: b.y0, w: b.width(), h: b.height() });
    }
    out
}

struct Cand {
    x1: f64,
    y0: f64,
    oi: usize,
    pos: V2,
    shape: Shape,
}

/// Random y levels (fractions of the free height) tried per piece, and drops from the top edge.
const Y_LEVELS: usize = 2;
const DROPS: usize = 1;
const SETTLE_ITERS: usize = 16;

/// `Layout::can_place` with a cap far above `GAP_VALID`. Base-file bug: `poly_circle_dist` returns
/// `sqrt((cap + r)^2) - r` for a far pair, which can round to just below `cap`, so `can_place` rejects
/// polygon-vs-circle pairs that sit exactly at GAP. Passing a large cap avoids the early-exit rounding
/// (`self_check` does the same). See the ignored test `base_can_place_rounds_down_for_circles`.
fn can_place_exact(lay: &Layout, s: &Shape) -> bool {
    if !lay.inside_sheet(s) {
        return false;
    }
    let mut near = Vec::new();
    lay.query(&s.aabb().expand(GAP), &mut near);
    near.iter().all(|&k| shape_dist(s, &lay.placed[k as usize].shape, 10.0) >= GAP_VALID)
}

/// Pushes `s` alternately to -x and -y until it is stable; returns the total shift.
fn settle(lay: &Layout, s: &mut Shape, ctx: &Ctx) -> V2 {
    let mut total = V2::new(0.0, 0.0);
    for _ in 0..SETTLE_ITERS {
        let tx = lay.push_limit(s, V2::new(-1.0, 0.0), 1e9);
        if tx > 0.0 {
            *s = s.translated(V2::new(-tx, 0.0));
            total.x -= tx;
        }
        let ty = lay.push_limit(s, V2::new(0.0, -1.0), 1e9);
        if ty > 0.0 {
            *s = s.translated(V2::new(0.0, -ty));
            total.y -= ty;
        }
        if (tx < 1e-6 && ty < 1e-6) || ctx.expired() {
            break;
        }
    }
    total
}

/// Best bottom-left position over all orientations: smallest resulting x1, then smallest y.
fn place_one(lay: &Layout, orients: &[Orient], maxx: f64, rng: &mut Rng, ctx: &Ctx) -> Option<Cand> {
    let mut best: Option<Cand> = None;
    let empty = lay.is_empty();
    let fracs: Vec<f64> = (0..Y_LEVELS).map(|_| rng.f64()).collect();
    let drop_u: Vec<f64> = (0..DROPS).map(|_| rng.f64()).collect();
    for (oi, o) in orients.iter().enumerate() {
        if o.w > lay.l + 1e-9 || o.h > lay.w + 1e-9 {
            continue;
        }
        if ctx.expired() {
            return best;
        }
        let ymax = (lay.w - o.h).max(0.0);
        let xmax = (lay.l - o.w).max(0.0);
        let mut starts: Vec<(f64, f64)> = Vec::with_capacity(Y_LEVELS + DROPS + 2);
        let fx = if empty { 0.0 } else { maxx + GAP };
        let xs = if fx <= xmax + 1e-9 { fx.min(xmax) } else { xmax };
        starts.push((xs, 0.0));
        if ymax > 0.0 {
            starts.push((xs, ymax));
            for f in &fracs {
                starts.push((xs, f * ymax));
            }
        }
        for u in &drop_u {
            starts.push((u * maxx.min(xmax), ymax));
        }
        for (sx, sy) in starts {
            let pos0 = V2::new(sx - o.bx0, sy - o.by0);
            let mut s = o.shape.translated(pos0);
            if !can_place_exact(lay, &s) {
                continue;
            }
            let d = settle(lay, &mut s, ctx);
            if !can_place_exact(lay, &s) {
                continue;
            }
            let b = s.aabb();
            let better = match &best {
                None => true,
                Some(c) => b.x1 < c.x1 - 1e-9 || ((b.x1 - c.x1).abs() <= 1e-9 && b.y0 < c.y0),
            };
            if better {
                best = Some(Cand { x1: b.x1, y0: b.y0, oi, pos: pos0 + d, shape: s });
            }
        }
    }
    best
}

/// Baseline: all `target_n * qty` copies by area (largest first, seed-dependent perturbation), each put at
/// the best bottom-left position over all allowed angles. Uses only `geom` and `layout`.
pub fn bl_greedy(inst: &Instance, ctx: &Ctx, target_n: u32, seed: u64) -> Option<Layout> {
    if target_n == 0 {
        return Some(Layout::new(inst.l, inst.w));
    }
    let mut rng = Rng::new(seed);
    let orients: Vec<Vec<Orient>> = (0..inst.items.len()).map(|i| orientations(inst, i)).collect();
    let eps = [0.0, 0.05, 0.15, 0.3][(rng.next_u64() % 4) as usize];
    let mut order: Vec<(f64, usize, u32)> = Vec::new();
    for (i, it) in inst.items.iter().enumerate() {
        for k in 0..target_n * it.qty {
            order.push((it.area * (1.0 + eps * (rng.f64() - 0.5)), i, k / it.qty));
        }
    }
    order.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal).then(a.1.cmp(&b.1)).then(a.2.cmp(&b.2)));
    let mut lay = Layout::new(inst.l, inst.w);
    let mut maxx = 0.0f64;
    for (_, i, set) in order {
        if ctx.expired() {
            return None;
        }
        let c = place_one(&lay, &orients[i], maxx, &mut rng, ctx)?;
        if ctx.expired() {
            return None;
        }
        maxx = maxx.max(c.x1);
        let o = &orients[i][c.oi];
        lay.add(Placed { item: i, set_id: set, angle_deg: o.angle, pos: c.pos, shape: c.shape });
    }
    Some(lay)
}

// ------------------------------------------------------------------------------------------------
// Driver
// ------------------------------------------------------------------------------------------------

struct Best {
    layout: Layout,
    n: u32,
    max_x: f64,
    strategy: &'static str,
    seed: u64,
}

/// Binary-search state over `target_n`, shared by the workers.
struct Search {
    /// Most complete sets found so far (0 = none).
    best_n: u32,
    /// Smallest target that failed above `best_n` (`u32::MAX` = none known).
    hi_fail: u32,
    retry: u32,
    fail1: u32,
    attempts: u64,
    ok: u64,
    failed: u64,
    rejected: u64,
}

struct Shared<'a> {
    inst: &'a Instance,
    opts: &'a SolveOptions,
    ctx: Ctx,
    ub: u32,
    nthreads: usize,
    /// Registry entries in use (all of `STRATEGIES`, or the names listed in env `V3_STRATEGIES`).
    strategies: Vec<&'static Strategy>,
    /// `strat_lattice::fingerprint` of the instance (key of the near-miss store in `strat_next`).
    fp: u64,
    best: Mutex<Best>,
    search: Mutex<Search>,
    events: Mutex<Option<std::fs::File>>,
}

fn lock<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|e| e.into_inner())
}

impl Shared<'_> {
    fn t(&self) -> f64 {
        self.opts.t0.elapsed().as_secs_f64()
    }

    fn event(&self, v: serde_json::Value) {
        self.event_at(self.t(), v);
    }

    fn event_at(&self, t: f64, mut v: serde_json::Value) {
        let mut g = lock(&self.events);
        if let Some(f) = g.as_mut() {
            v["t"] = json!(t);
            let _ = writeln!(f, "{v}");
        }
    }

    /// Length (mm) of the shortest extended-strip layout of `best_n + 1` kits any strategy produced.
    fn best_next_len(&self) -> Option<f64> {
        let n = lock(&self.search).best_n;
        crate::strat_next::best_len(self.fp, n + 1)
    }

    /// Writes the queued `improve_next` events (only for targets still above `best_n`).
    fn drain_next_events(&self) {
        let n = lock(&self.search).best_n;
        for (at, tn, len) in crate::strat_next::drain_events(self.fp) {
            if tn > n {
                let t = at.saturating_duration_since(self.opts.t0).as_secs_f64();
                self.event_at(t, json!({"event": "improve_next", "n": n, "target": tn, "best_next_len": len}));
            }
        }
    }

    /// Target for the next attempt of worker `tid` (None = this worker is finished).
    fn pick_target(&self, tid: usize, k: u64) -> Option<u32> {
        let ub = self.ub.max(1);
        let mut s = lock(&self.search);
        s.attempts += 1;
        if k == 0 && s.best_n == 0 && s.hi_fail == u32::MAX {
            // Target-(N+1)-First: open close to the expected answer, not from below
            let fr = if self.nthreads == 1 { 0.75 } else { [0.85, 0.75, 0.6, 0.9][tid % 4] };
            return Some(((fr * ub as f64).floor() as u32).clamp(1, ub));
        }
        let hi = s.hi_fail.min(ub + 1);
        let lo = s.best_n;
        if lo == 0 {
            if hi <= 1 {
                if s.fail1 >= 8 {
                    return None;
                }
                return Some(1);
            }
            return Some((hi / 2).max(1));
        }
        if hi > lo + 1 {
            return Some(lo + (hi - lo) / 2);
        }
        s.retry += 1;
        if lo < ub {
            // the next target keeps failing: mostly retry it with new seeds, sometimes re-run `lo` for a smaller max x
            Some(if s.retry % 3 == 0 { lo } else { lo + 1 })
        } else if s.retry > 6 {
            None
        } else {
            Some(lo)
        }
    }

    fn record_failure(&self, target: u32) {
        let mut s = lock(&self.search);
        s.failed += 1;
        if target > s.best_n {
            s.hi_fail = s.hi_fail.min(target);
        }
        if target == 1 {
            s.fail1 += 1;
        }
    }

    fn offer(&self, layout: Layout, strategy: &'static str, seed: u64, target: u32) {
        let n = complete_sets(self.inst, &layout).len() as u32;
        if n == 0 {
            self.record_failure(target);
            return;
        }
        if let Err(e) = layout.self_check() {
            lock(&self.search).rejected += 1;
            self.event(json!({"event": "reject", "strategy": strategy, "seed": seed, "error": e}));
            return;
        }
        let max_x = layout.max_x();
        let mut best = lock(&self.best);
        let better = n > best.n || (n == best.n && max_x < best.max_x - 1e-9);
        {
            let mut s = lock(&self.search);
            s.ok += 1;
            if n > s.best_n {
                s.best_n = n;
                crate::strat_next::note_best_n(self.fp, n);
            }
            if n >= s.hi_fail {
                s.hi_fail = u32::MAX;
            }
        }
        if !better {
            return;
        }
        if let Some(out) = &self.opts.output {
            let text = solution_value(self.inst, &layout).to_string();
            if let Err(e) = write_atomic(out, &text) {
                self.event(json!({"event": "write_error", "error": e.to_string()}));
            }
        }
        *best = Best { layout, n, max_x, strategy, seed };
        drop(best);
        self.event(json!({"event": "improve", "n": n, "max_x": max_x, "strategy": strategy, "seed": seed, "target": target}));
    }

    fn worker(&self, tid: usize) {
        let mut k = 0u64;
        while !self.ctx.expired() {
            let Some(target) = self.pick_target(tid, k) else { break };
            let seed = self
                .opts
                .seed
                .wrapping_mul(0x9E37_79B9_7F4A_7C15)
                .wrapping_add((tid as u64 + 1).wrapping_mul(0xD1B5_4A32_D192_ED03))
                .wrapping_add(k.wrapping_mul(0xBF58_476D_1CE4_E5B9));
            k += 1;
            let mut found: Option<(Layout, &'static str)> = None;
            let primaries: Vec<&Strategy> = self.strategies.iter().copied().filter(|s| s.primary).collect();
            let nothing_yet = lock(&self.search).best_n == 0;
            let mut tries: Vec<&Strategy> = Vec::new();
            if !primaries.is_empty() {
                tries.push(primaries[(tid + k as usize) % primaries.len()]);
            }
            if primaries.is_empty() || (nothing_yet && k >= 3) {
                tries.extend(self.strategies.iter().copied().filter(|s| !s.primary));
            }
            for st in tries {
                let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| (st.run)(self.inst, &self.ctx, target, seed)));
                if let Ok(Some(l)) = r {
                    found = Some((l, st.name));
                    break;
                }
                if self.ctx.expired() {
                    break;
                }
            }
            match found {
                Some((l, name)) => self.offer(l, name, seed, target),
                None => {
                    if self.ctx.expired() {
                        break;
                    }
                    self.record_failure(target);
                }
            }
            self.drain_next_events();
        }
    }
}

/// Best layout found within the budget. The deadline is `t0 + budget_s - safety_s` (at least a quarter
/// of the budget, so a budget not larger than the safety margin still gets some work and still ends
/// before `budget_s`).
pub fn solve(inst: &Instance, opts: &SolveOptions) -> SolveResult {
    let eff = (opts.budget_s - opts.safety_s).max(0.25 * opts.budget_s).max(0.0);
    let deadline = opts.t0 + Duration::from_secs_f64(eff);
    let ctx = Ctx { deadline, cancel: Arc::new(AtomicBool::new(false)) };
    let events = opts.events.as_ref().and_then(|p| {
        if let Some(dir) = p.parent() {
            let _ = std::fs::create_dir_all(dir);
        }
        std::fs::OpenOptions::new().create(true).append(true).open(p).ok()
    });
    let nthreads = opts.threads.max(1);
    let ub = inst.ub();
    // ablation hook: V3_STRATEGIES=name1,name2 (see `select_strategies`)
    let strategies = select_strategies(std::env::var("V3_STRATEGIES").ok().as_deref());
    crate::strat_next::reset(crate::strat_lattice::fingerprint(inst));
    let sh = Shared {
        inst,
        opts,
        ctx,
        ub,
        nthreads,
        strategies,
        fp: crate::strat_lattice::fingerprint(inst),
        best: Mutex::new(Best { layout: Layout::new(inst.l, inst.w), n: 0, max_x: 0.0, strategy: "none", seed: 0 }),
        search: Mutex::new(Search { best_n: 0, hi_fail: u32::MAX, retry: 0, fail1: 0, attempts: 0, ok: 0, failed: 0, rejected: 0 }),
        events: Mutex::new(events),
    };
    sh.event(json!({"event": "start", "mode": inst.mode.as_str(), "L": inst.l, "W": inst.w, "ub": ub, "pieces_per_set": inst.per_set(),
        "threads": nthreads, "budget_s": opts.budget_s, "deadline_s": eff, "seed": opts.seed}));
    if ub > 0 {
        std::thread::scope(|sc| {
            for tid in 0..nthreads {
                let sh = &sh;
                sc.spawn(move || sh.worker(tid));
            }
        });
    }
    sh.ctx.cancel.store(true, Ordering::Relaxed);
    sh.drain_next_events();
    let next_len = sh.best_next_len();
    let best = lock(&sh.best);
    let s = lock(&sh.search);
    let names: Vec<&str> = sh.strategies.iter().map(|s| s.name).collect();
    let stats = json!({
        "strategies": names,
        "ub": ub, "attempts": s.attempts, "successes": s.ok, "failures": s.failed, "rejected": s.rejected,
        "threads": nthreads, "deadline_s": eff, "best_strategy": best.strategy, "best_seed": best.seed, "max_x": best.max_x,
        "best_next_len": next_len,
    });
    sh.event(json!({"event": "done", "n": best.n, "max_x": best.max_x, "best_next_len": next_len, "stats": stats}));
    SolveResult { layout: best.layout.clone(), n_sets: best.n, stats }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::instance::complete_sets;

    const TINY: &str = r#"{"L": 400, "W": 200, "pieces": [
        {"id": "r1", "quantity": 1, "vertices": [[0,0],[80,0],[80,40],[0,40]]},
        {"id": "r2", "quantity": 1, "vertices": [[0,0],[50,0],[50,60],[0,60]]},
        {"id": "c", "quantity": 1, "radius": 20}]}"#;

    fn opts(budget: f64) -> SolveOptions {
        let mut o = SolveOptions::new(budget);
        o.safety_s = 0.3;
        o
    }

    fn run(mode: Option<Mode>, budget: f64) -> (Instance, SolveResult) {
        let inst = Instance::from_str(TINY, mode, 0.0).unwrap();
        let res = solve(&inst, &opts(budget));
        (inst, res)
    }

    #[test]
    fn tiny_instance_is_valid() {
        let (inst, res) = run(None, 1.5);
        assert!(res.n_sets >= 1, "n = {}", res.n_sets);
        assert!(res.layout.self_check().is_ok());
        assert_eq!(complete_sets(&inst, &res.layout).len() as u32, res.n_sets);
        assert!(res.n_sets <= inst.ub());
    }

    #[test]
    fn mode_s_only_angle_zero_and_mode_b_only_0_180() {
        let (_, s) = run(Some(Mode::S), 1.0);
        assert!(s.n_sets >= 1);
        assert!(s.layout.placed.iter().all(|p| p.angle_deg == 0.0));
        let (_, b) = run(Some(Mode::B), 1.0);
        assert!(b.n_sets >= 1);
        assert!(b.layout.placed.iter().all(|p| p.angle_deg == 0.0 || p.angle_deg == 180.0));
        assert!(b.layout.self_check().is_ok());
    }

    #[test]
    fn short_budget_returns_in_time_and_sets_are_complete() {
        // enough pieces that the search cannot finish before the deadline
        let text = r#"{"L": 6000, "W": 1500, "pieces": [
            {"id": "a", "quantity": 4, "vertices": [[0,0],[300,0],[300,200],[150,260],[0,200]]},
            {"id": "b", "quantity": 3, "vertices": [[0,0],[200,0],[260,150],[100,300],[0,150]]}]}"#;
        let inst = Instance::from_str(text, None, 0.0).unwrap();
        let t = Instant::now();
        let mut o = SolveOptions::new(3.0);
        o.safety_s = 0.5;
        let res = solve(&inst, &o);
        assert!(t.elapsed().as_secs_f64() < 3.0, "took {:?}", t.elapsed());
        assert!(res.n_sets >= 1);
        let sets = complete_sets(&inst, &res.layout);
        assert_eq!(sets.len() as u32, res.n_sets);
        assert_eq!(sets, (0..res.n_sets).collect::<Vec<_>>());
        assert_eq!(res.layout.placed.len() as u32, res.n_sets * inst.per_set());
        assert!(res.layout.self_check().is_ok());
    }

    #[test]
    fn writes_output_and_events() {
        let dir = std::env::temp_dir().join(format!("lb_solver_test_{}", std::process::id()));
        let _ = std::fs::create_dir_all(&dir);
        let inst = Instance::from_str(TINY, None, 0.0).unwrap();
        let mut o = opts(1.0);
        o.output = Some(dir.join("out.json"));
        o.events = Some(dir.join("ev.jsonl"));
        let res = solve(&inst, &o);
        let out: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("out.json")).unwrap()).unwrap();
        assert_eq!(out["placements"].as_array().unwrap().len() as u32, res.n_sets * inst.per_set());
        let ev = std::fs::read_to_string(dir.join("ev.jsonl")).unwrap();
        assert!(ev.contains("\"event\":\"start\"") && ev.contains("\"event\":\"improve\"") && ev.contains("\"event\":\"done\""));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn wide_sheet_w_greater_than_l_works() {
        let text = r#"{"L": 150, "W": 500, "pieces": [
            {"id": "r", "quantity": 2, "vertices": [[0,0],[60,0],[60,30],[0,30]]},
            {"id": "c", "quantity": 1, "radius": 15}]}"#;
        let inst = Instance::from_str(text, None, 0.0).unwrap();
        let res = solve(&inst, &opts(1.0));
        assert!(res.n_sets >= 1);
        assert!(res.layout.self_check().is_ok());
    }

    /// Circles resting at exactly GAP from a square's corner, over many radii.
    fn circle_cases() -> Vec<(Layout, Shape)> {
        let sq = Shape::Poly(Polygon::from_xy(&[[0.0, 0.0], [100.0, 0.0], [100.0, 100.0], [0.0, 100.0]]));
        let mut v = Vec::new();
        for k in 0..400 {
            let r = 20.0 + 0.37 * k as f64;
            let mut lay = Layout::new(1000.0, 1000.0);
            lay.add(Placed::new(0, 0, &sq, 0.0, V2::new(0.0, 400.0)));
            let s = (GAP + r) / 2f64.sqrt();
            let c = Shape::Circle(Circle { c: V2::new(100.0 + s, 500.0 + s), r });
            v.push((lay, c));
        }
        v
    }

    #[test]
    fn can_place_exact_accepts_circles_at_gap() {
        for (lay, c) in circle_cases() {
            let d = shape_dist(&c, &lay.placed[0].shape, 10.0);
            assert!(can_place_exact(&lay, &c), "{:?} d={d:e} {}", c, d - GAP_VALID);
        }
    }

    /// Regression for the rounding bug in `geom::poly_circle_dist` (fixed in geom.rs; `can_place_exact` kept).
    #[test]
    fn base_can_place_rounds_down_for_circles() {
        for (lay, c) in circle_cases() {
            assert!(lay.can_place(&c), "{:?}", c);
        }
    }

    #[test]
    fn circles_and_polygons_pack_together() {
        let text = r#"{"L": 1000, "W": 300, "pieces": [
            {"id": "r", "quantity": 3, "vertices": [[0,0],[100,0],[100,50],[0,50]]},
            {"id": "c", "quantity": 2, "radius": 124}]}"#;
        let inst = Instance::from_str(text, None, 0.0).unwrap();
        let res = solve(&inst, &opts(1.0));
        assert!(res.n_sets >= 1);
        assert!(res.layout.self_check().is_ok());
    }

    #[test]
    fn strategy_selection_default_opt_in_and_fallbacks() {
        let names = |v: Vec<&'static Strategy>| v.iter().map(|s| s.name).collect::<Vec<_>>();
        let def = names(select_strategies(None));
        assert!(def.contains(&"lattice_fill") && def.contains(&"bl_greedy") && def.contains(&"stack_fill"));
        assert!(!def.contains(&"lattice_rr"), "opt-in strategies stay out of the default portfolio");
        assert_eq!(names(select_strategies(Some("  "))), def);
        assert_eq!(names(select_strategies(Some("typo"))), def);
        let rr = names(select_strategies(Some("lattice_rr, lattice_fill")));
        assert_eq!(rr, vec!["lattice_rr", "lattice_fill", "bl_greedy"], "named primaries + every fallback");
        // only a fallback named: no primary left, so the default portfolio is used
        assert_eq!(names(select_strategies(Some("bl_greedy"))), def);
    }

    #[test]
    fn mbr_angle_of_rotated_rectangle() {
        let r = Polygon::from_xy(&[[0.0, 0.0], [100.0, 0.0], [100.0, 20.0], [0.0, 20.0]]).rotated_deg(33.0);
        let a = mbr_angle(&r).unwrap();
        let m = (a + 33.0).rem_euclid(90.0);
        assert!(m < 1e-6 || 90.0 - m < 1e-6, "a = {a}");
    }
}
