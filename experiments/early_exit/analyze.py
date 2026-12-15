"""Audit retained BTC1000 rows; refuse counterfactual claims without event metrics.

No solver/input/checker imports. Reads only the already-published result metadata.
"""
import argparse,collections,hashlib,json,statistics
from pathlib import Path

def analyze(root):
    paths=[root/'results/i1_btc/BTC790_FIX_ROWS.jsonl',root/'results/i1_btc/BTC210_ROWS.jsonl']
    rows=[json.loads(line) for path in paths for line in path.read_text(encoding='utf8').splitlines()]
    selected=[r for r in rows if r['method']=='parity_i1']
    assert len(selected)==1000 and len({r['case_id'] for r in selected})==1000
    # A final stage name does not encode whether its kit count exceeded round1.
    fields=['n_after_c2_round1','round1_n_plus_1_excess_fraction','n_final_achieved_at_s']
    presence={field:sum(field in row for row in selected) for field in fields}
    timings=collections.Counter(key for row in selected for key in (row.get('timings') or {}))
    stages=collections.Counter(r.get('source_stage') for r in selected)
    result=dict(status='BLOCKED_MISSING_RETAINED_METRICS',solver_runs=0,
        cases=1000,total_final_kits=sum(r['n'] for r in selected),
        wall_mean_seconds=statistics.mean(r['wall_seconds'] for r in selected),
        source_sha256={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        field_presence=presence,available_timing_keys=dict(timings),final_source_stages=dict(stages),
        n_after_round1_known=False,round1_excess_known=False,final_kit_achievement_time_known=False,
        baseline_vs_final_counts_reconstructed=False,
        bins=[dict(excess=label,cases=None,cases_improved=None,extra_kits=None) for label in ['<=0.5%','0.5-1%','1-2%','>2%']],
        counterfactuals=[dict(threshold_fraction=x,lost_kits=None,wall_mean_seconds=None,finished_under65=None) for x in [.005,.01,.015,.02]],
        recommended_X=None,
        reason='Work directories containing process.log and output.metrics.json were removed after each case; workflow uploaded only flattened btc_*.jsonl. Final n/source/timings cannot recover round1 counterfactuals.',
        locked_input_read=False,locked_result_metadata='Existing aggregate-result rows only; no per-case locked diagnostics written')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--out',type=Path);a=p.parse_args()
    result=analyze(a.root)
    if a.out:a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'],cases=result['cases'],total_final_kits=result['total_final_kits'],field_presence=result['field_presence'],recommended_X=None,solver_runs=0)))
