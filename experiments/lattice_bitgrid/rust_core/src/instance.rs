//! BTC input parsing (serde_json::Value, no derive) and contest-format output.
//!
//! Input: {"L", "W", "pieces": [{"id", "quantity", "vertices": [[x, y], ...]} | {"id", "quantity",
//! "radius"}], "rotation"?: "Z" | "B" | "S"}. Output: {"placements": [{"set_id", "piece_id",
//! "vertices"} | {"set_id", "piece_id", "center"}]}, vertices in the input order (checker.py refits the
//! rigid motion from them). Only complete sets are written.
//!
//! Orientation modes follow `experiments/bolt_z300/orientation.py` and `bs_pair_runner`: Z free,
//! B = {0, 180} deg, S = {0} deg (+-tilt when the run allows a grain tolerance). W > L inputs are
//! rotated by the Python wrapper (`v3_wrapper.py`), not here.

use crate::geom::*;
use crate::layout::Layout;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::path::Path;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Z,
    B,
    S,
}

impl Mode {
    pub fn parse(s: &str) -> Option<Mode> {
        match s.trim().to_ascii_uppercase().as_str() {
            "Z" => Some(Mode::Z),
            "B" => Some(Mode::B),
            "S" => Some(Mode::S),
            _ => None,
        }
    }
    pub fn as_str(&self) -> &'static str {
        match self {
            Mode::Z => "Z",
            Mode::B => "B",
            Mode::S => "S",
        }
    }
    /// Grain base angles of the locked modes (empty for Z = any angle).
    pub fn base_angles(&self) -> &'static [f64] {
        match self {
            Mode::Z => &[],
            Mode::B => &[0.0, 180.0],
            Mode::S => &[0.0],
        }
    }
    /// True when 180-degree turns are legal (Z and B).
    pub fn allows_180(&self) -> bool {
        matches!(self, Mode::Z | Mode::B)
    }
    /// Whether a pose angle is legal under this mode with grain tolerance `tilt` (degrees).
    pub fn allows(&self, deg: f64, tilt: f64) -> bool {
        match self {
            Mode::Z => true,
            _ => self.base_angles().iter().any(|&b| {
                let d = (norm_deg(deg) - b).rem_euclid(360.0);
                d.min(360.0 - d) <= tilt + 1e-9
            }),
        }
    }
}

#[derive(Clone, Debug)]
pub struct Item {
    pub id: String,
    pub qty: u32,
    /// Local shape exactly as given (polygon vertices in input order; circle centred at the origin).
    pub shape: Shape,
    pub area: f64,
}

impl Item {
    pub fn is_circle(&self) -> bool {
        self.shape.is_circle()
    }
    pub fn radius(&self) -> Option<f64> {
        match &self.shape {
            Shape::Circle(c) => Some(c.r),
            _ => None,
        }
    }
}

#[derive(Clone, Debug)]
pub struct Instance {
    pub l: f64,
    pub w: f64,
    pub items: Vec<Item>,
    pub mode: Mode,
    pub tilt: f64,
}

fn num(v: &Value, what: &str) -> Result<f64, String> {
    v.as_f64().filter(|x| x.is_finite()).ok_or_else(|| format!("{what} must be a finite number"))
}

impl Instance {
    /// Parses a BTC instance. `mode` overrides the input's "rotation" field (default Z).
    pub fn from_value(v: &Value, mode: Option<Mode>, tilt: f64) -> Result<Instance, String> {
        let l = num(&v["L"], "L")?;
        let w = num(&v["W"], "W")?;
        if l <= 0.0 || w <= 0.0 {
            return Err("L and W must be positive".into());
        }
        let file_mode = v.get("rotation").and_then(|r| r.as_str()).and_then(Mode::parse);
        let mode = mode.or(file_mode).unwrap_or(Mode::Z);
        let arr = v["pieces"].as_array().ok_or("pieces must be a list")?;
        let mut items = Vec::with_capacity(arr.len());
        for p in arr {
            let id = p["id"].as_str().ok_or("piece id must be a string")?.to_string();
            let qty = num(&p["quantity"], "quantity")?;
            if qty < 1.0 || qty.fract() != 0.0 {
                return Err(format!("{id}: quantity must be a positive integer"));
            }
            let shape = if let Some(r) = p.get("radius") {
                let r = num(r, "radius")?;
                Shape::Circle(Circle { c: V2::new(0.0, 0.0), r })
            } else {
                let vs = p["vertices"].as_array().ok_or_else(|| format!("{id}: vertices missing"))?;
                let mut pts = Vec::with_capacity(vs.len());
                for q in vs {
                    let x = num(&q[0], "x")?;
                    let y = num(&q[1], "y")?;
                    pts.push(V2::new(x, y));
                }
                if pts.len() < 3 {
                    return Err(format!("{id}: fewer than 3 vertices"));
                }
                Shape::Poly(Polygon::new(pts))
            };
            let area = shape.area();
            items.push(Item { id, qty: qty as u32, shape, area });
        }
        if items.is_empty() {
            return Err("no pieces".into());
        }
        Ok(Instance { l, w, items, mode, tilt: tilt.max(0.0) })
    }

    pub fn from_str(text: &str, mode: Option<Mode>, tilt: f64) -> Result<Instance, String> {
        let text = text.trim_start_matches('\u{feff}');
        let v: Value = serde_json::from_str(text).map_err(|e| format!("bad JSON: {e}"))?;
        Instance::from_value(&v, mode, tilt)
    }

