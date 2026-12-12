import pickle, json, sys, numpy as np
from scipy import ndimage as ndi
sys.path.insert(0,'..')
import bounds
rows = pickle.load(open('waste_fig/rows.pkl','rb')); masks=pickle.load(open('waste_fig/masks.pkl','rb'))
H=5.;cell=25.
W='../../IT_Hackathon_2026_PS_WARM_20261210/inputs/'
bins=[0,1000,5000,20000,100000,1e9]; share=np.zeros(5); share_n=0
disc={r:[] for r in (5,10,20,40,80)}
lg=[];ratio=[]
seen={}
for r in rows:
    f,s,mr=masks[(r['case'],r['seed'])]
    lab,nc=ndi.label(f); a=ndi.sum(f,lab,range(1,nc+1))*cell
    h,_=np.histogram(a,bins,weights=a); share+=h/a.sum()
    lg.append(a.max()/r['kit_area'])
    e=ndi.distance_transform_edt(f)*H
    for k in disc: disc[k].append(((e>=k).sum()*cell*0+ (ndi.binary_dilation(e>=k,iterations=int(k/H)).__and__(f)).sum()*cell)/f.sum()/cell)
    if r['case'] not in seen:
        d=json.load(open(W+r['case']+'.json')); kb=bounds.kit_bounds(d); seen[r['case']]=kb['kit_barea']/kb['kit_area']
print('empty area share by component size (mm2) bins',bins); print(share/len(rows))
print('largest component / kit area mean',np.mean(lg),'median',np.median(lg))
print('share of empty area lying within reach of an inscribed disc r>=k:',{k:round(np.mean(v),3) for k,v in disc.items()})
print('buffered kit area / kit area (gap inflation) mean',np.mean(list(seen.values())),max(seen.values()))
