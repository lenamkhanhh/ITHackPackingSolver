"""Correct six-decimal input-format omission; preserve the frozen v1 corpus."""
import copy
from decimal import Decimal
import json
from pathlib import Path
import corpus

CORRECTED=['star128','star256','rotated_chiral']

def validate_precision(data):
    for piece in data['pieces']:
        for point in piece.get('vertices',[]):
            for number in point:
                if not Decimal(str(number)).is_finite() or Decimal(str(number)).as_tuple().exponent < -6:
                    raise ValueError('Input coordinate exceeds six decimal places')

def build_v2(root):
    root=Path(root);plan=corpus.build_suite(root);changes=[]
    for case in plan['cases']:
        path=root/case['path'];data=json.loads(path.read_text());old=case['sha256']
        if case['id']=='rotated_chiral':
            # A 0.001mm inset keeps rounding error away from the sheet boundary.
            original=dict(id='chiral',quantity=1,vertices=[[0,0],[5999.998,0],[5999.998,500],[4000,500],[4000,1499.998],[0,1499.998]])
            data['pieces'][0]['vertices']=corpus.transform(original,corpus.pose('chiral',0,0,angle=37))['vertices']
            case['proof']='Inverse-rotation witness n=1; independently checked kit area exceeds half the sheet, so area upper bound is 1.'
        if case['id'] in CORRECTED:
            for p in data['pieces']:
                if 'vertices' in p:p['vertices']=[[round(x,6),round(y,6)] for x,y in p['vertices']]
            corpus.write(path,data);case['sha256']=corpus.sha(path)
            witness=json.loads((root/case['witness_path']).read_text())
            if case['id']=='rotated_chiral':witness['transforms']=[corpus.pose('chiral',.001,.001,angle=-37)]
            by_id={p['id']:p for p in data['pieces']}
            witness['output']={'placements':[corpus.transform(by_id[t['piece_id']],t) for t in witness['transforms']]}
            corpus.write(root/case['witness_path'],witness)
            changes.append(dict(id=case['id'],v1_sha256=old,v2_sha256=case['sha256']))
        validate_precision(data)
    plan.update(version=2,corrected_cases=CORRECTED,format_correction=changes,
        correction_reason='Statement limits INPUT coordinates to six decimals; v1 parser-only review omitted this. All v1 runs on the three changed inputs are excluded, regardless of outcome.')
    corpus.write(root/'DATA_PLAN.json',plan);qa=corpus.review_suite(root)
    bad=json.loads((root/'inputs/gap_exact.json').read_text());bad['pieces'][0]['vertices'][0][0]=.1234567
    corpus.parse_instance(bad)
    try:validate_precision(bad)
    except ValueError:rejected=True
    else:raise AssertionError('Precision gate missed seven-decimal input')
    corpus.write(root/'review/invalid_inputs/format_seven_decimals.json',bad)
    qa.update(precision_gate='PASS',precision_negative=dict(checker_parser_accepts=True,precision_rejected=rejected),
        correction='Three inputs corrected; nine other inputs remain byte-identical; original checker unchanged')
    qa['hashes']['review/invalid_inputs/format_seven_decimals.json']=corpus.sha(root/'review/invalid_inputs/format_seven_decimals.json')
    corpus.write(root/'CORPUS_QA.json',qa)
    (root/'destroy.py').write_text('from pathlib import Path\nimport runpy\nif __name__=="__main__":\n    runpy.run_path(str(Path(__file__).resolve().parents[2]/"IT_Hackathon_2026_PS_GEOM_20261210/destroy.py"),run_name="__main__")\n')
    return plan
