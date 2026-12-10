"""Independent synthetic stress corpus and pre-benchmark witness review."""
import argparse
from collections import Counter,defaultdict
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
from shapely.geometry import Polygon,Point

ROOT=Path(__file__).resolve().parent
JUDGE=ROOT.parent/'IT_Hackathon_2026_CHECKER_20261210'
sys.path.insert(0,str(JUDGE))
from checker import check,parse_instance,InputError
CHECKER_SHA='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,indent=2,allow_nan=False))
def area(vertices):
    return math.fsum(x*vertices[(i+1)%len(vertices)][1]-y*vertices[(i+1)%len(vertices)][0] for i,(x,y) in enumerate(vertices))/2
def validate_input(data):
    assert data['L']==6000 and data['W']==1500
    pieces=data['pieces'];assert 1<=len(pieces)<=30 and len({p['id'] for p in pieces})==len(pieces)
    assert all(isinstance(p['id'],str) and p['id'] and type(p['quantity']) is int and p['quantity']>0 for p in pieces)
    assert sum(p['quantity'] for p in pieces)<=40
    for p in pieces:
        assert ('radius' in p)!=('vertices' in p)
        if 'radius' in p:assert type(p['radius']) is int and p['radius']>=1
        else:
            v=p['vertices'];assert 3<=len(v)<=256 and all(len(q)==2 and all(math.isfinite(z) for z in q) for q in v)
            assert all(v[i]!=v[(i+1)%len(v)] for i in range(len(v)))
            assert area(v)>0 and Polygon(v).is_valid

def transform(piece,t):
    if 'radius' in piece:return dict(set_id=t['set_id'],piece_id=t['piece_id'],center=[t['x'],t['y']])
    c=math.cos(math.radians(t['angle']));s=math.sin(math.radians(t['angle']))
    return dict(set_id=t['set_id'],piece_id=t['piece_id'],vertices=[[c*x-s*y+t['x'],s*x+c*y+t['y']] for x,y in piece['vertices']])

def review_witness(data,output,transforms):
    """No checker calls: known transforms, shoelace orientation and exhaustive distances."""
    errors=[];objects=[];counts=defaultdict(Counter);pieces={p['id']:p for p in data['pieces']}
    if len(output['placements'])!=len(transforms):return dict(valid=False,errors=['transform count'])
    for q,t in zip(output['placements'],transforms):
        p=pieces[t['piece_id']];expected=transform(p,t);key='center' if 'radius' in p else 'vertices'
        if q.get('set_id')!=t['set_id'] or q.get('piece_id')!=t['piece_id'] or q.get(key)!=expected[key]:errors.append('transform mismatch')
        if 'radius' in p:
            g=Point(q['center']);r=p['radius'];x,y=q['center'];bounds=(x-r,y-r,x+r,y+r)
        else:
            g=Polygon(q['vertices']);r=0;bounds=g.bounds
            if not g.is_valid or area(q['vertices'])<=0:errors.append('polygon')
        if min(bounds[:2]) < -1e-7 or bounds[2]>data['L']+1e-7 or bounds[3]>data['W']+1e-7:errors.append('boundary')
        counts[q['set_id']][q['piece_id']]+=1;objects.append((g,r))
    demand=Counter({p['id']:p['quantity'] for p in data['pieces']})
    if any(c!=demand for c in counts.values()):errors.append('kit')
    minimum=None
    for i,(g,r) in enumerate(objects):
        for h,s in objects[i+1:]:
            distance=g.distance(h)-r-s
            minimum=distance if minimum is None else min(minimum,distance)
            if distance<1-1e-7:errors.append('gap')
    return dict(valid=not errors,errors=errors,minimum_gap_mm=minimum,kits=len(counts))

