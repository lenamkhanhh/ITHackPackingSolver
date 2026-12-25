//! Lattice probe: best P1 / P2 density of the top-5 piece types (by area) of one BTC case.
//!
//! cargo run --release --example lattice_probe -- <case.json> [Z|B|S] [tilt]

use lattice_bitgrid::geom::Shape;
use lattice_bitgrid::instance::{Instance, Mode};
use lattice_bitgrid::lattice::{best_lattices, hex_lattice, Lattice, LatticeKind, LatticeOpts};
use std::path::Path;
use std::time::Instant;

fn best(lats: &[Lattice], kind: LatticeKind) -> Option<&Lattice> {
    lats.iter().filter(|l| l.kind == kind).max_by(|a, b| a.density.partial_cmp(&b.density).unwrap())
}

fn show(name: &str, l: Option<&Lattice>) {
    match l {
        Some(l) => println!(
            "    {name}: density {:.4} angle {:.3} dx {:.3} v ({:.3}, {:.3}) t ({:.3}, {:.3})",
            l.density, l.angle_deg, l.u.x, l.v.x, l.v.y, l.t.x, l.t.y
        ),
        None => println!("    {name}: none"),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: lattice_probe <case.json> [Z|B|S] [tilt]");
        std::process::exit(2);
    }
    let mode = args.get(2).and_then(|m| Mode::parse(m)).unwrap_or(Mode::Z);
    let tilt: f64 = args.get(3).and_then(|t| t.parse().ok()).unwrap_or(0.0);
    let inst = match Instance::from_file(Path::new(&args[1]), Some(mode), tilt) {
        Ok(i) => i,
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(1);
        }
    };
    println!("{} mode {} tilt {} L {} W {} types {}", args[1], mode.as_str(), tilt, inst.l, inst.w, inst.items.len());
    let mut order: Vec<usize> = (0..inst.items.len()).collect();
    order.sort_by(|&a, &b| inst.items[b].area.partial_cmp(&inst.items[a].area).unwrap());
    for &i in order.iter().take(5) {
        let it = &inst.items[i];
        match &it.shape {
            Shape::Circle(c) => {
                let h = hex_lattice(c.r);
                println!("  {} circle r {:.3} area {:.1} qty {}", it.id, c.r, it.area, it.qty);
                show("Hex", Some(&h));
            }
            Shape::Poly(p) => {
                let t = Instant::now();
                let lats = best_lattices(p, mode, tilt, &LatticeOpts::default());
                let ms = t.elapsed().as_secs_f64() * 1e3;
                println!("  {} verts {} area {:.1} qty {} time {:.1} ms", it.id, p.len(), it.area, it.qty, ms);
                show("P1", best(&lats, LatticeKind::P1));
                show("P2", best(&lats, LatticeKind::P2));
            }
        }
    }
}
