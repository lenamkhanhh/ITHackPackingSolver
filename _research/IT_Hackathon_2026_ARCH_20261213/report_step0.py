"""Offline analysis of sealed G-only blocks. Run statistical analysis on Kaggle.

Does not modify solver, checker, source freeze or any timed output.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import numpy as np
import bench
from orchestrate import verify_block

def load_blocks(root, phase):
    specs={job['job_id']:job for job in bench.jobs(phase)}
    expected=set(specs)
    found={}
    for path in Path(root).rglob('row.json'):
        doc=json.loads(path.read_text())
        if doc.get('job_id') not in expected or 'rows' not in doc:
            continue
        verify_block(path.parent,doc)
        spec=specs[doc['job_id']]
        if any(doc[key]!=spec[key] for key in ('case_id','phase','seed','repeat','profiles')):
            raise ValueError('Declared schedule drift: '+doc['job_id'])
        manifest=json.loads((path.parent/'block_manifest.json').read_text())
        actual={p.relative_to(path.parent).as_posix() for p in path.parent.rglob('*') if p.is_file()}
        if actual != set(manifest)|{'block_manifest.json','row.json'}:
            raise ValueError('Unmanifested block artifacts: '+doc['job_id'])
        for row in doc['rows']:
            child=path.parent/row['method']/'row.json'
            if not child.exists() or json.loads(child.read_text()) != row:
                raise ValueError('Parent/child scored-row disagreement: '+doc['job_id'])
        if doc['job_id'] in found:
            old=found[doc['job_id']][1]
            if old['block_manifest_sha256'] != doc['block_manifest_sha256']:
                raise ValueError('Conflicting sealed results: '+doc['job_id'])
        found[doc['job_id']]=(path.parent,doc)
    if set(found)!=expected:
        raise ValueError('Incomplete phase: '+str(sorted(expected-set(found))))
    return found

def analyze(root, phase):
    if not Path('/kaggle/working').is_dir():
        raise RuntimeError('Statistical analysis is Kaggle-only')
    blocks=load_blocks(root,phase)
    by_method=defaultdict(list)
    margins=defaultdict(list)
    missing_margin=defaultdict(int)
    for folder,block in blocks.values():
        for row in block['rows']:
            by_method[row['method']].append(row)
            metrics=folder/row['method']/'output.metrics.json'
            if metrics.exists():
                meta=json.loads(metrics.read_text())
                if 'margin' in meta:margins[row['method']].append(meta['margin'])
                else:missing_margin[row['method']]+=1
            else:missing_margin[row['method']]+=1
    summary={}
    for method,rows in by_method.items():
        summary[method]=dict(runs=len(rows),sum_WA=sum(r['WA'] for r in rows),sum_kits=sum(r['n'] for r in rows),
            execution_failures=sum(r['execution_status']!='OK' for r in rows),
            rejected=sum(not r['accepted'] for r in rows),max_wall_seconds=max(r['wall_seconds'] for r in rows),
            margin_failures=sum(not m['margin_ok'] for m in margins[method]),
            missing_margin=missing_margin[method],
            minimum_gap_lower_bound_mm=min((m['minimum_gap_lower_bound_mm'] for m in margins[method]
                  if m['minimum_gap_lower_bound_mm'] is not None),default=None))
    cases=sorted({r['case_id'] for r in by_method['reference105']})
    arrays={}
    for method,rows in by_method.items():
        arrays[method]=np.array([np.mean([r['WA'] for r in rows if r['case_id']==case]) for case in cases])
    rng=np.random.default_rng(20261213)
    indices=rng.integers(0,len(cases),size=(10000,len(cases)))
    comparisons={}
    ref=arrays['reference105']
    for method,values in arrays.items():
        if method=='reference105':continue
        ratios=values[indices].sum(axis=1)/ref[indices].sum(axis=1)-1
        comparisons[method]=dict(relative_sum_WA_change=float(values.sum()/ref.sum()-1),
            case_cluster_bootstrap_95CI=[float(x) for x in np.quantile(ratios,[.025,.975])],
            case_WTL=[int((values<ref).sum()),int((values==ref).sum()),int((values>ref).sum())])
    passing=[]
    if phase=='main':
        for method in ['gap101','gap1005','gap102']:
            stats=summary[method]
            if (comparisons[method]['relative_sum_WA_change']<=.003 and stats['rejected']==0
                and stats['margin_failures']==0 and stats['missing_margin']==0):
                passing.append(method)
    noise={}
    if phase=='pilot':
        for method,rows in by_method.items():
            noise[method]=dict(cases_with_different_repeat_kits=sum(
                len({r['n'] for r in rows if r['case_id']==case})>1 for case in cases),
                max_repeat_WA_range=max(max(r['WA'] for r in rows if r['case_id']==case)-
                    min(r['WA'] for r in rows if r['case_id']==case) for case in cases))
    return dict(phase=phase,blocks=len(blocks),runs=sum(len(r) for r in by_method.values()),
        summary=summary,comparisons_to_reference105=comparisons,repeat_noise=noise,
        internal_gap_gate_passing=passing,preferred_internal_candidate=passing[0] if passing else None,
        website_gate='PENDING_SEPARATE_DIAGNOSTIC',default_promoted=False,
        analysis_source_sha256=bench.sha(Path(__file__)),
        bootstrap=dict(seed=20261213,resamples=10000,unit='case; average repeats within case'))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True)
    p.add_argument('--phase',choices=['pilot','main'],required=True)
    p.add_argument('--output',required=True)
    a=p.parse_args()
    result=analyze(a.root,a.phase)
    bench.write(a.output,result)
    print(json.dumps(result,indent=2))
