//! Timing of `TwoLevel::find` on a 6000 x 1500 sheet with ~200 placed real pieces.
//!
//! cargo run --release --example bitgrid_bench
//!
//! Pieces come from bench/data/dev/set_000018.json and set_000046.json (random angles, random valid
//! positions). Reports ms per call for the coarse scan alone and for the full find (coarse scan +
//! fine re-check and slide), for three piece sizes, BottomLeft and Contact, in two fill states.

use lattice_bitgrid::bitgrid::{rasterize, Score, TwoLevel};
use lattice_bitgrid::geom::*;
use lattice_bitgrid::instance::Instance;
use lattice_bitgrid::layout::{Layout, Placed};
use std::path::Path;
use std::time::Instant;

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0.wrapping_mul(0x2545F4914F6CDD1D)
    }
    fn range(&mut self, a: f64, b: f64) -> f64 {
        a + (b - a) * ((self.next() >> 11) as f64 / (1u64 << 53) as f64)
    }
    fn idx(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
}

fn load(name: &str) -> Instance {
    let p = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../bench/data/dev").join(name);
    Instance::from_file(&p, None, 0.0).expect("dev instance")
}

fn main() {
    let mut items: Vec<Shape> = Vec::new();
    for f in ["set_000018.json", "set_000046.json"] {
        items.extend(load(f).items.iter().map(|it| it.shape.clone()));
    }
    let (l, w) = (6000.0, 1500.0);
    let mut by_size: Vec<(f64, usize)> = items
        .iter()
        .enumerate()
        .map(|(i, s)| (s.aabb().width().max(s.aabb().height()), i))
        .collect();
    by_size.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let picks = [("small", by_size[by_size.len() / 10].1), ("median", by_size[by_size.len() / 2].1), ("large", by_size[by_size.len() * 9 / 10].1)];

    // "random": random valid positions in x < 3500 (holes everywhere);
    // "greedy-BL": every piece placed at the best BottomLeft position found by TwoLevel::find (a dense
    // left-justified front, like a solver's layout), x_max is then irrelevant.
    for (state, x_max, target) in [("random half-full", 3500.0, 200usize), ("greedy-BL", 0.0, 200usize)] {
        let mut rng = Rng(0xBEEF);
        let mut lay = Layout::new(l, w);
        let mut tl = TwoLevel::auto(l, w);
        let t0 = Instant::now();
        let mut n = 0;
        for _ in 0..400_000 {
            if n >= target {
                break;
            }
            let ii = rng.idx(items.len());
            let rot = items[ii].rotated_deg(rng.range(0.0, 360.0));
            let b = rot.aabb();
            let t = if x_max == 0.0 {
                match tl.find(&rot, 1, Score::BottomLeft).first() {
                    Some(c) => c.t,
                    None => continue,
                }
            } else {
                let (hx, hy) = (x_max - b.width(), w - b.height());
                if hx <= 0.0 || hy <= 0.0 {
                    continue;
                }
                V2::new(rng.range(0.0, hx) - b.x0, rng.range(0.0, hy) - b.y0)
            };
            let placed = rot.translated(t);
            if lay.can_place(&placed) {
                tl.mark(&placed);
                lay.add(Placed { item: ii, set_id: n as u32, angle_deg: 0.0, pos: t, shape: placed });
                n += 1;
            }
        }
        println!("  max x of placed pieces: {:.0} mm", lay.max_x());
        // mark cost
        let probe = items[picks[1].1].rotated_deg(33.0).translated(V2::new(5000.0, 700.0));
        let tm = Instant::now();
        for _ in 0..200 {
            tl.mark(&probe);
        }
        let mark_ms = tm.elapsed().as_secs_f64() * 1000.0 / 200.0;
        println!(
            "== {state}: {n} pieces placed ({:.1}s incl. random search); coarse {}x{} cells ({} words/row), fine {}x{} ({} words/row); mark() {:.3} ms",
            t0.elapsed().as_secs_f64(),
            tl.coarse.nx,
            tl.coarse.ny,
            tl.coarse.words,
            tl.fine.nx,
            tl.fine.ny,
            tl.fine.words,
            mark_ms
        );
        // the 200 probe marks above sit at (5000, 700) in both states: they only add one more piece
        for (name, ii) in picks {
            let b = items[ii].aabb();
            for score in [Score::BottomLeft, Score::Contact] {
                let reps = 200;
                let angles: Vec<f64> = (0..reps).map(|_| rng.range(0.0, 360.0)).collect();
                let shapes: Vec<Shape> = angles.iter().map(|&a| items[ii].rotated_deg(a)).collect();
                // warm-up
                for s in shapes.iter().take(10) {
                    std::hint::black_box(tl.find(s, 4, score));
                }
                let t = Instant::now();
                let mut found = 0usize;
                for s in &shapes {
                    found += tl.find(s, 4, score).len();
                }
                let full = t.elapsed().as_secs_f64() * 1000.0 / reps as f64;
                let t = Instant::now();
                let mut cf = 0usize;
                for s in &shapes {
                    let m = rasterize(s, tl.coarse.cell);
                    cf += tl.coarse.candidates(&m, l, w, 8, score).len();
                }
                let coarse = t.elapsed().as_secs_f64() * 1000.0 / reps as f64;
                println!(
                    "  {name:<6} ({:>5.0} x {:>5.0} mm) {:?}: find {full:.3} ms (coarse scan incl. mask {coarse:.3} ms), {:.1} cands/find, {:.1} coarse hits",
                    b.width(),
                    b.height(),
                    score,
                    found as f64 / reps as f64,
                    cf as f64 / reps as f64
                );
            }
        }
    }
}
