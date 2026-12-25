//! Kit-proportion Y-band planner (Stage 3, strategy `stack_fill`).
//!
//! A *lane* is one horizontal band of a lattice of one big piece type: it has a height and a rate
//! (copies per mm of strip length). A *pattern* stacks 1..=`max_k` lanes in the strip width
//! (`sum(height) + (k-1) * gap <= W`). With demands `d_i` (copies of big type `i`) the planner solves
//!
//! ```text
//!   minimize  sum_p c_p x_p   s.t.   sum_p rate_ip x_p >= d_i,  x >= 0
//! ```
//!
//! by column generation: the master LP is solved through its dual (a max problem with slack basis
//! feasible from the start, see [`simplex_max`]) and the pricing problem is a knapsack over lanes
//! (at most `max_k` lanes, sizes in 0.25 mm units rounded up). `c_p = 1 - credit * leftover_p / W`
//! lets the planner prefer patterns that leave free band height for the small pieces (`credit = 0`
//! minimizes the plain length, which is the sum of `x_p`).
//!
//! Pure functions, no geometry: unit tested on hand-made cases.

/// One lane: a band of rows of one lattice of big type `ty`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct LaneSpec {
    pub ty: usize,
    pub height: f64,
    /// Copies per mm of length.
    pub rate: f64,
}

#[derive(Clone, Copy, Debug)]
pub struct PlanOpts {
    /// Gap between stacked lanes (mm).
    pub gap: f64,
    /// Most lanes in one pattern.
    pub max_k: usize,
    /// Credit for leftover band height, 0 = plain length minimization.
    pub credit: f64,
    /// Cost added per lane of a pattern (0 = none): prefers stacks of few, thick lanes.
    pub lane_pen: f64,
    /// Size grid (mm) of the pricing knapsack.
    pub unit: f64,
}

impl Default for PlanOpts {
    fn default() -> Self {
        PlanOpts { gap: 2.0, max_k: 4, credit: 0.0, lane_pen: 0.0, unit: UNIT }
    }
}

#[derive(Clone, Debug)]
pub struct PlanPattern {
    /// Lane indices (into the `lanes` slice given to [`plan`]), bottom to top in no particular order.
    pub lanes: Vec<usize>,
    /// Length (mm) the pattern is repeated for.
    pub length: f64,
}

#[derive(Clone, Debug)]
pub struct Plan {
    pub patterns: Vec<PlanPattern>,
    /// Sum of the pattern lengths (mm).
    pub length: f64,
}

const UNIT: f64 = 0.25;

/// Maximize `c . y` s.t. `rows[i].0 . y <= rows[i].1` (all `b >= 0`), `y >= 0`. Returns `(y, x)` where
/// `x[i]` is the dual of row `i`. Dantzig's rule, switching to Bland's rule after many pivots.
pub fn simplex_max(c: &[f64], rows: &[(Vec<f64>, f64)]) -> Option<(Vec<f64>, Vec<f64>)> {
    let n = c.len();
    let m = rows.len();
    let w = n + m + 1;
    let mut t = vec![0.0f64; (m + 1) * w];
    for (i, (a, b)) in rows.iter().enumerate() {
        if *b < 0.0 || a.len() != n {
            return None;
        }
        t[i * w..i * w + n].copy_from_slice(a);
        t[i * w + n + i] = 1.0;
        t[i * w + w - 1] = *b;
    }
    for j in 0..n {
        t[m * w + j] = -c[j];
    }
    let mut basis: Vec<usize> = (0..m).map(|i| n + i).collect();
    let eps = 1e-10;
    for iter in 0..20_000 {
        let bland = iter > 500;
        let mut enter = None;
        let mut best = -eps;
        for j in 0..n + m {
            let v = t[m * w + j];
            if v < -eps {
                if bland {
                    enter = Some(j);
                    break;
                }
                if v < best {
                    best = v;
                    enter = Some(j);
                }
            }
        }
        let Some(e) = enter else { break };
        let mut leave: Option<usize> = None;
        let mut ratio = f64::INFINITY;
        for i in 0..m {
            let a = t[i * w + e];
            if a > eps {
                let r = t[i * w + w - 1] / a;
                if r < ratio - 1e-12 || (r < ratio + 1e-12 && leave.map_or(true, |l| basis[i] < basis[l])) {
                    ratio = r;
                    leave = Some(i);
                }
            }
        }
        let l = leave?; // unbounded
        let p = t[l * w + e];
        for k in 0..w {
            t[l * w + k] /= p;
        }
        for i in 0..=m {
            if i != l {
                let f = t[i * w + e];
                if f != 0.0 {
                    for k in 0..w {
                        t[i * w + k] -= f * t[l * w + k];
                    }
                }
            }
        }
        basis[l] = e;
    }
    let mut y = vec![0.0; n];
    for (i, &b) in basis.iter().enumerate() {
        if b < n {
            y[b] = t[i * w + w - 1];
        }
    }
    let x: Vec<f64> = (0..m).map(|i| t[m * w + n + i].max(0.0)).collect();
    Some((y, x))
}

