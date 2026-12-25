//! Cross-validation probe for `geom.rs` / `layout.rs` (see `experiments/lattice_bitgrid/xval/`).
//!
//! `geom_probe QUERIES.json RESULTS.json`
//!
//! QUERIES is a JSON list. A shape is `{"poly": [[x, y], ...]}` or `{"circle": [cx, cy, r]}`; a direction
//! is `[dx, dy]` (used as given, callers pass unit vectors). Ops (field `op`):
//!
//! * `dist`:          `a`, `b`                                -> `{"v": distance}`
//! * `first_contact`: `moving`, `fixed`, `d`, `t_max`         -> `{"t": t}`
//! * `last_exit`:     `moving`, `fixed`, `d`, `t_lo`, `t_hi`  -> `{"t": t}` (null = -infinity)
//! * `push_limit`:    `L`, `W`, `placed`, `s`, `d`, `t_max`   -> `{"t": t}`
//! * `can_place`:     `L`, `W`, `placed`, `s`                 -> `{"ok": bool}`
//! * `self_check`:    `L`, `W`, `shapes`                      -> `{"ok": true, "min": f|null}` or `{"ok": false, "err": str}`
//!
//! Optional `reps` (default 1) repeats the call and every result carries `us`, the mean microseconds per
//! call (layout build time excluded). Non-finite numbers come back as null.

use lattice_bitgrid::geom::*;
use lattice_bitgrid::layout::{Layout, Placed};
use serde_json::{json, Value};
use std::time::Instant;

fn num(v: &Value, what: &str) -> Result<f64, String> {
    v.as_f64().ok_or_else(|| format!("{what}: not a number"))
}

fn shape(v: &Value) -> Result<Shape, String> {
    if let Some(p) = v.get("poly") {
        let a = p.as_array().ok_or("poly: not a list")?;
        let mut pts = Vec::with_capacity(a.len());
        for q in a {
            let q = q.as_array().ok_or("poly: bad point")?;
            if q.len() != 2 {
                return Err("poly: point needs 2 numbers".into());
            }
            pts.push(V2::new(num(&q[0], "x")?, num(&q[1], "y")?));
        }
        if pts.len() < 3 {
            return Err("poly: fewer than 3 points".into());
        }
        Ok(Shape::Poly(Polygon::new(pts)))
    } else if let Some(c) = v.get("circle") {
        let c = c.as_array().ok_or("circle: not a list")?;
        if c.len() != 3 {
            return Err("circle: needs [cx, cy, r]".into());
        }
        Ok(Shape::Circle(Circle { c: V2::new(num(&c[0], "cx")?, num(&c[1], "cy")?), r: num(&c[2], "r")? }))
    } else {
        Err("shape needs poly or circle".into())
    }
}

fn shapes(v: &Value) -> Result<Vec<Shape>, String> {
    v.as_array().ok_or("expected a list of shapes")?.iter().map(shape).collect()
}

fn dir(v: &Value) -> Result<V2, String> {
    let a = v.as_array().ok_or("d: not a list")?;
    if a.len() != 2 {
        return Err("d: needs 2 numbers".into());
    }
    Ok(V2::new(num(&a[0], "dx")?, num(&a[1], "dy")?))
}

fn field<'a>(q: &'a Value, k: &str) -> Result<&'a Value, String> {
    q.get(k).ok_or_else(|| format!("missing field {k}"))
}

fn layout(q: &Value, key: &str) -> Result<Layout, String> {
    let mut lay = Layout::new(num(field(q, "L")?, "L")?, num(field(q, "W")?, "W")?);
    for (i, s) in shapes(field(q, key)?)?.into_iter().enumerate() {
        lay.add(Placed { item: i, set_id: 0, angle_deg: 0.0, pos: V2::default(), shape: s });
    }
    Ok(lay)
}

fn timed<T, F: FnMut() -> T>(reps: usize, mut f: F) -> (T, f64) {
    let t0 = Instant::now();
    let mut out = f();
    for _ in 1..reps {
        out = std::hint::black_box(f());
    }
    (out, t0.elapsed().as_secs_f64() * 1e6 / reps as f64)
}

fn run(q: &Value) -> Result<Value, String> {
    let op = field(q, "op")?.as_str().ok_or("op: not a string")?;
    let reps = q.get("reps").and_then(|r| r.as_u64()).unwrap_or(1).max(1) as usize;
    match op {
        "dist" => {
            let (a, b) = (shape(field(q, "a")?)?, shape(field(q, "b")?)?);
            let (v, us) = timed(reps, || shape_dist(&a, &b, 1e9));
            Ok(json!({"v": v, "us": us}))
        }
        "first_contact" => {
            let (m, f) = (shape(field(q, "moving")?)?, shape(field(q, "fixed")?)?);
            let (d, tm) = (dir(field(q, "d")?)?, num(field(q, "t_max")?, "t_max")?);
            let (t, us) = timed(reps, || first_contact(&m, &f, d, tm));
            Ok(json!({"t": t, "us": us}))
        }
        "last_exit" => {
            let (m, f) = (shape(field(q, "moving")?)?, shape(field(q, "fixed")?)?);
            let d = dir(field(q, "d")?)?;
            let (lo, hi) = (num(field(q, "t_lo")?, "t_lo")?, num(field(q, "t_hi")?, "t_hi")?);
            let (t, us) = timed(reps, || last_exit(&m, &f, d, lo, hi));
            Ok(json!({"t": t, "us": us}))
        }
        "push_limit" => {
            let lay = layout(q, "placed")?;
            let s = shape(field(q, "s")?)?;
            let (d, tm) = (dir(field(q, "d")?)?, num(field(q, "t_max")?, "t_max")?);
            let (t, us) = timed(reps, || lay.push_limit(&s, d, tm));
            Ok(json!({"t": t, "us": us}))
        }
        "can_place" => {
            let lay = layout(q, "placed")?;
            let s = shape(field(q, "s")?)?;
            let (ok, us) = timed(reps, || lay.can_place(&s));
            Ok(json!({"ok": ok, "us": us}))
        }
        "self_check" => {
            let lay = layout(q, "shapes")?;
            let (r, us) = timed(reps, || lay.self_check());
            Ok(match r {
                Ok(m) => json!({"ok": true, "min": m, "us": us}),
                Err(e) => json!({"ok": false, "err": e, "us": us}),
            })
        }
        _ => Err(format!("unknown op {op}")),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 {
        eprintln!("usage: geom_probe QUERIES.json RESULTS.json");
        std::process::exit(2);
    }
    let text = std::fs::read_to_string(&args[1]).unwrap_or_else(|e| {
        eprintln!("cannot read {}: {e}", args[1]);
        std::process::exit(2)
    });
    let queries: Value = serde_json::from_str(&text).unwrap_or_else(|e| {
        eprintln!("bad JSON in {}: {e}", args[1]);
        std::process::exit(2)
    });
    let list = queries.as_array().unwrap_or_else(|| {
        eprintln!("queries must be a JSON list");
        std::process::exit(2)
    });
    let out: Vec<Value> = list.iter().map(|q| run(q).unwrap_or_else(|e| json!({"error": e}))).collect();
    let s = serde_json::to_string(&Value::Array(out)).expect("serialise");
    std::fs::write(&args[2], s).unwrap_or_else(|e| {
        eprintln!("cannot write {}: {e}", args[2]);
        std::process::exit(2)
    });
}
