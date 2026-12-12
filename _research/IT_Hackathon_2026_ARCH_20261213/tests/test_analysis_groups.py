import math
import pytest

def test_input_groups_weight_edges_by_demand_and_treat_circles_analytically():
    import report_step0 as report
    data={'L':100,'W':10,'pieces':[
        {'id':'r','quantity':2,'vertices':[[0,0],[2,0],[2,2],[0,2]]},
        {'id':'t','quantity':1,'vertices':[[0,0],[2,1],[1,3]]},
        {'id':'c','quantity':3,'radius':.5}]}
    features=report.source_features(data,2)
    assert features['kit_area']==pytest.approx(10.5+.75*math.pi)
    assert features['types']==3 and features['pieces_per_kit']==6
    assert features['axis_fraction']==pytest.approx(8/11)
    assert features['axis_group']=='at_least_half'
    assert features['circle_group']=='contains_circle' and features['area_group']=='2'

def test_group_report_retains_rejected_runs_in_waste_area():
    import report_step0 as report
    features={key:dict(area_group='0',type_group='1_to_3',circle_group='polygons_only',axis_group='zero')
              for key in ['a','b']}
    def row(case,wa,n,accepted=True):
        return dict(case_id=case,WA=wa,n=n,accepted=accepted,wall_seconds=1)
    methods={'reference105':[row('a',10,1),row('b',20,2)],
             'gap101':[row('a',10,1),row('b',100,0,False)]}
    group=report.group_breakdown(methods,features)['area_group']['0']
    assert group['methods']['gap101']['sum_WA']==110
    assert group['methods']['gap101']['rejected']==1
    assert group['methods']['gap101']['relative_WA_to_reference105']==pytest.approx(110/30-1)
