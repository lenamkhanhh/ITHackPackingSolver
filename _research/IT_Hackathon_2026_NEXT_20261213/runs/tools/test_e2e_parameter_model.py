import numpy as np
from e2e_parameter_model import fit_effects


def test_case_centering_recovers_known_effects_despite_case_offsets():
    rng=np.random.default_rng(42);truth=np.array([.2,-.4])
    groups=[]
    for i in range(40):
        x=rng.normal(size=(5,2));y=x@truth+i*10
        groups.append((x,y))
    result=fit_effects(groups,2)
    assert np.allclose(result['coefficients'],truth,atol=1e-5)
    assert result['clusters']==40 and result['rows']==200 and result['rank']==2


def test_rank_deficient_design_stays_finite_and_reports_its_rank():
    x=np.array([[0,0],[1,1],[2,2]],float)
    result=fit_effects([(x,np.array([0,1,2])) for _ in range(3)],2)
    assert np.isfinite(result['coefficients']).all() and result['rank']==1