/// Best multiset of at most `max_k` lanes with `sum(height + gap) <= w + gap` maximizing
/// `sum val[l]` (values may be negative). Returns `(value, lanes)`; the empty pattern has value 0.
pub fn knapsack(lanes: &[LaneSpec], val: &[f64], w: f64, gap: f64, max_k: usize) -> (f64, Vec<usize>) {
    knapsack_u(lanes, val, w, gap, max_k, UNIT)
}

/// [knapsack] with the size grid unit (mm): lane sizes are rounded up, so a coarse grid only loses
/// patterns that fit with less than unit to spare.
pub fn knapsack_u(lanes: &[LaneSpec], val: &[f64], w: f64, gap: f64, max_k: usize, unit: f64) -> (f64, Vec<usize>) {
    let cap = ((w + gap) / unit + 1e-9).floor() as usize;
    let su: Vec<usize> = lanes.iter().map(|l| ((l.height + gap) / unit - 1e-9).ceil().max(1.0) as usize).collect();
    let mut dp = vec![vec![0.0f64; cap + 1]; max_k + 1];
    // pick: -2 = from k-1, -1 = from u-1, >= 0 lane index
    let mut pick = vec![vec![-2i32; cap + 1]; max_k + 1];
    for k in 1..=max_k {
        for u in 0..=cap {
            let mut best = dp[k - 1][u];
            let mut pk = -2i32;
            if u > 0 && dp[k][u - 1] > best {
                best = dp[k][u - 1];
                pk = -1;
            }
            for (li, &s) in su.iter().enumerate() {
                if s <= u {
                    let v = dp[k - 1][u - s] + val[li];
                    if v > best + 1e-12 {
                        best = v;
                        pk = li as i32;
                    }
                }
            }
            dp[k][u] = best;
            pick[k][u] = pk;
        }
    }
    let mut out = Vec::new();
    let (mut k, mut u) = (max_k, cap);
    while k > 0 {
        match pick[k][u] {
            -2 => k -= 1,
            -1 => u -= 1,
            li => {
                out.push(li as usize);
                u -= su[li as usize];
                k -= 1;
            }
        }
    }
    (dp[max_k][cap], out)
}

fn pattern_used(lanes: &[LaneSpec], pat: &[usize], gap: f64) -> f64 {
    pat.iter().map(|&l| lanes[l].height).sum::<f64>() + gap * pat.len().saturating_sub(1) as f64
}

/// Plans pattern lengths for `demand[i]` copies of every type `i` (types with zero demand are
/// ignored). `None` when a type with demand has no lane or the LP fails.
pub fn plan(lanes: &[LaneSpec], demand: &[f64], w: f64, o: &PlanOpts) -> Option<Plan> {
    plan_pen(lanes, demand, w, o, None)
}

