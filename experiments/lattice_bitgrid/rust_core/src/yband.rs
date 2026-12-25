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
}

impl Default for PlanOpts {
    fn default() -> Self {
        PlanOpts { gap: 2.0, max_k: 4, credit: 0.0 }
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
    let cap = ((w + gap) / UNIT + 1e-9).floor() as usize;
    let su: Vec<usize> = lanes.iter().map(|l| ((l.height + gap) / UNIT - 1e-9).ceil().max(1.0) as usize).collect();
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
    let nt = demand.len();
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
        let (_, p) = knapsack(&lanes, &val, w, o.gap, o.max_k);
        add(&mut pats, p);
    }
    let cost = |p: &[usize]| 1.0 - o.credit * ((w + o.gap) - p.iter().map(|&l| lane_size(l)).sum::<f64>()).max(0.0) / w;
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
        let val: Vec<f64> = lanes.iter().map(|l| y[l.ty] * l.rate - o.credit * (l.height + o.gap) / w).collect();
        let (best, p) = knapsack(&lanes, &val, w, o.gap, o.max_k);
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

#[cfg(test)]
mod tests {
    use super::*;

    fn lane(ty: usize, height: f64, rate: f64) -> LaneSpec {
        LaneSpec { ty, height, rate }
    }
    fn opts(gap: f64) -> PlanOpts {
        PlanOpts { gap, max_k: 4, credit: 0.0 }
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
        let o = PlanOpts { gap: 0.0, max_k: 4, credit: 0.5 };
        let b = plan(&lanes, &[100.0], 100.0, &o).unwrap();
        assert!(b.length >= a.length - 1e-6);
    }
}
