import json,glob,os,sys,random
rows=[json.loads(l) for l in open('orch/rows.jsonl') if l.strip()]
for f in glob.glob(os.path.join(sys.argv[1],'*','artifacts','main_current','main','shard_*','*','seed_*','rows.json')): rows+=json.load(open(f))
R={}
for r in rows:
    if r['phase']=='main': R[(r['case_id'],r['seed'],r['method'])]=r
def cmp(a,b,seeds):
    ks=[(c,s) for (c,s,m) in R if m==a and s in seeds and (c,s,b) in R]
    if not ks: return
    wa=sum(R[k+(a,)]['WA'] for k in ks); wb=sum(R[k+(b,)]['WA'] for k in ks)
    w=sum(R[k+(b,)]['n']>R[k+(a,)]['n'] for k in ks); l=sum(R[k+(b,)]['n']<R[k+(a,)]['n'] for k in ks)
    cases=sorted({c for c,_ in ks}); rng=random.Random(7); bs=[]
    for _ in range(5000):
        smp=[rng.choice(cases) for _ in cases]; A=sum(R[(c,s,a)]['WA'] for c in smp for (cc,s) in ks if cc==c); B=sum(R[(c,s,b)]['WA'] for c in smp for (cc,s) in ks if cc==c); bs.append(100*(B-A)/A)
    bs.sort()
    print(f'{b} vs {a} seeds{seeds}: pairs {len(ks)} cases {len(cases)} kits {sum(R[k+(a,)]["n"] for k in ks)}->{sum(R[k+(b,)]["n"] for k in ks)} WA {100*(wb-wa)/wa:+.2f}% CI[{bs[124]:+.2f},{bs[4874]:+.2f}] W/T/L {w}/{len(ks)-w-l}/{l} invalid {sum(not R[k+(b,)]["accepted"] for k in ks)} maxwall {max(R[k+(b,)]["wall_seconds"] for k in ks):.1f}')
S=(42,314159,271828)
for s in [(42,),S]:
    cmp('current','current_r90',s); cmp('current','swarm_d74_s1000_r90',s); cmp('current_r90','swarm_d74_s1000_r90',s)
