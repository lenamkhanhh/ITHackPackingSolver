"""Bench of the marker finisher: python docs/lab/finisher_bench.py LAYOUT_DIR OUT.tsv SECONDS "{'seed': 0}" [index ...]

LAYOUT_DIR holds solver results named theta0__CASE__MODE__s0.out.json; the marker with the most fabric of each file is
used. Pass {'slp': 1} for the old compact_marker_slp."""
import glob
import os
import sys
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402

from finals_core.nesting.compact_finisher import compact_marker_slp  # noqa: E402
from finals_core.nesting.fallback import check_one_marker  # noqa: E402
from finals_core.nesting.finisher import finish_marker  # noqa: E402
from finals_core.schema import Solution, load_instance, read_json  # noqa: E402

folder, out, secs, kw = sys.argv[1], sys.argv[2], float(sys.argv[3]), eval(sys.argv[4])
files = sorted(glob.glob(os.path.join(folder, "*.out.json")))
fn = compact_marker_slp if kw.pop("slp", 0) else finish_marker
gains = []
for i in [int(a) for a in sys.argv[5:]] or range(len(files)):
    _, case, mode, _ = os.path.basename(files[i]).split("__")
    inst = load_instance(os.path.join(ROOT, "finals_data", case + ".json"))
    m = max(Solution.from_output_json(inst, read_json(files[i])).markers, key=lambda k: k.plies * k.length)
    t = time.perf_counter()
    r = fn(inst, m, mode, time_s=secs, **kw)
    t = time.perf_counter() - t
    ok = check_one_marker(inst, r.ratio, r.placements, mode, marker_id=r.marker_id, spreads=r.spreads).ok
    gains.append(100 * (1 - r.length / m.length))
    with open(out, "a", encoding="utf-8") as fh:
        fh.write(f"{i}\t{case}\t{mode}\t{m.length:.3f}\t{r.length:.3f}\t{gains[-1]:.4f}\t{t:.2f}\t{ok}\t"
                 f"{fn.last.get('error', '')}\n")
print(f"mean {np.mean(gains):.4f} median {np.median(gains):.4f}", np.round(gains, 2))