def rect(pid,w,h,q=1):return dict(id=pid,quantity=q,vertices=[[0,0],[w,0],[w,h],[0,h]])
def radial(pid,n,rx,ry):
    return dict(id=pid,quantity=1,vertices=[[(1 if i%2==0 else .84)*rx*math.cos(2*math.pi*i/n),(1 if i%2==0 else .84)*ry*math.sin(2*math.pi*i/n)] for i in range(n)])
def pose(pid,x,y,sid=0,angle=0):return dict(piece_id=pid,set_id=sid,x=x,y=y,angle=angle)
def shelf(pieces,kits=1):
    result=[];x=0.;y=0.;height=0.
    for sid in range(kits):
        for p in pieces:
            for _ in range(p['quantity']):
                if 'radius' in p:lo_x=lo_y=-p['radius'];w=h=2*p['radius']
                else:
                    lo_x,lo_y,hi_x,hi_y=Polygon(p['vertices']).bounds;w=hi_x-lo_x;h=hi_y-lo_y
                if x+w>6000:x=0;y+=height+2;height=0
                if y+h>1500:raise ValueError('Witness shelf overflow')
                result.append(pose(p['id'],x-lo_x,y-lo_y,sid));x+=w+2;height=max(height,h)
    return result

def build_suite(destination):
    root=Path(destination);root.mkdir(parents=True,exist_ok=True)
    if (root/'DATA_PLAN.json').exists():raise FileExistsError('Frozen corpus exists')
    cases=[]
    def add(cid,pieces,poses,optimal,proof,kind):
        data=dict(L=6000,W=1500,pieces=pieces);by_id={p['id']:p for p in pieces}
        output=dict(placements=[transform(by_id[t['piece_id']],t) for t in poses])
        ip='inputs/'+cid+'.json';wp='review/witnesses/'+cid+'.json'
        write(root/ip,data);write(root/wp,dict(output=output,transforms=poses))
        cases.append(dict(id=cid,path=ip,sha256=sha(root/ip),witness_path=wp,witness_n=len({t['set_id'] for t in poses}),optimal_n=optimal,proof=proof,kind=kind))
    add('gap_exact',[rect('r',2999.5,1500,2)],[pose('r',0,0),pose('r',3000.5,0)],1,'Constructed n=1; kit area 8998500 gives area upper bound 1.','analytic_area')
    add('gap_impossible',[rect('r',3000,1500,2)],[],0,'Two full-height half-sheet rectangles leave no room for a positive gap; no other orientation fits height.','analytic_gap')
    add('circle_boundary',[dict(id='c',quantity=1,radius=750)],[pose('c',750+1501*i,750,i) for i in range(3)],3,'Centers have y=750; 4 need x-span 4503 > available 4500.','analytic_row')
    add('circle_oversize',[dict(id='c',quantity=1,radius=751)],[],0,'Diameter 1502 exceeds sheet width 1500 at every rotation.','analytic_width')
    p=[dict(id='c',quantity=2,radius=200),dict(id='l',quantity=1,vertices=[[0,0],[650,0],[650,180],[220,180],[220,450],[0,450]])]
    add('mixed_curves',p,shelf(p,2),None,'Two constructed complete kits; optimum unknown.','mixed')
    for n,rx,ry in [(128,440,300),(256,350,240)]:
        p=[radial('star',n,rx,ry)];add('star'+str(n),p,shelf(p,2),None,'Two rigid-transform witnesses; optimum unknown.','high_vertices')
    p=[dict(id='l',quantity=1,vertices=[[0,0],[800,0],[800,200],[250,200],[250,700],[0,700]]),dict(id='u',quantity=1,vertices=[[0,0],[500,0],[500,600],[350,600],[350,150],[150,150],[150,600],[0,600]])]
    add('concave',p,shelf(p,1),None,'One complete kit with concavities; optimum unknown.','concave')
    original=dict(id='chiral',quantity=1,vertices=[[0,0],[6000,0],[6000,500],[4000,500],[4000,1500],[0,1500]])
    rotated=transform(original,pose('chiral',0,0,angle=37))['vertices']
    add('rotated_chiral',[dict(id='chiral',quantity=1,vertices=rotated)],[pose('chiral',0,0,angle=-37)],1,'Inverse rotation gives witness n=1; area 7000000 gives area upper bound 1.','analytic_area')
    p=[rect('needle',2950,12,2),rect('strip',1500,30)]
    add('needles',p,shelf(p,2),None,'Two complete kits; narrow shapes; optimum unknown.','slender')
    p=[rect('large',850,800),rect('small',50,50,39)]
    add('demand_skew',p,shelf(p,1),None,'One constructed kit with 1 large and 39 small pieces; optimum unknown.','demand')
    p=[rect('p'+str(i),180+3*i,100+2*i,2 if i<10 else 1) for i in range(30)]
    add('max30_40',p,shelf(p,1),None,'One constructed kit at both type and demand limits; optimum unknown.','limits')
    plan=dict(version=1,origin='synthetic stress only; no original train edits',cases=cases,methods=['current','geometry'],seeds=[42,314159],budget_seconds=120,planned_runs=48,
              selection='Predeclared families, no performance selection; five analytic proofs and seven unknown-optimum witness cases')
    write(root/'DATA_PLAN.json',plan);return plan