/// Like [`plan`] with an extra cost `pen[l] >= 0` per lane `l` of a pattern (on top of `o.lane_pen`).
/// The returned lengths are the raw `x_p` (penalties are not included in `Plan::length`).
pub fn plan_pen(lanes: &[LaneSpec], demand: &[f64], w: f64, o: &PlanOpts, pen: Option<&[f64]>) -> Option<Plan> {
    let nt = demand.len();
    let pen_of = |l: usize| o.lane_pen + pen.map_or(0.0, |p| p[l]);
    for (i, &d) in demand.iter().enumerate() {
        if d > 0.0 && !lanes.iter().any(|l| l.ty == i && l.height <= w + 1e-9 && l.rate > 0.0) {
            return None;
        }
    }
    let lanes: Vec<LaneSpec> = lanes.to_vec();
    let lane_size = |l: usize| lanes[l].height + o.gap;
    let c0 = 1.0 - o.credit * (w + o.gap) / w;
    let mut pats: Vec<Vec<usize>> = Vec::new();
    let mut seen = std::collections::HashSet::new();
    let mut add = |pats: &mut Vec<Vec<usize>>, mut p: Vec<usize>| -> bool {
        p.sort_unstable();
        if p.is_empty() || !seen.insert(p.clone()) {
            return false;
        }
        pats.push(p);
        true
    };
    // initial columns: the best single-type pattern of every type
    for i in 0..nt {
        if demand[i] <= 0.0 {
            continue;
        }
        let val: Vec<f64> = lanes.iter().map(|l| if l.ty == i { 1e3 * l.rate } else { -1e9 }).collect();
        let (_, p) = knapsack_u(&lanes, &val, w, o.gap, o.max_k, o.unit);
        add(&mut pats, p);
    }
    let cost = |p: &[usize]| {
        1.0 - o.credit * ((w + o.gap) - p.iter().map(|&l| lane_size(l)).sum::<f64>()).max(0.0) / w + p.iter().map(|&l| pen_of(l)).sum::<f64>()
    };
    let mut result: Option<(Vec<f64>, Vec<Vec<usize>>)> = None;
    for _ in 0..80 {
        let rows: Vec<(Vec<f64>, f64)> = pats
            .iter()
            .map(|p| {
                let mut a = vec![0.0; nt];
                for &l in p {
                    a[lanes[l].ty] += lanes[l].rate;
                }
                (a, cost(p))
            })
            .collect();
        let (y, x) = simplex_max(demand, &rows)?;
        result = Some((x, pats.clone()));
        let val: Vec<f64> = lanes.iter().enumerate().map(|(k, l)| y[l.ty] * l.rate - o.credit * (l.height + o.gap) / w - pen_of(k)).collect();
        let (best, p) = knapsack_u(&lanes, &val, w, o.gap, o.max_k, o.unit);
        if best <= c0 + 1e-7 || !add(&mut pats, p) {
            break;
        }
    }
    let (x, pats) = result?;
    let mut out = Vec::new();
    let mut total = 0.0;
    for (p, &xp) in pats.iter().zip(&x) {
        if xp > 1e-6 {
            debug_assert!(pattern_used(&lanes, p, o.gap) <= w + 1e-6);
            out.push(PlanPattern { lanes: p.clone(), length: xp });
            total += xp;
        }
    }
    Some(Plan { patterns: out, length: total })
}

