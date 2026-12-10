import json
from decimal import Decimal
import pytest
import corpus
import format_v2 as v2

def test_precision_rejects_input_that_unchanged_checker_parser_accepts():
    data=dict(L=6000,W=1500,pieces=[corpus.rect('r',100,100)])
    data['pieces'][0]['vertices'][0][0]=.1234567
    corpus.parse_instance(data)
    with pytest.raises(ValueError):v2.validate_precision(data)

def test_v2_corrects_exactly_three_inputs_and_preserves_other_bytes(tmp_path):
    old=tmp_path/'old';new=tmp_path/'new';original=corpus.build_suite(old);plan=v2.build_v2(new)
    changed=[]
    for a,b in zip(original['cases'],plan['cases']):
        if (old/a['path']).read_bytes()!=(new/b['path']).read_bytes():changed.append(a['id'])
        data=json.loads((new/b['path']).read_text());v2.validate_precision(data)
        assert all(Decimal(str(z)).as_tuple().exponent>=-6 for p in data['pieces'] for xy in p.get('vertices',[]) for z in xy)
    assert set(changed)=={'star128','star256','rotated_chiral'}
    qa=json.loads((new/'CORPUS_QA.json').read_text());assert qa['status']=='PASS' and qa['precision_gate']=='PASS'
    assert qa['valid_witnesses']==12 and qa['precision_negative']['checker_parser_accepts'] and qa['precision_negative']['precision_rejected']
    assert sum(c['optimal_n'] is not None for c in plan['cases'])==5
    with pytest.raises(FileExistsError):v2.build_v2(new)
