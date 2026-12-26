import json, sys, functools
case, grp1, grp2, sets_s = sys.argv[1], sys.argv[2].split(','), sys.argv[3].split(','), sys.argv[4].split(',')
r = json.load(open(f'pairs_{case}.json'))
tab = {}
for x in r:
    a = tuple(x['a']); b = tuple(x['b']); info = x['info']
    L = info[2][3] * 4.0 / info[2][2]
    tab[(a, b)] = (x['dens'], L); tab[(b, a)] = (x['dens'], L)
def solve(ids, sets):
    items = [(s, i) for s in sets for i in ids]
    n = len(items)
    @functools.lru_cache(None)
    def f(mask):
        if mask == (1 << n) - 1:
            return 0.0, ()
        i = next(k for k in range(n) if not mask >> k & 1)
        best = (1e18, ())
        for j in range(i + 1, n):
            if mask >> j & 1: continue
            L = tab[(items[i], items[j])][1]
            sub = f(mask | 1 << i | 1 << j)
            if L + sub[0] < best[0]: best = (L + sub[0], ((items[i], items[j], L),) + sub[1])
        return best
    return f(0)
tot = 0
for ids in (grp1, grp2):
    L, pairs = solve(ids, sets_s)
    tot += L
    print(ids, 'matched length %.0f' % L, 'n pairs', len(pairs))
    # same-size baseline: pair each item with its own size partner (id order)
    base = 0
    for s in sets_s:
        base += tab[((s, ids[0]), (s, ids[1]))][1] if len(ids) == 2 else 0
    print('  same-size pair (id0,id1) length', base)
print('total bigs length', tot)