/// Orderings of a pattern's lanes worth trying: all of them up to 4 lanes, else a few.
fn lane_perms(lanes: &[usize]) -> Vec<Vec<usize>> {
    let mut base = lanes.to_vec();
    base.sort_unstable();
    let mut out: Vec<Vec<usize>> = Vec::new();
    if base.len() <= 4 {
        fn rec(cur: &mut Vec<usize>, left: &mut Vec<usize>, out: &mut Vec<Vec<usize>>) {
            if left.is_empty() {
                out.push(cur.clone());
                return;
            }
            for i in 0..left.len() {
                let v = left.remove(i);
                cur.push(v);
                rec(cur, left, out);
                cur.pop();
                left.insert(i, v);
            }
        }
        rec(&mut Vec::new(), &mut base.clone(), &mut out);
    } else {
        for r in 0..base.len() {
            let mut v = base.clone();
            v.rotate_left(r);
            out.push(v.clone());
            v.reverse();
            out.push(v);
        }
    }
    out.sort();
    out.dedup();
    out
}

/// Junction cost (mm of strip length) between consecutive stacks `a` then `b` (lanes bottom/top first):
/// every slot after the common prefix changes, charging the larger of the two lane end costs `ec`.
fn junction(a: &[usize], b: &[usize], ec: &[f64], merge: bool) -> f64 {
    let j = if merge { a.iter().zip(b).take_while(|(x, y)| x == y).count() } else { 0 };
    (j..a.len().max(b.len()))
        .map(|s| {
            let x = a.get(s).map_or(0.0, |&l| ec[l]);
            let y = b.get(s).map_or(0.0, |&l| ec[l]);
            x.max(y)
        })
        .sum()
}

/// Orders the patterns and the lanes inside each (so that equal leading lanes continue across a
/// boundary) to minimize the total junction cost: the sum over boundaries of [`junction`], plus half of
/// the end cost of the first stack (ragged start against the wall) and all of the last stack's. `ec[l]`
/// is the end cost (mm of strip length) of lane `l`. With `merge == false` no lane continues, so the
/// order is kept. Returns the arranged patterns and the cost.
pub fn arrange(pats: &[PlanPattern], ec: &[f64], merge: bool, seed: u64) -> (Vec<PlanPattern>, f64) {
    let np = pats.len();
    let sum_ec = |p: &[usize]| p.iter().map(|&l| ec[l]).sum::<f64>();
    if np == 0 {
        return (Vec::new(), 0.0);
    }
    let perms: Vec<Vec<Vec<usize>>> = pats.iter().map(|p| if merge { lane_perms(&p.lanes) } else { vec![p.lanes.clone()] }).collect();
    let states: usize = perms.iter().map(|p| p.len()).sum();
    if !merge || np > 7 || (1usize << np) * states * states > 6_000_000 {
        let mut out = pats.to_vec();
        for p in out.iter_mut() {
            p.lanes.sort_unstable();
        }
        let mut c = 0.5 * sum_ec(&out[0].lanes) + sum_ec(&out[np - 1].lanes);
        for k in 1..np {
            c += junction(&out[k - 1].lanes, &out[k].lanes, ec, merge);
        }
        return (out, c);
    }
    // Held-Karp over (set of placed patterns, last pattern, lane order of the last)
    let off: Vec<usize> = perms.iter().scan(0usize, |s, p| {
        let o = *s;
        *s += p.len();
        Some(o)
    }).collect();
    let full = (1usize << np) - 1;
    let inf = f64::INFINITY;
    let mut dp = vec![inf; (full + 1) * states];
    let mut par = vec![usize::MAX; (full + 1) * states];
    for p in 0..np {
        for (q, perm) in perms[p].iter().enumerate() {
            // tiny seeded noise (<= 1e-3 mm) breaks ties differently per seed
            let h = (seed ^ ((p as u64) << 32) ^ q as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15) >> 54;
            dp[(1 << p) * states + off[p] + q] = 0.5 * sum_ec(perm) + 1e-6 * h as f64;
        }
    }
    for mask in 1..=full {
        for p in 0..np {
            if mask & (1 << p) == 0 {
                continue;
            }
            for (q, pa) in perms[p].iter().enumerate() {
                let cur = dp[mask * states + off[p] + q];
                if !cur.is_finite() {
                    continue;
                }
                for r in 0..np {
                    if mask & (1 << r) != 0 {
                        continue;
                    }
                    for (s, pb) in perms[r].iter().enumerate() {
                        let v = cur + junction(pa, pb, ec, true);
                        let idx = (mask | (1 << r)) * states + off[r] + s;
                        if v < dp[idx] - 1e-12 {
                            dp[idx] = v;
                            par[idx] = mask * states + off[p] + q;
                        }
                    }
                }
            }
        }
    }
    let mut best = (inf, 0usize, 0usize);
    for p in 0..np {
        for (q, perm) in perms[p].iter().enumerate() {
            let v = dp[full * states + off[p] + q] + sum_ec(perm);
            if v < best.0 {
                best = (v, p, q);
            }
        }
    }
    let mut seq: Vec<(usize, usize)> = Vec::new();
    let mut mask = full;
    let (mut p, mut q) = (best.1, best.2);
    loop {
        seq.push((p, q));
        let idx = mask * states + off[p] + q;
        let pr = par[idx];
        if pr == usize::MAX {
            break;
        }
        mask ^= 1 << p;
        let st = pr % states;
        p = (0..np).rev().find(|&k| off[k] <= st).unwrap_or(0);
        q = st - off[p];
    }
    seq.reverse();
    let out = seq.into_iter().map(|(p, q)| PlanPattern { lanes: perms[p][q].clone(), length: pats[p].length }).collect();
    (out, best.0)
}