    pub fn from_file(path: &Path, mode: Option<Mode>, tilt: f64) -> Result<Instance, String> {
        let text = std::fs::read_to_string(path).map_err(|e| format!("{}: {e}", path.display()))?;
        Instance::from_str(&text, mode, tilt)
    }

    /// Area of one complete set (kit).
    pub fn kit_area(&self) -> f64 {
        self.items.iter().map(|it| it.area * it.qty as f64).sum()
    }
    /// Pieces per set.
    pub fn per_set(&self) -> u32 {
        self.items.iter().map(|it| it.qty).sum()
    }
    /// Area upper bound on the number of sets: floor(L * W / kit_area).
    pub fn ub(&self) -> u32 {
        ((self.l * self.w) / self.kit_area() + 1e-9).floor().max(0.0) as u32
    }
}

/// Set ids whose every item appears exactly `qty` times in the layout.
pub fn complete_sets(inst: &Instance, layout: &Layout) -> Vec<u32> {
    let mut counts: HashMap<u32, Vec<u32>> = HashMap::new();
    for p in &layout.placed {
        let c = counts.entry(p.set_id).or_insert_with(|| vec![0; inst.items.len()]);
        c[p.item] += 1;
    }
    let mut ok: Vec<u32> = counts
        .into_iter()
        .filter(|(_, c)| c.iter().zip(&inst.items).all(|(n, it)| *n == it.qty))
        .map(|(s, _)| s)
        .collect();
    ok.sort_unstable();
    ok
}

/// Contest output for the complete sets of `layout` (incomplete sets are dropped, so the file is
/// always kit-valid).
pub fn solution_value(inst: &Instance, layout: &Layout) -> Value {
    let ok: std::collections::HashSet<u32> = complete_sets(inst, layout).into_iter().collect();
    let mut placements = Vec::with_capacity(layout.placed.len());
    for p in &layout.placed {
        if !ok.contains(&p.set_id) {
            continue;
        }
        let pid = &inst.items[p.item].id;
        match &p.shape {
            Shape::Circle(c) => placements.push(json!({"set_id": p.set_id, "piece_id": pid, "center": [c.c.x, c.c.y]})),
            Shape::Poly(poly) => {
                let vs: Vec<[f64; 2]> = poly.pts.iter().map(|q| [q.x, q.y]).collect();
                placements.push(json!({"set_id": p.set_id, "piece_id": pid, "vertices": vs}));
            }
        }
    }
    json!({ "placements": placements })
}

/// Writes `text` to `path` through a temporary file and a rename, so a reader never sees half a file.
pub fn write_atomic(path: &Path, text: &str) -> std::io::Result<()> {
    let mut tmp = path.as_os_str().to_owned();
    tmp.push(".tmp");
    let tmp = std::path::PathBuf::from(tmp);
    std::fs::write(&tmp, text)?;
    std::fs::rename(&tmp, path)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::layout::Placed;

    const SAMPLE: &str = r#"{"L": 100, "W": 50, "rotation": "B", "pieces": [
        {"id": "a", "quantity": 2, "vertices": [[0,0],[10,0],[10,5],[0,5]]},
        {"id": "c", "quantity": 1, "radius": 3}]}"#;

    #[test]
    fn parse_and_bounds() {
        let inst = Instance::from_str(SAMPLE, None, 0.0).unwrap();
        assert_eq!(inst.mode, Mode::B);
        assert_eq!(inst.items.len(), 2);
        assert_eq!(inst.per_set(), 3);
        let kit = 2.0 * 50.0 + std::f64::consts::PI * 9.0;
        assert!((inst.kit_area() - kit).abs() < 1e-9);
        assert_eq!(inst.ub(), (5000.0 / kit).floor() as u32);
        let forced = Instance::from_str(SAMPLE, Some(Mode::S), 0.0).unwrap();
        assert_eq!(forced.mode, Mode::S);
    }

    #[test]
    fn mode_angles() {
        assert!(Mode::S.allows(0.0, 0.0) && !Mode::S.allows(180.0, 0.0) && Mode::S.allows(359.5, 1.0));
        assert!(Mode::B.allows(180.0, 0.0) && !Mode::B.allows(90.0, 0.0) && Mode::B.allows(181.0, 2.0));
        assert!(Mode::Z.allows(37.0, 0.0));
        assert!(Mode::B.allows_180() && !Mode::S.allows_180());
    }

    #[test]
    fn output_keeps_only_complete_sets() {
        let inst = Instance::from_str(SAMPLE, None, 0.0).unwrap();
        let mut lay = Layout::new(inst.l, inst.w);
        let a = &inst.items[0].shape;
        let c = &inst.items[1].shape;
        lay.add(Placed::new(0, 0, a, 0.0, V2::new(0.0, 0.0)));
        lay.add(Placed::new(0, 0, a, 180.0, V2::new(30.0, 5.0)));
        lay.add(Placed::new(1, 0, c, 0.0, V2::new(50.0, 10.0)));
        lay.add(Placed::new(0, 1, a, 0.0, V2::new(70.0, 0.0))); // set 1 incomplete
        assert_eq!(complete_sets(&inst, &lay), vec![0]);
        let v = solution_value(&inst, &lay);
        let pl = v["placements"].as_array().unwrap();
        assert_eq!(pl.len(), 3);
        assert_eq!(pl[2]["center"][0].as_f64().unwrap(), 50.0);
        // the 180-degree copy is exact: (10,5) -> (-10,-5) + (30,5) = (20, 0)
        assert_eq!(pl[1]["vertices"][2][0].as_f64().unwrap(), 20.0);
        assert_eq!(pl[1]["vertices"][2][1].as_f64().unwrap(), 0.0);
    }
}
