"""Slab decomposition for the sparrow add-a-kit controller.

1. Slabs: for m in {2..6}, a slab is Ls=(L-(m-1)*gap)/m long and W high (sub-sheet length
   floor(Ls), an int for the checker). Each slab runs the cold + add-a-kit loop of
   sparrow_warm with target width floor(Ls). Every attempt is cropped to its best
   floor(Ls) window and kept as a tile (items normalised to (0, 0), width <= Ls).
2. Screening: every m gets a short slice; the estimate for m is the best tile composition
   using only that m's tiles. The best 1-2 m values then continue their loops.
3. Composition: an unbounded knapsack over all tiles (weight = ceil(w+gap) mm, capacity
   L+gap) fills the sheet, using the leftover length after the main replication too.
   The composed layout must pass the unchanged checker with the expected kit count.
4. Polish (~25% of the budget): the composed layout warm-starts the full sheet
   (strip width = actual extent <= L) and sparrow_warm's add-a-kit loop continues.
The incumbent starts from pipeline.baseline and only checker-valid layouts replace it.
"""
import argparse
import json
import math
from pathlib import Path
import time

import numpy as np

import sparrow_tile as st
import sparrow_warm as sw

core, judge = sw.core, sw.judge
RESERVE = sw.RESERVE
SLAB_GAP = 2.0
SLAB_COUNTS = (2, 3, 4, 5, 6)


def slab_length(L, m, gap=SLAB_GAP):
    return (L-(m-1)*gap)/m


def items_doc(items):
    return dict(solution=dict(layout=dict(placed_items=items)))


