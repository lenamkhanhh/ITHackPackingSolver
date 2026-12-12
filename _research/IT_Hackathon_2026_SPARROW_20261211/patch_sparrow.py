"""Patch sparrow 6186a79 exploration: optional fixed target width (knapsack-style feasibility).

Env SPARROW_TARGET_WIDTH=t : never shrink below t; stop exploration as soon as a
feasible layout with width <= t exists. Env SPARROW_SHRINK_STEP=s overrides the
0.1% shrink step (s=1.0 jumps straight to t). Without the env vars behaviour is unchanged.
"""
from pathlib import Path
import sys

path = Path(sys.argv[1])/'src/optimizer/explore.rs'
src = path.read_text()
old_shrink = "            let next_width = current_width * (1.0 - config.shrink_step);\n"
new_shrink = (
    "            if let Some(t) = target_width {\n"
    "                if current_width <= t {\n"
    "                    info!(\"[EXPL] target width {:.3} reached (width: {:.3})\", t, current_width);\n"
    "                    break;\n"
    "                }\n"
    "            }\n"
    "            let step = std::env::var(\"SPARROW_SHRINK_STEP\").ok().and_then(|s| s.parse::<f32>().ok()).unwrap_or(config.shrink_step);\n"
    "            let mut next_width = current_width * (1.0 - step);\n"
    "            if let Some(t) = target_width { next_width = next_width.max(t); }\n"
)
old_lb = "    let width_lower_bound = super::strip_width_lower_bound(&sep.prob);\n"
new_lb = old_lb + "    let target_width: Option<f32> = std::env::var(\"SPARROW_TARGET_WIDTH\").ok().and_then(|s| s.parse::<f32>().ok());\n"
assert src.count(old_shrink) == 1 and src.count(old_lb) == 1, 'anchor drift'
src = src.replace(old_shrink, new_shrink).replace(old_lb, new_lb)
path.write_text(src)
print('patched', path)
