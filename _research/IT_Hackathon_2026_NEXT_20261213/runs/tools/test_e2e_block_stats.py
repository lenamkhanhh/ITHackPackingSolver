import pytest
from e2e_block_stats import paired_block_stats


def block(k,value,seed=42,kept=True):return dict(k=k,seed=seed,retained=kept,valid=True,margin_ok=True,mm_per_kit=value)


def test_seed_and_size_match_then_case_bootstrap():
    rows=[dict(method=m,case_id=c,source='BTC',block_observations=bs) for m,c,bs in [
        ('old','a',[block(1,100),block(2,100)]),('new','a',[block(1,90),block(2,90),block(3,1)]),
        ('old','b',[block(1,100)]),('new','b',[block(1,100),block(1,1,seed=43)])]]
    result=paired_block_stats(rows,'new','old')
    assert result['overall']['mean_mm_per_kit_delta']==-5
    assert result['overall']['pairs']==3 and result['diagnostics']['new']['unpaired_certified']==2


def test_rejects_duplicates_and_excludes_failed_output():
    rows=[dict(method='old',case_id='a',source='BTC',block_observations=[block(1,100)]),
          dict(method='new',case_id='a',source='BTC',block_observations=[block(1,1,kept=False)])]
    assert paired_block_stats(rows,'new','old')['overall']['cases']==0
    rows[1]['block_observations']=[block(1,100),block(1,100)]
    with pytest.raises(ValueError):paired_block_stats(rows,'new','old')