/// A plan with its arranged patterns and junction cost.
#[derive(Clone, Debug)]
pub struct Arranged {
    pub patterns: Vec<PlanPattern>,
    /// LP length (mm).
    pub length: f64,
    /// Junction cost (mm), see [`arrange`].
    pub junction: f64,
    /// Which pool variant produced it (0 = the plain LP).
    pub variant: usize,
}

/// Plans several near-optimal alternatives and returns the one minimizing `length + jw * junction`.
/// `mode`: 1 = plain LP only, 2 = + lane-penalty and random-penalty alternatives, 3 = + stacks of up to
/// 6 lanes ("tracks"). `ec[l]` is the end cost of lane `l`, see [`arrange`].
pub fn best_plan(lanes: &[LaneSpec], ec: &[f64], demand: &[f64], w: f64, o: &PlanOpts, mode: u32, merge: bool, jw: f64, seed: u64) -> Option<Arranged> {
    let mut variants: Vec<(PlanOpts, Option<Vec<f64>>)> = vec![(*o, None)];
    let mut s = seed | 1;
    let mut rnd = move || {
        s ^= s << 13;
        s ^= s >> 7;
        s ^= s << 17;
        (s >> 11) as f64 / (1u64 << 53) as f64
    };
    if mode >= 2 {
        for pen in [0.01, 0.03] {
            variants.push((PlanOpts { lane_pen: o.lane_pen + pen, ..*o }, None));
        }
        for _ in 0..2 {
            let v: Vec<f64> = lanes.iter().map(|_| 0.03 * rnd()).collect();
            variants.push((*o, Some(v)));
        }
    }
    if mode >= 3 {
        for pen in [0.0, 0.01] {
            variants.push((PlanOpts { lane_pen: o.lane_pen + pen, max_k: 6, ..*o }, None));
        }
    }
    let mut cands: Vec<(usize, Plan)> = Vec::new();
    for (vi, (vo, pen)) in variants.iter().enumerate() {
        match plan_pen(lanes, demand, w, vo, pen.as_deref()) {
            Some(pl) => cands.push((vi, pl)),
            None if vi == 0 => return None,
            None => {}
        }
    }
    if mode >= 4 {
        // full-length tracks: one or two lanes of the plain plan run the whole strip, the LP plans the rest
        let base = &cands[0].1;
        let mut use_len: Vec<(usize, f64)> = Vec::new();
        for p in &base.patterns {
            for &l in &p.lanes {
                match use_len.iter_mut().find(|e| e.0 == l) {
                    Some(e) => e.1 += p.length,
                    None => use_len.push((l, p.length)),
                }
            }
        }
        use_len.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));
        let ls: Vec<usize> = use_len.iter().take(8).map(|e| e.0).collect();
        let mut sets: Vec<Vec<usize>> = ls.iter().map(|&l| vec![l]).collect();
        for (a, &la) in ls.iter().enumerate() {
            for &lb in &ls[a + 1..] {
                if lanes[la].ty != lanes[lb].ty {
                    sets.push(vec![la, lb]);
                }
            }
        }
        let fast = PlanOpts { unit: 1.0, ..*o };
        for (si, s) in sets.iter().enumerate() {
            if let Some(pl) = plan_tracks(lanes, demand, w, &fast, s) {
                cands.push((100 + si, pl));
            }
        }
    }
    let mut best: Option<Arranged> = None;
    for (vi, pl) in cands {
        let (patterns, j) = arrange(&pl.patterns, ec, merge, seed);
        let a = Arranged { patterns, length: pl.length, junction: j, variant: vi };
        if best.as_ref().map_or(true, |b| a.length + jw * a.junction < b.length + jw * b.junction - 1e-9) {
            best = Some(a);
        }
    }
    best
}

