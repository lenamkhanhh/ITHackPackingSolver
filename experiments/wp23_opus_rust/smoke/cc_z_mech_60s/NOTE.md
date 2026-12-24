Mechanism smoke only, not a measurement of `wp23_cc_z`.

Run with `mini_smoke_r2.py --trial <dev copy of trial_wallpaper.py>` where the only change was
`"wp23_cc_reach_mm": 60.0` -> `1000.0` (the copy was deleted, not committed), so that Step 3.00 fires inside a
60 s budget. It shows the integrated code path works on real DEV30 data: two compactor calls per run
(`wp23_cc` events), outputs checker-valid with margin >= 1.0001 mm and the orientation lock respected.
