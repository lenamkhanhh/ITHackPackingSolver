from pathlib import Path
ROOT=Path(__file__).resolve().parent/'benchpub'
src=(ROOT/'lib/m_arch/sblocks_budget_v3.py').read_text(encoding='utf8')
src=src.replace('Step 3.1 stability revision: deadline-patched, certified block output.', 'E2E step1: reserve grow time backwards from the global deadline.')
src=src.replace('grow_min_seconds=25','grow_min_seconds=35')
src=src.replace('block_end=min(block_start+plan[\'block_seconds\'],deadline-31)',
    "block_end=min(block_start+plan['block_seconds'],deadline-plan['grow_min_seconds']-plan['slide_seconds']-plan['grow_overhead_seconds'])")
src=src.replace('deadline-30','deadline-38').replace('deadline-28','deadline-38')
old="return best,dict(verdict,source=source,log=log,jitter=jitter,"
new="""grow_seconds=sum(e.get('seconds',0) for e in log['grow'])
    measured=[e for e in log['grow'] if 'excess_before_mm' in e]
    return best,dict(verdict,source=source,log=log,jitter=jitter,
                     grow_seconds=grow_seconds,
                     excess_mm_before=measured[0]['excess_before_mm'] if measured else None,
                     excess_mm_after=measured[-1].get('excess_after_mm') if measured else None,
                     n_plus_1_success=any(e.get('accepted',False) for e in log['grow']),"""
assert old in src;src=src.replace(old,new)
src=src.replace("elapsed=time.perf_counter()-started,log={'grow':[]})", "elapsed=time.perf_counter()-started,log={'grow':[]},grow_seconds=0,excess_mm_before=None,excess_mm_after=None,n_plus_1_success=False)")
(ROOT/'lib/m_arch/e2e_grow35.py').write_text(src,encoding='utf8')