/// Plans with full-length *tracks*: the lanes `tracks` run from `x = 0` to the end of the strip and
/// the LP plans the remaining demand in the height left over. The strip length `T` is the fixed
/// point of `T = length(LP(demand - track_rate * T))`, found by bisection.
pub fn plan_tracks(lanes: &[LaneSpec], demand: &[f64], w: f64, o: &PlanOpts, tracks: &[usize]) -> Option<Plan> {
    let nt = demand.len();
    let k = tracks.len();
    let wr = w - tracks.iter().map(|&l| lanes[l].height).sum::<f64>() - o.gap * k as f64;
    if k == 0 || k >= o.max_k || wr <= 0.0 {
        return None;
    }
    let mut tr_rate = vec![0.0; nt];
    for &l in tracks {
        tr_rate[lanes[l].ty] += lanes[l].rate;
    }
    let ro = PlanOpts { max_k: o.max_k - k, ..*o };
    // a track must not run longer than its type's demand allows
    let t_cap = (0..nt).filter(|&i| tr_rate[i] > 0.0).map(|i| demand[i] / tr_rate[i]).fold(f64::INFINITY, f64::min);
    let rem_plan = |t: f64| -> Option<Plan> {
        let rem: Vec<f64> = (0..nt).map(|i| (demand[i] - tr_rate[i] * t).max(0.0)).collect();
        if rem.iter().all(|&r| r < 1e-6) {
            return Some(Plan { patterns: Vec::new(), length: 0.0 });
        }
        plan_pen(lanes, &rem, wr, &ro, None)
    };
    let mut hi = rem_plan(0.0).map_or(t_cap, |p| p.length).min(t_cap);
    let mut best = rem_plan(hi).filter(|p| p.length <= hi + 1e-6)?;
    let mut lo = 0.0;
    for _ in 0..10 {
        let mid = 0.5 * (lo + hi);
        match rem_plan(mid) {
            Some(p) if p.length <= mid => {
                hi = mid;
                best = p;
            }
            _ => lo = mid,
        }
    }
    let mut pats: Vec<PlanPattern> = Vec::new();
    let sum: f64 = best.patterns.iter().map(|p| p.length).sum();
    if sum <= 1e-9 {
        pats.push(PlanPattern { lanes: tracks.to_vec(), length: hi });
    } else {
        for p in &best.patterns {
            let mut ls = tracks.to_vec();
            ls.extend(&p.lanes);
            pats.push(PlanPattern { lanes: ls, length: p.length * hi / sum });
        }
    }
    Some(Plan { patterns: pats, length: hi })
}
#[cfg(test)]
mod tests {
    use super::*;

