//! Bit-grid + exact-snap fill of a queue of copies (shared by the lattice strategies).
//!
//! The 2-level bit-grid only proposes positions; every placement is pushed by the exact `snap` and
//! accepted only after `Layout::can_place` (exact f64). `tl` must always mirror `lay` (mark every
//! placed shape).
//!
//! `fill_queue` / `best_spot` keep their signatures and use [`FillOpts::default`] (the best variant of
//! the Stage 3 ablation, see REPORT_V3.md); `fill_queue_with` / `best_spot_with` take explicit options.
//! Env `V3_FILL` (ablation hook, unset in production) overrides single options of the default, e.g.
//! `V3_FILL=k=6,key=mid,order=long,snap=dl,rot=1,hole=0.2,kc=2,mu=15`.

use crate::bitgrid::{Score, TwoLevel};
use crate::geom::*;
use crate::instance::{Instance, Mode};
use crate::layout::{Layout, Placed};
use crate::snap::{self, SnapOpts};
use crate::solver::{Ctx, Rng};

/// Bit-grid candidates tried per orientation.
pub const K_CANDS: usize = 3;

/// One copy of an item still to be placed.
#[derive(Clone, Copy, Debug)]
pub struct Copy {
    pub item: usize,
    pub set: u32,
}

/// A chosen position: angle, translation of the rotated local shape, world shape.
pub struct Spot {
    pub angle: f64,
    pub t: V2,
    pub shape: Shape,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Order {
    /// Area descending with a seed-dependent perturbation (the original rule).
    Area,
    /// Area descending, no perturbation.
    AreaExact,
    /// Longest bbox side descending (perturbed like `Area`).
    Long,
    /// Kit by kit: set id ascending, area descending inside a kit.
    Kit,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum SnapKind {
    LeftDown,
    DownLeft,
    Staircase,
    Diagonal,
}

#[derive(Clone, Debug)]
pub struct FillOpts {
    /// `Score::BottomLeft` candidates per orientation.
    pub k: usize,
    /// Extra `Score::Contact` candidates per orientation (0 = none).
    pub kc: usize,
    /// Candidate key (lower is better): `(1 - blend) * x1 + blend * x0 - mu * contacts` (contacts =
    /// neighbours + sheet borders touched after the snap; 0 = not counted).
    pub blend: f64,
    pub mu: f64,
    pub order: Order,
    pub snap: SnapKind,
    /// Mode Z micro-rotation deltas in degrees (empty = none).
    pub rot: Vec<f64>,
    /// Copies with `area <= hole * largest item area` rank candidates inside the used strip
    /// (x1 <= max_x) before ones that extend it. 0 = off.
    pub hole: f64,
}

impl Default for FillOpts {
    fn default() -> FillOpts {
        FillOpts { k: K_CANDS, kc: 0, blend: 1.0, mu: 30.0, order: Order::Area, snap: SnapKind::LeftDown, rot: Vec::new(), hole: 0.8 }
    }
}

impl FillOpts {
    /// `default()` with the overrides of env `V3_FILL` (comma separated `name=value`).
    pub fn from_env() -> FillOpts {
        let mut o = FillOpts::default();
        if let Ok(s) = std::env::var("V3_FILL") {
            o.apply(&s);
        }
        o
    }

    pub fn apply(&mut self, spec: &str) {
        for kv in spec.split(',') {
            let Some((k, v)) = kv.trim().split_once('=') else { continue };
            let f = || v.parse::<f64>().ok();
            match k {
                "k" => self.k = v.parse().unwrap_or(self.k),
                "kc" => self.kc = v.parse().unwrap_or(self.kc),
                "mu" => self.mu = f().unwrap_or(0.0),
                "blend" => self.blend = f().unwrap_or(0.0),
                "hole" => self.hole = f().unwrap_or(0.0),
                "order" => {
                    self.order = match v {
                        "exact" => Order::AreaExact,
                        "long" => Order::Long,
                        "kit" => Order::Kit,
                        _ => Order::Area,
                    }
                }
                "snap" => {
                    self.snap = match v {
                        "dl" => SnapKind::DownLeft,
                        "st" => SnapKind::Staircase,
                        "di" => SnapKind::Diagonal,
                        _ => SnapKind::LeftDown,
                    }
                }
                "rot" => {
                    self.rot = match v {
                        "1" => vec![-2.0, 2.0],
                        "2" => vec![-6.0, -3.0, 3.0, 6.0],
                        _ => Vec::new(),
                    }
                }
                _ => {}
            }
        }
    }

    fn snap_opts(&self) -> SnapOpts {
        match self.snap {
            SnapKind::LeftDown => SnapOpts::left_down(),
            SnapKind::DownLeft => SnapOpts::down_left(),
            SnapKind::Staircase => SnapOpts::staircase(),
            SnapKind::Diagonal => SnapOpts::with_diagonal(),
        }
    }
}

/// Best position for one copy over its allowed orientations: the candidate with the smallest right end
/// x1, ties by the smallest y0. `None` when no candidate fits.
pub fn best_spot(lay: &Layout, tl: &TwoLevel, orients: &[(f64, Shape)], k: usize, sopts: &SnapOpts) -> Option<Spot> {
    let mut best: Option<(f64, f64, Spot)> = None;
    for (a, s) in orients {
        for cand in tl.find(s, k, Score::BottomLeft) {
            let Some(t) = snap::snap(lay, s, cand.t, sopts) else { continue };
            let w = s.translated(t);
            let b = w.aabb();
            let better = match &best {
                None => true,
                Some((x1, y0, _)) => b.x1 < *x1 - 1e-9 || ((b.x1 - *x1).abs() <= 1e-9 && b.y0 < *y0),
            };
            if better {
                best = Some((b.x1, b.y0, Spot { angle: *a, t, shape: w }));
            }
        }
    }
    best.map(|(_, _, s)| s)
}

/// [`best_spot`] with options. `max_x` is the right end of the used strip; `hole_on` ranks candidates
/// inside it first; `z_rot` allows `o.rot` micro-rotations (Mode Z).
pub fn best_spot_with(lay: &Layout, tl: &TwoLevel, orients: &[(f64, Shape)], o: &FillOpts, max_x: f64, hole_on: bool, z_rot: bool) -> Option<Spot> {
    let sopts = o.snap_opts();
    let mut best: Option<((f64, f64, f64), Spot)> = None;
    let consider = |angle: f64, t: V2, w: Shape, best: &mut Option<((f64, f64, f64), Spot)>| {
        let b = w.aabb();
        let nc = if o.mu != 0.0 { snap::contacts(lay, &w, 1e-3).count() as f64 } else { 0.0 };
        let primary = (1.0 - o.blend) * b.x1 + o.blend * b.x0 - o.mu * nc;
        let outside = if hole_on && b.x1 > max_x + 1e-9 { 1.0 } else { 0.0 };
        let key = (outside, primary, b.y0);
        let better = match best {
            None => true,
            Some((k, _)) => {
                key.0 < k.0 || (key.0 == k.0 && (key.1 < k.1 - 1e-9 || ((key.1 - k.1).abs() <= 1e-9 && key.2 < k.2)))
            }
        };
        if better {
            *best = Some((key, Spot { angle, t, shape: w }));
        }
    };
    for (a, s) in orients {
        let mut cands = tl.find(s, o.k, Score::BottomLeft);
        if o.kc > 0 {
            cands.extend(tl.find(s, o.kc, Score::Contact));
        }
        for cand in cands {
            if z_rot && !o.rot.is_empty() {
                if let Some((ang, t)) = snap::snap_rotate(lay, s, 0.0, cand.t, &o.rot, &sopts) {
                    let w = s.rotated_deg(ang).translated(t);
                    consider(norm_deg(*a + ang), t, w, &mut best);
                    continue;
                }
            }
            let Some(t) = snap::snap(lay, s, cand.t, &sopts) else { continue };
            consider(*a, t, s.translated(t), &mut best);
        }
    }
    best.map(|(_, s)| s)
}

/// Places every copy of `queue`, largest first (area perturbed by a seed-dependent factor), each at
/// [`best_spot`]. Returns `None` when a copy finds no position or the deadline passed; `lay` and `tl`
/// then hold a partial layout.
pub fn fill_queue(
    inst: &Instance,
    ctx: &Ctx,
    orients: &[Vec<(f64, Shape)>],
    lay: &mut Layout,
    tl: &mut TwoLevel,
    queue: Vec<Copy>,
    rng: &mut Rng,
) -> Option<()> {
    fill_queue_with(inst, ctx, orients, lay, tl, queue, rng, &FillOpts::from_env())
}

#[allow(clippy::too_many_arguments)]
pub fn fill_queue_with(
    inst: &Instance,
    ctx: &Ctx,
    orients: &[Vec<(f64, Shape)>],
    lay: &mut Layout,
    tl: &mut TwoLevel,
    queue: Vec<Copy>,
    rng: &mut Rng,
    o: &FillOpts,
) -> Option<()> {
    // the rng is consumed exactly as in the original rule, whatever the order
    let eps = [0.0, 0.0, 0.1, 0.25][(rng.next_u64() % 4) as usize];
    let eps = if o.order == Order::AreaExact { 0.0 } else { eps };
    let long_side = |i: usize| -> f64 {
        let b = orients[i].first().map(|(_, s)| s.aabb());
        b.map_or(0.0, |b| b.width().max(b.height()))
    };
    let mut keyed: Vec<(f64, Copy)> = queue
        .into_iter()
        .map(|c| {
            let base = if o.order == Order::Long { long_side(c.item) } else { inst.items[c.item].area };
            (base * (1.0 + eps * (rng.f64() - 0.5)), c)
        })
        .collect();
    if o.order == Order::Kit {
        keyed.sort_by(|a, b| a.1.set.cmp(&b.1.set).then(b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal)).then(a.1.item.cmp(&b.1.item)));
    } else {
        keyed.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal).then(a.1.item.cmp(&b.1.item)));
    }
    let amax = inst.items.iter().map(|i| i.area).fold(0.0, f64::max);
    let z_rot = inst.mode == Mode::Z && !o.rot.is_empty();
    let mut max_x = lay.max_x();
    for (_, c) in keyed {
        if ctx.expired() {
            return None;
        }
        let it = &inst.items[c.item];
        let hole_on = o.hole > 0.0 && it.area <= o.hole * amax && !lay.is_empty();
        let rot = z_rot && !it.is_circle();
        let sp = best_spot_with(lay, tl, &orients[c.item], o, max_x, hole_on, rot)?;
        if !lay.can_place(&sp.shape) {
            return None;
        }
        max_x = max_x.max(sp.shape.aabb().x1);
        tl.mark(&sp.shape);
        lay.add(Placed { item: c.item, set_id: c.set, angle_deg: sp.angle, pos: sp.t, shape: sp.shape });
    }
    Some(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::instance::complete_sets;
    use crate::solver::orientations;
    use std::sync::atomic::AtomicBool;
    use std::sync::Arc;
    use std::time::{Duration, Instant};

    const TXT: &str = r#"{"L": 1500, "W": 400, "pieces": [
        {"id": "big", "quantity": 2, "vertices": [[0,0],[200,0],[200,120],[60,120],[0,60]]},
        {"id": "mid", "quantity": 2, "vertices": [[0,0],[80,0],[40,70]]},
        {"id": "c", "quantity": 1, "radius": 30}]}"#;

    fn run(o: &FillOpts, n: u32) -> (Instance, Layout) {
        let inst = Instance::from_str(TXT, None, 0.0).unwrap();
        let orients: Vec<Vec<(f64, Shape)>> =
            (0..inst.items.len()).map(|i| orientations(&inst, i).into_iter().map(|o| (o.angle, o.shape)).collect()).collect();
        let ctx = Ctx { deadline: Instant::now() + Duration::from_secs(20), cancel: Arc::new(AtomicBool::new(false)) };
        let mut lay = Layout::new(inst.l, inst.w);
        let mut tl = TwoLevel::auto(inst.l, inst.w);
        let mut queue = Vec::new();
        for (i, it) in inst.items.iter().enumerate() {
            for j in 0..n * it.qty {
                queue.push(Copy { item: i, set: j / it.qty });
            }
        }
        let mut rng = Rng::new(5);
        fill_queue_with(&inst, &ctx, &orients, &mut lay, &mut tl, queue, &mut rng, o).expect("fits");
        (inst, lay)
    }

    #[test]
    fn every_option_set_gives_valid_complete_layouts() {
        for spec in ["", "blend=1,mu=30", "blend=0.5,hole=0.8", "order=long,kc=2", "order=kit,snap=dl", "snap=di,rot=1,k=2", "order=exact,snap=st"] {
            let mut o = FillOpts::default();
            o.apply(spec);
            let (inst, lay) = run(&o, 5);
            assert!(lay.self_check().is_ok(), "{spec}");
            assert_eq!(complete_sets(&inst, &lay).len(), 5, "{spec}");
        }
    }

    #[test]
    fn apply_parses_options() {
        let mut o = FillOpts::default();
        o.apply("k=6, blend=1,mu=30,hole=0.5,order=long,snap=dl,rot=2,kc=1,bogus");
        assert_eq!((o.k, o.kc, o.blend, o.mu, o.hole), (6, 1, 1.0, 30.0, 0.5));
        assert_eq!((o.order, o.snap, o.rot.len()), (Order::Long, SnapKind::DownLeft, 4));
    }

    #[test]
    fn plain_options_reproduce_best_spot() {
        // blend 0, mu 0, hole 0 is the original rule: same spot as `best_spot`
        let inst = Instance::from_str(TXT, None, 0.0).unwrap();
        let orients: Vec<(f64, Shape)> = orientations(&inst, 0).into_iter().map(|o| (o.angle, o.shape)).collect();
        let lay = Layout::new(inst.l, inst.w);
        let tl = TwoLevel::auto(inst.l, inst.w);
        let a = best_spot(&lay, &tl, &orients, K_CANDS, &SnapOpts::left_down()).unwrap();
        let b = best_spot_with(&lay, &tl, &orients, &{ let mut o = FillOpts::default(); o.apply("blend=0,mu=0,hole=0"); o }, 0.0, false, false).unwrap();
        assert_eq!((a.angle, a.t.x, a.t.y), (b.angle, b.t.x, b.t.y));
    }
}
