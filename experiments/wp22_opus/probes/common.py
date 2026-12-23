"""Shared helpers for the wp22 BTC60 probes (G1-G4, E1-E4). Measurement only.

Environment:
  SPYRROW_PATCHED_DIR  dir holding the BOLT-patched spyrrow (experiments/bigjump_v3/build_spyrrow_bigjump.sh); E1-E4 need it
  PROBE_SITE           optional extra site dir (e.g. `pip install --target <dir> pyclipper` for G1)
  PROBE_SCRATCH        scratch dir for solver runs (default bench/work/wp22_probes, gitignored)
Only bench/data/dev/set_*.json (BTC60) is read.
"""
import sys, os, json, glob, math

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PATCHED = os.environ.get("SPYRROW_PATCHED_DIR", "")
SCRATCH = os.environ.get("PROBE_SCRATCH", os.path.join(ROOT, "bench", "work", "wp22_probes"))
for sub in [os.path.join("experiments", "wallpaper_router"), os.path.join("experiments", "bigjump_v3"),
            os.path.join("experiments", "periodic_x"), os.path.join("experiments", "bolt_z300"),
            os.path.join("experiments", "hybrid_v1", "frozen", "checker"),
            os.path.join("experiments", "hybrid_v1", "frozen", "solver"),
            os.path.join("experiments", "hybrid_v1", "frozen", "vinh")][::-1]:
    sys.path.insert(0, os.path.join(ROOT, sub))
if os.environ.get("PROBE_SITE"):
    sys.path.insert(0, os.environ["PROBE_SITE"])
if PATCHED:
    sys.path.insert(0, PATCHED)
OUT = os.path.join(ROOT, "experiments", "wp22_opus", "probes", "out")
os.makedirs(OUT, exist_ok=True)
import validate_layout  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402


def dev_files():
    fs = sorted(glob.glob(os.path.join(ROOT, "bench", "data", "dev", "set_*.json")))
    assert len(fs) == 60, len(fs)
    return fs


def load(f):
    data = json.load(open(f, encoding="utf-8"))
    L, W, pieces = validate_layout.read_problem(data)
    return os.path.splitext(os.path.basename(f))[0], data, L, W, pieces


def mbr_offset(vertices):
    c = list(Polygon(vertices).minimum_rotated_rectangle.exterior.coords)
    return (45.0 - math.degrees(math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]))) % 90.0 - 45.0


def mbr_dims(vertices):
    c = list(Polygon(vertices).minimum_rotated_rectangle.exterior.coords)
    return math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1]), math.hypot(c[2][0] - c[1][0], c[2][1] - c[1][1])


def longedge(vertices):
    n = len(vertices)
    best = (-1, 0)
    for i in range(n):
        ex = vertices[(i + 1) % n][0] - vertices[i][0]
        ey = vertices[(i + 1) % n][1] - vertices[i][1]
        length = math.hypot(ex, ey)
        if length > best[0]:
            best = (length, (45.0 - math.degrees(math.atan2(ey, ex))) % 90.0 - 45.0)
    return best