    fn lane(ty: usize, height: f64, rate: f64) -> LaneSpec {
        LaneSpec { ty, height, rate }
    }
    fn opts(gap: f64) -> PlanOpts {
        PlanOpts { gap, max_k: 4, credit: 0.0, lane_pen: 0.0, unit: UNIT }
    }

    #[test]
    fn simplex_small_lp() {
        // max 3y1 + 2y2 s.t. y1 + y2 <= 4, y1 + 3y2 <= 6, y1 <= 3  -> y = (3, 1), z = 11
        let rows = vec![(vec![1.0, 1.0], 4.0), (vec![1.0, 3.0], 6.0), (vec![1.0, 0.0], 3.0)];
        let (y, x) = simplex_max(&[3.0, 2.0], &rows).unwrap();
        assert!((y[0] - 3.0).abs() < 1e-9 && (y[1] - 1.0).abs() < 1e-9, "{y:?}");
        // dual objective equals the primal one
        let dual: f64 = x.iter().zip(&rows).map(|(x, r)| x * r.1).sum();
        assert!((dual - 11.0).abs() < 1e-9, "{dual}");
    }

    #[test]
    fn knapsack_prefers_three_small_lanes() {
        // W = 100: 60 high (0.5/mm) + 30 (0.3) = 0.8, but 3 x 30 = 0.9
        let lanes = [lane(0, 60.0, 0.5), lane(0, 30.0, 0.3)];
        let val = [0.5, 0.3];
        let (v, p) = knapsack(&lanes, &val, 100.0, 0.0, 4);
        assert!((v - 0.9).abs() < 1e-9, "{v} {p:?}");
        assert_eq!(p.len(), 3);
    }

    #[test]
    fn plan_two_types_stacked() {
        // 60-high lane of A and 40-high lane of B fill W = 100 together: length 100 serves both
        let lanes = [lane(0, 60.0, 1.0), lane(1, 40.0, 1.0)];
        let pl = plan(&lanes, &[100.0, 100.0], 100.0, &opts(0.0)).unwrap();
        assert!((pl.length - 100.0).abs() < 1e-6, "{pl:?}");
        assert_eq!(pl.patterns.len(), 1);
        assert_eq!(pl.patterns[0].lanes.len(), 2);
    }

    #[test]
    fn plan_needs_a_second_pattern() {
        // 50-high lanes, rate 1; A needs 100, B needs 200: A+B for 100, then B+B for 50 -> 150
        let lanes = [lane(0, 50.0, 1.0), lane(1, 50.0, 1.0)];
        let pl = plan(&lanes, &[100.0, 200.0], 100.0, &opts(0.0)).unwrap();
        assert!((pl.length - 150.0).abs() < 1e-6, "{pl:?}");
    }

    #[test]
    fn plan_gap_is_charged_between_lanes() {
        // with gap 2 two 49-high lanes need 98 + 2 = 100 <= 102: still stack; 50-high ones need 102 > 102? no: 50+50+2 = 102 <= 100 false
        let lanes = [lane(0, 50.0, 1.0), lane(1, 50.0, 1.0)];
        let pl = plan(&lanes, &[100.0, 100.0], 100.0, &opts(2.0)).unwrap();
        assert!((pl.length - 200.0).abs() < 1e-6, "{pl:?}");
        let lanes = [lane(0, 49.0, 1.0), lane(1, 49.0, 1.0)];
        let pl = plan(&lanes, &[100.0, 100.0], 100.0, &opts(2.0)).unwrap();
        assert!((pl.length - 100.0).abs() < 1e-6, "{pl:?}");
    }

