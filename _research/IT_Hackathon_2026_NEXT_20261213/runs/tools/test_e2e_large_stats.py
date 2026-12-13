from analyze_e2e_large import compare


def test_case_paired_WA_does_not_mistake_total_kits_for_area_gain():
    base={'a':dict(n=10,WA=100),'b':dict(n=10,WA=100)}
    next={'a':dict(n=11,WA=90),'b':dict(n=9,WA=110)}
    result=compare(['a','b'],next,base)
    assert result['kit_delta']==0 and result['total_WA_delta']==0 and result['worst_kit_delta']==-1
    assert result['WTL']==[1,0,1] and result['mean_WA_ci95']==[-10,10]


def test_constant_case_gain_has_exact_deterministic_bootstrap_interval():
    ids=[str(i) for i in range(10)]
    base={k:dict(n=10,WA=100) for k in ids};next={k:dict(n=11,WA=90) for k in ids}
    result=compare(ids,next,base)
    assert result['cases']==10 and result['kit_delta']==10 and result['mean_WA_ci95']==[-10,-10]
    assert result==compare(ids,next,base)
