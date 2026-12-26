import json,sys,collections as C,statistics as s
R=[json.loads(l) for f in sys.argv[2:] for l in open(f)];base=sys.argv[1]
print(len(R),'runs; not ok',sum(not r['ok'] for r in R),'with errors',sum(bool(r['errors']) for r in R),'max wall',max(r['wall'] for r in R),'eta min',min(r['eta'] for r in R))
for e in {x[:140] for r in R for x in r['errors']}: print('  err',e)
d={(r['case'],r['mode'],r['seed'],r['arm']):r for r in R};arms=sorted({k[3] for k in d}-{base})
def show(n,z):
    if len(z)>1: print('  %-22s n=%d %+.3f +- %.3f wins %d'%(n,len(z),s.fmean(z),s.stdev(z)/len(z)**.5,sum(x>0 for x in z)))
for m in sorted({k[1] for k in d}):
    print('==',m,'base mean %.2f'%s.fmean(r['eta'] for k,r in d.items() if k[1]==m and k[3]==base),'nests',round(s.fmean(r['nests'] or 0 for k,r in d.items() if k[1]==m and k[3]==base),1))
    for a in arms:
        g=C.defaultdict(list)
        for (c,mm,sd,arm),r in d.items():
            if mm==m and arm==a and (c,m,sd,base) in d: g[c].append(r['eta']-d[c,m,sd,base]['eta'])
        if not g: continue
        z=[x for v in g.values() for x in v];print(a,'nests',round(s.fmean(r['nests'] or 0 for k,r in d.items() if k[1]==m and k[3]==a),1));show('ALL',z)
        cm=[s.fmean(v) for v in g.values()];show('by case means',cm)
        for c,v in sorted(g.items()): print('    %-20s %+.2f  %s'%(c,s.fmean(v),' '.join('%+.2f'%x for x in v)))
