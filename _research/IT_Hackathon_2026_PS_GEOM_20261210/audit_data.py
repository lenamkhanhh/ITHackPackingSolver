"""Audit immutable train inputs and exact translated/quarter-turn shape families."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import destroy

ROOT=Path(__file__).resolve().parent

def digest(value):
    return hashlib.sha256(json.dumps(value,separators=(',',':'),sort_keys=True).encode()).hexdigest()

def shape_key(piece):
    if 'radius' in piece:return digest(['circle',round(piece['radius']*1000000)])
    points=[(round(x*1000000),round(y*1000000)) for x,y in piece['vertices']]
    if points[0]==points[-1]:points.pop()
    variants=[]
    for _ in range(4):
        mx=min(x for x,y in points);my=min(y for x,y in points)
        normalized=[(x-mx,y-my) for x,y in points];first=min(normalized)
        variants.append(min(tuple(normalized[i:]+normalized[:i]) for i,p in enumerate(normalized) if p==first))
        points=[(-y,x) for x,y in points]
    return digest(['polygon',min(variants)])
def kit_keys(data):
    demand=Counter()
    for piece in data['pieces']:demand[shape_key(piece)]+=piece['quantity']
    return digest([data['L'],data['W'],sorted(demand.items())]),digest(sorted(demand))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT)
    args=parser.parse_args();dest=args.output;dest.mkdir(parents=True,exist_ok=True)
    if (dest/'DATA_PLAN.json').exists():raise FileExistsError('Cohort already frozen')
    source=ROOT.parent/'IT_Hackathon_2026_20261205/sources/ITHackathon/train'
    old={c['id'] for c in json.loads((ROOT.parent/'IT_Hackathon_2026_PS_DEEP_20261210/dataset_plan.json').read_text())['cases']}
    from checker import parse_instance,load_json_text
    records=[];errors=[]
    for path in sorted(source.glob('*.json')):
        try:
            data=load_json_text(path.read_text());instance=parse_instance(data);kit,family=kit_keys(data)
            records.append(dict(id=path.stem,file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),kit_key=kit,family_key=family,
                kit_area=instance.kit_area,types=len(data['pieces']),pieces=sum(p['quantity'] for p in data['pieces']),
                circles=sum('radius' in p for p in data['pieces']),vertices=[len(p['vertices']) for p in data['pieces'] if 'vertices' in p]))
        except Exception as exc:errors.append(dict(file=path.name,error=str(exc)))
    if errors or len(records)!=1000:raise ValueError(dict(valid=len(records),errors=errors))
    groups={k:defaultdict(list) for k in ['sha256','kit_key','family_key']}
    for r in records:
        for key in groups:groups[key][r[key]].append(r['id'])
    old_families={r['family_key'] for r in records if r['id'] in old}
    candidates=[r for r in records if r['id'] not in old and r['family_key'] not in old_families]
    family_unseen=len({r['family_key'] for r in candidates})>=8
    if not family_unseen:candidates=[r for r in records if r['id'] not in old]
    candidates.sort(key=lambda r:(r['kit_area'],r['id']));selected=[];used=set()
    for phase in ['development','confirmation']:
        for quartile in range(4):
            bucket=candidates[len(candidates)*quartile//4:len(candidates)*(quartile+1)//4]
            eligible=[r for r in bucket if r['id'] not in {s['id'] for s in selected} and (not family_unseen or r['family_key'] not in used)]
            if not eligible:raise ValueError('Insufficient family-disjoint candidates in stratum')
            r=min(eligible,key=lambda r:digest(['cohort-v1',phase,r['id']])).copy()
            r.update(phase=phase,stratum=quartile,path='inputs/'+r['file']);(dest/'inputs').mkdir(exist_ok=True)
            (dest/r['path']).write_bytes((source/r['file']).read_bytes());selected.append(r);used.add(r['family_key'])
    report=dict(status='PASS',files=len(records),invalid=errors,unique_raw=len(groups['sha256']),unique_kits=len(groups['kit_key']),
        unique_families=len(groups['family_key']),duplicate_groups={k:[v for v in g.values() if len(v)>1] for k,g in groups.items()},
        circles=sum(r['circles'] for r in records),vertex_range=[min(min(r['vertices']) for r in records),max(max(r['vertices']) for r in records)],
        selected_family_unseen_vs_historical_and_disjoint=family_unseen,
        limitations=['Fingerprint detects translation and proper quarter-turns at 1e-6 mm quantization only; arbitrary rotation and near duplicates are not detected.',
            'No optimum labels, circles, or polygons above observed maximum; not proof of hidden-test coverage.'],records=records)
    plan=dict(version=1,cases=selected,excluded_historical_ids=sorted(old),
        selection='Four kit-area strata; deterministic SHA ordering independent of performance; original bytes unchanged.',
        family_unseen_vs_historical_and_disjoint=family_unseen,
        tiers={'20':dict(phase='development',methods=['current','warm','random','geometry'],seeds=[42]),
               '60':dict(phase='development',methods=['current','random','geometry'],seeds=[42]),
               '120':dict(phase='confirmation',methods=['current','random','geometry'],seeds=[42,314159])},
        gate='Advance after complete tier with every output accepted; fixed candidates including negative results; no performance-based retuning.',
        planned_runs=52,aggregate_budget_seconds=3920)
    (dest/'DATA_AUDIT.json').write_text(json.dumps(report,indent=2));(dest/'DATA_PLAN.json').write_text(json.dumps(plan,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ('records','duplicate_groups')}),flush=True)

if __name__=='__main__':main()