def verify_proof(case,data):
    p=data['pieces'][0];kind=case['kind']
    if kind=='analytic_area':assert len(data['pieces'])==1 and math.floor(9000000/(area(p['vertices'])*p['quantity']))==1 and case['witness_n']==case['optimal_n']==1
    elif kind=='analytic_gap':assert p==rect('r',3000,1500,2) and case['optimal_n']==0
    elif kind=='analytic_row':assert p['radius']==750 and p['quantity']==1 and math.floor((6000-1500)/1501)+1==case['optimal_n']==3
    elif kind=='analytic_width':assert 2*p['radius']>1500 and p['quantity']==1 and case['optimal_n']==0
    else:assert case['optimal_n'] is None

def review_suite(root):
    root=Path(root);plan=json.loads((root/'DATA_PLAN.json').read_text());records=[];loaded={}
    if sha(JUDGE/'checker.py')!=CHECKER_SHA:raise ValueError('Checker drift')
    for case in plan['cases']:
        assert sha(root/case['path'])==case['sha256'],'Input changed before review'
        data=json.loads((root/case['path']).read_text());w=json.loads((root/case['witness_path']).read_text());validate_input(data);instance=parse_instance(data)
        assert math.isclose(instance.kit_area,math.fsum((math.pi*p['radius']**2 if 'radius' in p else area(p['vertices']))*p['quantity'] for p in data['pieces']),abs_tol=1e-6)
        independent=review_witness(data,w['output'],w['transforms']);assert independent['valid'],(case['id'],independent)
        indexed=check(data,w['output']);full=check(data,w['output'],exhaustive=True)
        assert indexed['valid'] and full['valid'] and indexed['n']==full['n']==case['witness_n']
        empty=check(data,dict(placements=[]));assert empty['valid'] and empty['n']==0
        verify_proof(case,data);records.append(dict(id=case['id'],valid=True,n=indexed['n'],independent=independent,optimal_n=case['optimal_n']))
        loaded[case['id']]=(data,w['output'])
    negatives=[]
    def bad(name,cid,code,edit):
        data,original=loaded[cid];out=copy.deepcopy(original);edit(out)
        indexed=check(data,out);full=check(data,out,exhaustive=True)
        codes={e['code'] for e in indexed['errors']};full_codes={e['code'] for e in full['errors']}
        assert not indexed['valid'] and not full['valid'] and code in codes and codes==full_codes,(name,indexed,full)
        path='review/invalid_outputs/'+name+'.json';write(root/path,dict(input_id=cid,expected_error=code,output=out));negatives.append(dict(id=name,expected_error=code,observed=sorted(codes)))
    def shift(out,index,dx,dy):
        q=out['placements'][index]
        if 'center' in q:q['center']=[q['center'][0]+dx,q['center'][1]+dy]
        else:q['vertices']=[[x+dx,y+dy] for x,y in q['vertices']]
    bad('gap_099','gap_exact','GAP',lambda o:shift(o,1,-.01,0))
    bad('outside_polygon','gap_exact','BOUNDARY',lambda o:shift(o,0,-.01,0))
    bad('overlap','gap_exact','GAP',lambda o:o['placements'][1].update(vertices=copy.deepcopy(o['placements'][0]['vertices'])))
    bad('outside_circle','circle_boundary','BOUNDARY',lambda o:shift(o,0,-.01,0))
    bad('circle_gap','circle_boundary','GAP',lambda o:shift(o,1,-.01,0))
    bad('circle_wrong_field','circle_boundary','SCHEMA',lambda o:o['placements'][0].update(vertices=[[0,0],[1,0],[0,1]]))
    bad('missing_piece','max30_40','KIT',lambda o:o['placements'].pop())
    bad('extra_piece','circle_boundary','KIT',lambda o:o['placements'].append(copy.deepcopy(o['placements'][0])))
    bad('missing_vertex','rotated_chiral','SCHEMA',lambda o:o['placements'][0]['vertices'].pop())
    bad('mirror','rotated_chiral','RIGID',lambda o:o['placements'][0].update(vertices=[[6000-x,y] for x,y in o['placements'][0]['vertices']]))
    bad('scale','rotated_chiral','RIGID',lambda o:o['placements'][0].update(vertices=[[.99*x,.99*y] for x,y in o['placements'][0]['vertices']]))
    bad('wrong_id','gap_exact','SCHEMA',lambda o:o['placements'][0].update(piece_id='unknown'))
    bad('bad_schema','gap_exact','SCHEMA',lambda o:o.update(placements={}))
    malformed=[]
    def bad_input(name,data):
        rejected=False
        try:validate_input(data)
        except (AssertionError,ValueError,KeyError,TypeError):rejected=True
        assert rejected
        try:parse_instance(data)
        except InputError:pass
        else:raise AssertionError(name)
        write(root/('review/invalid_inputs/'+name+'.json'),data);malformed.append(name)
    base=copy.deepcopy(loaded['gap_exact'][0]);base['pieces'][0]['quantity']=0;bad_input('zero_quantity',base)
    base=copy.deepcopy(loaded['gap_exact'][0]);base['pieces'][0]['vertices'].reverse();bad_input('clockwise',base)
    base=copy.deepcopy(loaded['gap_exact'][0]);base['pieces']*=2;bad_input('duplicate_id',base)
    base=copy.deepcopy(loaded['circle_boundary'][0]);base['pieces'][0]['radius']=0;bad_input('zero_radius',base)
    base=copy.deepcopy(loaded['star256'][0]);base['pieces']=[radial('star',257,350,240)];bad_input('257_vertices',base)
    hashes={p.relative_to(root).as_posix():sha(p) for folder in ['inputs','review'] for p in sorted((root/folder).rglob('*.json'))}
    hashes['DATA_PLAN.json']=sha(root/'DATA_PLAN.json')
    qa=dict(status='PASS',valid_witnesses=len(records),invalid_outputs=len(negatives),invalid_inputs=len(malformed),all_pairs_and_index_agree=True,independent_witness_review=True,
        checker_sha256=CHECKER_SHA,review='Internal programmatic review, not BTC or external certification; GEOS shared for geometric distances',witnesses=records,negative_outputs=negatives,negative_inputs=malformed,hashes=hashes)
    write(root/'CORPUS_QA.json',qa);return qa

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('destination',type=Path);a=p.parse_args()
    build_suite(a.destination);qa=review_suite(a.destination);print(json.dumps({k:v for k,v in qa.items() if k not in ['hashes','witnesses','negative_outputs']}))