def crop_items(data, items):
    """Doc-item version of pipeline.crop_layout: best L-window by complete kits (by bounding box)."""
    if not items:
        return [], 0
    b = []
    for it in items:
        tr = it['transformation']
        v = core.transform(core.shape_polygon(data['pieces'][it['item_id']]), tr['rotation'], tr['translation'])
        b.append([*v.min(axis=0), *v.max(axis=0)])
    b = np.asarray(b)
    width = float(data['L'])
    ids = np.array([it['item_id'] for it in items])
    ok_y = (b[:, 1] >= -core.EPS) & (b[:, 3] <= data['W']+core.EPS)
    best_key, best_mask = (-1, -1), None
    for sx in np.unique(np.concatenate([b[:, 0], b[:, 2]-width])):
        mask = (b[:, 0] >= sx-core.EPS) & (b[:, 2] <= sx+width+core.EPS) & ok_y
        kits = min(int(np.count_nonzero(mask & (ids == i)))//p['quantity'] for i, p in enumerate(data['pieces']))
        key = (kits, int(mask.sum()))
        if key > best_key:
            best_key, best_mask = key, mask
    kits = best_key[0]
    taken, kept = {}, []
    for it, keep in zip(items, best_mask):
        i = it['item_id']
        if keep and taken.get(i, 0) < kits*data['pieces'][i]['quantity']:
            taken[i] = taken.get(i, 0)+1
            kept.append(it)
    return kept, kits


def compose(L, tiles, gap=SLAB_GAP):
    """Unbounded knapsack on 1 mm (rounded up) widths: list of tile indices maximising kits."""
    cap = int(math.floor(L+gap+1e-9))
    weights = [int(math.ceil(t['w']+gap-1e-9)) for t in tiles]
    best = [0]*(cap+1)
    choice = [-1]*(cap+1)
    for c in range(1, cap+1):
        best[c], choice[c] = best[c-1], -1
        for i, (t, w) in enumerate(zip(tiles, weights)):
            if w <= c and best[c-w]+t['kits'] > best[c]:
                best[c], choice[c] = best[c-w]+t['kits'], i
    picked, c = [], cap
    while c > 0:
        if choice[c] < 0:
            c -= 1
        else:
            picked.append(choice[c])
            c -= weights[choice[c]]
    return sorted(picked, key=lambda i: -tiles[i]['kits'])


def layout_tiles(tiles, picked, gap=SLAB_GAP):
    placed, x = [], 0.0
    for i in picked:
        for it in tiles[i]['items']:
            tx, ty = it['transformation']['translation']
            placed.append(dict(item_id=it['item_id'], transformation=dict(
                rotation=it['transformation']['rotation'], translation=[tx+x, ty])))
        x += tiles[i]['w']+gap
    return placed


class Climber:
    """Resumable cold + add-a-kit loop (sparrow_warm.solve) on `data` with target width data['L']."""

    def __init__(self, data, folder, seed, workers, n0, doc=None, floor_n=0, ub=None, tag='full'):
        self.data, self.folder, self.seed, self.workers, self.tag = data, folder, seed, workers, tag
        self.n, self.doc, self.floor_n = n0, doc, floor_n
        self.ub = ub if ub is not None else math.floor(data['L']*data['W']/core.kit_area(data))
        self.done, self.fails, self.index, self.events = False, 0, 0, []

    def step(self, seconds):
        """One CLI attempt; returns the (unnested) result document or None."""
        L = float(self.data['L'])
        if self.n > self.ub:
            self.done = True
            return None
        cold = self.doc is None
        start_doc = sw.instance_doc(self.data, self.n) if cold else sw.append_kit(self.data, self.doc)
        event = dict(index=self.index, mode='cold' if cold else 'warm', target_n=self.n, seconds=int(seconds))
        result, info = sw.run_cli(start_doc, self.folder/f'{self.tag}_{self.index}', seconds,
                                  self.seed+self.index, L, self.workers, 1.0)
        self.index += 1
        event.update(info)
        result = st.unnest(result)
        fitted = False
        if result is None:
            event['error'] = 'no output'
        else:
            width = result['solution']['strip_width']
            verdict = judge(self.data, core.crop_layout(self.data, sw.placements_from_doc(self.data, result)))
            event.update(strip_width=width, validation={k: verdict.get(k) for k in ('valid', 'n')})
            if verdict['valid']:
                self.floor_n = max(self.floor_n, verdict['n'])
            fitted = width <= L+1e-6 and verdict['valid'] and verdict['n'] >= self.n
        if fitted:
            self.doc, self.n, self.fails = result, self.n+1, 0
        elif cold:
            self.n = max(self.floor_n+1, self.n-1)  # cold start too ambitious: retry lower
        else:
            self.fails += 1
            self.done = self.fails >= 2  # warm insertion failed twice from the same layout
        self.events.append(event)
        return result


class Slab:
    def __init__(self, data, m, folder, seed, workers, density, gap=SLAB_GAP):
        self.m, self.Ls = m, slab_length(float(data['L']), m, gap)
        self.sub = dict(data, L=int(math.floor(self.Ls)))
        ub = math.floor(self.sub['L']*data['W']/core.kit_area(data))
        n0 = max(1, min(ub, math.floor(density*self.sub['L']*data['W']/core.kit_area(data))))
        self.climber = Climber(self.sub, folder, seed+1000*m, workers, n0, ub=ub, tag=f'slab{m}')
        self.tiles, self.seconds = [], 0.0

    def run_until(self, until, deadline):
        while not self.climber.done:
            now = time.perf_counter()
            remaining = min(until, deadline)-now
            if remaining < 2:
                break
            result = self.climber.step(math.floor(remaining))
            self.seconds += time.perf_counter()-now
            if result is None:
                continue
            kept, kits = crop_items(self.sub, result['solution']['layout']['placed_items'])
            if kits < 1:
                continue
            items, w, h = st.tile_from_result(self.sub, items_doc(kept))
            if w <= self.Ls+core.EPS and h <= self.sub['W']+core.EPS:
                self.tiles.append(dict(m=self.m, kits=kits, w=w, h=h, items=items))

    def best_kits(self):
        return max((t['kits'] for t in self.tiles), default=0)


def pareto(tiles):
    """Keep, per kit count, the narrowest tile; drop tiles dominated by a narrower tile with more kits."""
    out = []
    for t in sorted(tiles, key=lambda t: (t['w'], -t['kits'])):
        if not out or t['kits'] > out[-1]['kits']:
            out.append(t)
    return out


def build(data, tiles, gap=SLAB_GAP):
    """Compose tiles across the sheet; return (placed items, kits, output, verdict, picked) or None."""
    tiles = pareto(tiles)
    if not tiles:
        return None
    picked = compose(float(data['L']), tiles, gap)
    if not picked:
        return None
    placed = layout_tiles(tiles, picked, gap)
    kits = sum(tiles[i]['kits'] for i in picked)
    out = core.relabel(data, sw.placements_from_doc(data, items_doc(placed)))
    verdict = judge(data, out)
    return dict(placed=placed, kits=kits, output=out, verdict=verdict,
                picked=[dict(m=tiles[i]['m'], kits=tiles[i]['kits'], w=tiles[i]['w']) for i in picked])


def solve(data, budget=120, seed=42, workdir=None, workers=3, density=0.74, screen_seconds=7.0,
          screen_share=0.35, polish_share=0.25, focus_count=2, slab_counts=SLAB_COUNTS):
    start = time.perf_counter()
    deadline = start+budget-RESERVE
    folder = Path(workdir) if workdir else sw.ROOT/'artifacts'/f'slab_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    best, base = core.baseline(data)
    verdict = judge(data, best)
    initial_n, ub = verdict['n'], base['area_upper_bound']
    L, W = float(data['L']), float(data['W'])
    usable = max(0.0, deadline-time.perf_counter())
    polish_start = deadline-polish_share*usable

    tallest = max(st.min_height(p) for p in data['pieces'])  # min extent over rotations, also bounds width
    slabs = [Slab(data, m, folder, seed, workers, density) for m in slab_counts
             if math.floor(slab_length(L, m)) >= tallest and tallest <= W]
    slabs = [s for s in slabs if s.climber.ub >= 1]

    # screening: a short slice per m
    screening = []
    if slabs:
        slice_s = max(2.0, min(screen_seconds, screen_share*usable/len(slabs)))
        for s in slabs:
            s.run_until(time.perf_counter()+slice_s, polish_start)
    for s in slabs:
        est = build(data, [t for t in s.tiles if t['m'] == s.m])
        screening.append(dict(m=s.m, Ls=s.Ls, slab_L=s.sub['L'], seconds=s.seconds, slab_kits=s.best_kits(),
                              tiles=len(s.tiles), replicated_kits=est['verdict']['n'] if est and est['verdict']['valid'] else 0,
                              attempts=list(s.climber.events)))
    ranked = sorted(slabs, key=lambda s: -next(e['replicated_kits'] for e in screening if e['m'] == s.m))
    focus = [s for s in ranked if s.tiles or not any(r.tiles for r in ranked)][:focus_count]

    # focus: most of the remaining pre-polish time on the best 1-2 m values (60/40 split)
    weights = [0.6, 0.4][:len(focus)] if len(focus) > 1 else [1.0]
    focus_start = time.perf_counter()
    span = max(0.0, polish_start-focus_start)
    until = focus_start
    for s, w in zip(focus, weights):
        until += w*span
        s.run_until(until, polish_start)

    # compose all tiles across the full sheet
    tiles = [t for s in slabs for t in s.tiles]
    composed = build(data, tiles)
    chosen = None
    if composed is not None:
        chosen = dict(kits=composed['kits'], picked=composed['picked'],
                      validation={k: composed['verdict'].get(k) for k in ('valid', 'n')})
        v = composed['verdict']
        if v['valid'] and v['n'] > verdict['n']:
            best, verdict = composed['output'], v

    # polish: warm-start the full sheet from the composed layout
    if composed is not None and composed['verdict']['valid'] and composed['verdict']['n'] == composed['kits']:
        doc = st.warm_doc(data, composed['placed'], composed['kits'])
        polish = Climber(data, folder, seed+100, workers, composed['kits']+1, doc=doc,
                         floor_n=composed['kits'], ub=ub, tag='polish')
    else:  # no usable tile: sparrow_warm-style cold start on the full sheet
        n0 = max(verdict['n']+1, min(ub, math.floor(density*L*W/core.kit_area(data))))
        polish = Climber(data, folder, seed+100, workers, n0, floor_n=verdict['n'], ub=ub, tag='full')
    while not polish.done:
        remaining = deadline-time.perf_counter()
        if remaining < 2:
            break
        result = polish.step(math.floor(remaining))
        if result is None:
            continue
        output = core.crop_layout(data, sw.placements_from_doc(data, result))
        candidate = judge(data, output)
        if candidate['valid'] and candidate['n'] > verdict['n']:
            best, verdict = output, candidate
        polish.events[-1].update(incumbent_n=verdict['n'], elapsed=time.perf_counter()-start)

    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='sparrow_slab', seed=seed, slab_gap=SLAB_GAP, baseline_n=initial_n,
                      area_upper_bound=ub, budget_seconds=budget, screening=screening,
                      chosen_m=[s.m for s in focus], slab_kits={str(s.m): s.best_kits() for s in slabs},
                      focus_attempts={str(s.m): s.climber.events[len(next(e['attempts'] for e in screening if e['m'] == s.m)):]
                                      for s in focus},
                      composition=chosen, replicated_kits=composed['verdict']['n'] if composed else 0,
                      polish_attempts=polish.events, elapsed_seconds=time.perf_counter()-start)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--density', type=float, default=0.74)
    p.add_argument('--screen-seconds', type=float, default=7.0)
    p.add_argument('--polish-share', type=float, default=0.25)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work', a.workers, a.density,
                            a.screen_seconds, polish_share=a.polish_share)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items()
                      if k not in ('screening', 'focus_attempts', 'polish_attempts', 'errors')}))


if __name__ == '__main__':
    main()
