"""Read-only audit of the published IT Hackathon inputs; writes research statistics."""
import collections
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent
files = sorted((ROOT / 'sources' / 'ITHackathon' / 'train').glob('*.json'))
rows = []
errors = []
vertex_counts = []
quantities = []
hull_fill = []
diameters = []
all_hashes = collections.Counter()
circles = 0
clockwise = 0
nonconvex = 0
max_decimal_digits = 0
manifest = hashlib.sha256()
for path in files:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    manifest.update((path.name + ':' + digest + '\n').encode())
    all_hashes[digest] += 1
    obj = json.loads(raw)
    if (obj['L'], obj['W']) != (6000, 1500):
        errors.append([path.name, 'unexpected fabric dimensions'])
    area = 0.0
    nitems = 0
    ids = set()
    for piece in obj['pieces']:
        if piece['id'] in ids:
            errors.append([path.name, piece['id'], 'duplicate id'])
        ids.add(piece['id'])
        q = piece['quantity']
        if not isinstance(q, int) or q <= 0:
            errors.append([path.name, piece['id'], 'invalid quantity'])
        quantities.append(q)
        nitems += q
        if 'radius' in piece:
            circles += 1
            area += q * math.pi * piece['radius'] ** 2
            continue
        vertices = piece['vertices']
        for xy in vertices:
            for coordinate in xy:
                max_decimal_digits = max(max_decimal_digits, len(str(coordinate).partition('.')[2]))
        vertex_counts.append(len(vertices))
        poly = Polygon(vertices)
        signed_area = sum(a[0]*b[1] - b[0]*a[1] for a, b in zip(vertices, vertices[1:] + vertices[:1])) / 2
        clockwise += signed_area < 0
        if signed_area <= 0 or not poly.is_valid or not poly.exterior.is_simple:
            errors.append([path.name, piece['id'], 'invalid or non-CCW polygon'])
        if any(a == b for a, b in zip(vertices, vertices[1:] + vertices[:1])):
            errors.append([path.name, piece['id'], 'adjacent duplicate vertices'])
        hull_area = poly.convex_hull.area
        hull_fill.append(poly.area / hull_area)
        nonconvex += hull_area - poly.area > 1e-6
        center = poly.centroid
        diameters.append(2 * max(math.hypot(x-center.x, y-center.y) for x, y in vertices))
        area += q * poly.area
    rows.append({'file': path.name, 'types': len(obj['pieces']), 'pieces_per_set': nitems,
                 'area_per_set_mm2': area, 'area_upper_bound_sets': math.floor(obj['L'] * obj['W'] / area)})

def describe(values):
    return {str(q): float(np.percentile(values, q)) for q in [0, 25, 50, 75, 100]}

summary = {
    'files': len(files),
    'expected_names_complete': [p.name for p in files] == [f'set_{i:06d}.json' for i in range(1000)],
    'manifest_sha256': manifest.hexdigest(),
    'total_size_bytes': sum(p.stat().st_size for p in files),
    'unique_file_contents': len(all_hashes),
    'total_piece_types': sum(r['types'] for r in rows),
    'total_piece_instances_across_one_set_per_file': sum(r['pieces_per_set'] for r in rows),
    'piece_type_count_percentiles': describe([r['types'] for r in rows]),
    'pieces_per_set_percentiles': describe([r['pieces_per_set'] for r in rows]),
    'polygon_vertex_count_percentiles': describe(vertex_counts),
    'quantity_percentiles': describe(quantities),
    'area_per_set_mm2_percentiles': describe([r['area_per_set_mm2'] for r in rows]),
    'area_only_upper_bound_sets_percentiles': describe([r['area_upper_bound_sets'] for r in rows]),
    'polygon_hull_fill_ratio_percentiles': describe(hull_fill),
    'diameter_about_area_centroid_mm_percentiles': describe(diameters),
    'circles': circles, 'clockwise_polygons': clockwise,
    'nonconvex_polygons': nonconvex, 'max_decimal_digits_observed': max_decimal_digits,
    'validation_errors': errors,
    'limits_of_audit': 'Input validation and descriptive statistics only; no packing solver, official checker, hidden tests, or solution-quality benchmark was run.'
}
(ROOT / 'dataset_audit.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
(ROOT / 'dataset_per_file.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False, indent=2))
