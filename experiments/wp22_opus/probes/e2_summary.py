from common import *
R=json.load(open(os.path.join(OUT,"E2.json")))
with open(os.path.join(OUT,"E2.md"),"w") as o:
    o.write("# E2 direct full-strip vs tile chain (smoke: wp21_flat_only, budget 60, seed 42; direct: best_n+1 kits, workers=3, 60 s, seed 7, discrete grid build, no squeeze)\n\n| family | mode | best_n | best_next_len (chain) | direct k | direct extent | direct - chain (mm) | direct <= 6000? | chain <= 6000? |\n|---|---|---|---|---|---|---|---|---|\n")
    for r in R:
        o.write(f"| {r['family']} | {r['mode']} | {r['best_n']} | {r['best_next_len']} | {r['direct_k']} | {r['direct_extent']:.1f} | {r['direct_extent']-r['best_next_len']:+.1f} | {r['direct_fits_L']} | {r['best_next_len']<=6000} |\n")
print(open(os.path.join(OUT,"E2.md")).read())