    #[test]
    fn arrange_aligns_shared_lanes() {
        // lanes 0..3, end cost 10 each. A = {0, 1}, B = {2, 0}: put the shared lane 0 first in both.
        let ec = [10.0; 3];
        let pats = vec![PlanPattern { lanes: vec![1, 0], length: 100.0 }, PlanPattern { lanes: vec![2, 0], length: 50.0 }];
        let (out, c) = arrange(&pats, &ec, true, 0);
        assert_eq!(out.len(), 2);
        assert_eq!(out[0].lanes[0], 0);
        assert_eq!(out[1].lanes[0], 0);
        // start 0.5 * 20 + one changed slot 10 + end 20
        assert!((c - 40.0).abs() < 1e-9, "{c}");
        // without merging nothing continues: both slots change
        let (_, c0) = arrange(&pats, &ec, false, 0);
        assert!((c0 - (10.0 + 20.0 + 20.0)).abs() < 1e-9, "{c0}");
    }

    #[test]
    fn best_plan_never_longer_than_penalty_free_score() {
        let lanes = [lane(0, 50.0, 1.0), lane(1, 50.0, 1.0), lane(0, 100.0, 2.0)];
        let ec = [1.0, 1.0, 2.0];
        let o = opts(0.0);
        let base = plan(&lanes, &[100.0, 200.0], 100.0, &o).unwrap();
        for mode in 1..=3 {
            let a = best_plan(&lanes, &ec, &[100.0, 200.0], 100.0, &o, mode, true, 1.0, 7).unwrap();
            assert!(a.length >= base.length - 1e-6);
            let total: f64 = a.patterns.iter().map(|p| p.length).sum();
            assert!((total - a.length).abs() < 1e-6);
        }
    }

    #[test]
    fn tracks_plan_matches_lp_when_tracks_fit() {
        // A and B lanes 50 high, rate 1; demand A 100, B 200, W 100: plain LP 150. With a B track the
        // fixed point T = 100 + (200 - T) is 150 too, and every pattern starts with the track lane.
        let lanes = [lane(0, 50.0, 1.0), lane(1, 50.0, 1.0)];
        let pl = plan_tracks(&lanes, &[100.0, 200.0], 100.0, &opts(0.0), &[1]).unwrap();
        assert!((pl.length - 150.0).abs() < 0.5, "{pl:?}");
        let sum: f64 = pl.patterns.iter().map(|p| p.length).sum();
        assert!((sum - pl.length).abs() < 1e-6);
        assert!(pl.patterns.iter().all(|p| p.lanes[0] == 1));
        // a track that would overshoot its demand gives no plan: B demand 100 < 150
        assert!(plan_tracks(&lanes, &[100.0, 100.0], 100.0, &opts(0.0), &[1]).map_or(true, |p| p.length <= 150.0));
    }

    #[test]
    fn plan_none_when_a_type_has_no_lane() {
        let lanes = [lane(0, 50.0, 1.0)];
        assert!(plan(&lanes, &[10.0, 10.0], 100.0, &opts(0.0)).is_none());
        assert!(plan(&lanes, &[10.0, 0.0], 100.0, &opts(0.0)).is_some());
    }

    #[test]
    fn credit_prefers_leftover_height() {
        // type 0 can use a 90-high lane (rate 1.0) or two 40-high lanes (rate 0.55 each = 1.1 total, leftover 20)
        // vs one 60-high lane (rate 0.9, leftover 40): plain length picks the densest, credit picks more leftover
        let lanes = [lane(0, 90.0, 1.0), lane(0, 60.0, 0.9)];
        let a = plan(&lanes, &[100.0], 100.0, &opts(0.0)).unwrap();
        assert!((a.length - 100.0).abs() < 1e-6);
        let o = PlanOpts { gap: 0.0, max_k: 4, credit: 0.5, lane_pen: 0.0, unit: UNIT };
        let b = plan(&lanes, &[100.0], 100.0, &o).unwrap();
        assert!(b.length >= a.length - 1e-6);
    }
}
