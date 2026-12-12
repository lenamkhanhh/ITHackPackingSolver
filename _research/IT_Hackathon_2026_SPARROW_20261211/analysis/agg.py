import pickle, csv, numpy as np
rows = pickle.load(open('waste_fig/rows.pkl','rb'))
feat = {r['case_id']: r for r in csv.DictReader(open('features.csv'))}
print(len(rows), len({r['case'] for r in rows}))
A=9e6
def m(k): return np.mean([r[k] for r in rows])
fr = np.array([r['free'] for r in rows])
print('mean util',m('util'),'min/max',min(r['util'] for r in rows),max(r['util'] for r in rows))
print('empty frac of sheet',fr.mean()/A)
for k in ['left','right','band','interior']:
    v=np.array([r[k] for r in rows]); print(k,'share of empty',(v/fr).mean(),'empty frac of region',v.mean())
print('region areas: left/right',300*1500/A,'band',2*100*5400/A,'interior',(1500-200)*5400/A)
for k in ['left','right','band','interior']:
    reg={'left':300*1500,'right':300*1500,'band':2*100*5400,'interior':1300*5400}[k]
    print(k,'empty density',np.mean([r[k] for r in rows])/reg)
xm=np.array([r['xmax'] for r in rows]); print('xmax min',xm.min(),'<5990:',(xm<5990).sum(),'<5900',(xm<5900).sum())
print('tail_empty mean',m('tail_empty'))
print('xmin',np.mean([r['xmin'] for r in rows]),max(r['xmin'] for r in rows))
for k in ['usable','strict']:
    v=np.array([r[k] for r in rows]); print(k,'share of empty',(v/fr).mean(),'abs mean',v.mean(),'ratio to kit',(v/np.array([r['kit_area'] for r in rows])).mean())
print('maxrect area mean',m('maxrect'),'w',m('maxrect_w'),'h',m('maxrect_h'),'maxrect/kit', np.mean([r['maxrect']/r['kit_area'] for r in rows]))
print('maxedt mean',m('maxedt'),'rmin mean',m('rmin'))
fk=np.array([r['free_over_kit'] for r in rows]); print('free/kit mean',fk.mean(),'median',np.median(fk),'min',fk.min(),'frac>1',(fk>1).mean(),'frac>2',(fk>2).mean())
uk=np.array([r['strict']/r['kit_area'] for r in rows]); print('strict/kit mean',uk.mean(),'frac>1',(uk>1).mean())
print('extra kit pieces passing disc test: mean frac',np.mean([r['extra_fit']/r['extra_tot'] for r in rows]),'full kit all fit',np.mean([r['extra_fit']==r['extra_tot'] for r in rows]))
print('n_comp',m('n_comp'),'n_big',m('n_big'))
print('incomplete sets',sum(r['nfull_extra'] for r in rows))
# per case table
cases=sorted({r['case'] for r in rows})
import statistics as st
tab=[]
for c in cases:
    rr=[r for r in rows if r['case']==c]
    n=np.mean([r['n'] for r in rr]); t=rr[0]['tight']
    f=feat[c]
    tab.append(dict(c=c,n=n,t=t,gap=t-n,gr=(t-n)/t,util=np.mean([r['util'] for r in rr]),fk=np.mean([r['free_over_kit'] for r in rr]),
      types=int(f['types']),ppk=int(f['pieces_per_kit']),conv=float(f['conv_wmean']),convmin=float(f['conv_min']),elong=float(f['elong_max']),elm=float(f['elong_mean']),rect=float(f['rect_wmean']),kitfrac=float(f['kit_area_frac']),ls=float(f['largest_share']),mm=float(f['max_mindim_over_W']),nv=float(f['nv_mean']),strip=int(f['strip_types']),
      xmax=np.mean([r['xmax'] for r in rr]),strict=np.mean([r['strict'] for r in rr])/rr[0]['kit_area']))
print('gap kits mean',np.mean([x['gap'] for x in tab]),'rel',np.mean([x['gr'] for x in tab]),'n total',sum(x['n'] for x in tab),'tight total',sum(x['t'] for x in tab))
print('n==tight cases',sum(x['gap']<0.5 for x in tab))
from scipy.stats import spearmanr
for k in ['types','ppk','conv','convmin','elong','elm','rect','kitfrac','ls','mm','nv','strip']:
    a=[x[k] for x in tab]
    print(k,'spearman gap',round(spearmanr(a,[x['gap'] for x in tab])[0],2),'gaprel',round(spearmanr(a,[x['gr'] for x in tab])[0],2),'util',round(spearmanr(a,[x['util'] for x in tab])[0],2))
print('seed spread n:',np.mean([max(r['n'] for r in rows if r['case']==c)-min(r['n'] for r in rows if r['case']==c) for c in cases]))
print('%-11s n tight gap util  free/kit strict/kit types ppk conv elong'%'case')
for x in sorted(tab,key=lambda x:-x['util']): print(x['c'],round(x['n'],1),x['t'],round(x['gap'],1),round(x['util'],3),round(x['fk'],2),round(x['strict'],2),x['types'],x['ppk'],round(x['conv'],2),round(x['elong'],1))
