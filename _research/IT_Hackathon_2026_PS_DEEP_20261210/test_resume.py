import pytest
from resume_main import partition

def schedule():
    return [dict(case_id=c,method=m,seed=42) for c in ['a','b','c'] for m in ['reference','research_search']]

def test_keep_completed_pairs_and_repeat_both_sides_of_interrupted_pair():
    s=schedule();retained,superseded,pending=partition(s,s[:3])
    assert retained==s[:2] and superseded==s[2:3] and pending==s[2:]

def test_no_partial_pair_crosses_pause():
    s=schedule();retained,superseded,pending=partition(s,[s[0],s[3]])
    assert retained==[] and len(superseded)==2 and pending==s

def test_all_completed_means_no_rerun():
    s=schedule();assert partition(s,s)==(s,[],[])

@pytest.mark.parametrize('bad',[lambda s:[s[0],s[0]],lambda s:[dict(case_id='alien',method='reference',seed=42)]])
def test_duplicate_or_foreign_checkpoint_rejected(bad):
    with pytest.raises(ValueError):partition(schedule(),bad(schedule()))
