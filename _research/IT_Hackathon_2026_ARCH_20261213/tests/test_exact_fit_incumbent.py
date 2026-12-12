"""Two-polygon regression from the pre-existing reviewed gap_exact stress case."""
import safety

def test_nonperturbable_one_mm_incumbent_is_preserved_without_claiming_extra_margin():
    points=[[0,0],[2999.5,0],[2999.5,1500],[0,1500]]
    data={'L':6000,'W':1500,'pieces':[{'id':'r','quantity':2,'vertices':points}]}
    output={'placements':[{'set_id':0,'piece_id':'r',
            'vertices':[[x+shift,y] for x,y in points]} for shift in [0,3000.5]]}
    before=safety.margin_audit(data,output)
    assert before['checker_valid'] and not before['margin_ok']
    assert before['minimum_gap_lower_bound_mm']==1.
    result,meta=safety.micro_jitter(data,output,42)
    assert result==output and not meta['applied']
    assert safety.check(data,result)['n']==1
