"""Measure actual scheduling capacity from completed jobs, never from scores."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import manage_e2e as c


def main():
    plan=json.loads((c.ROOT/'e2e26/large/btc.json').read_text());runs=json.loads((c.RUNS/'STEP7_BTC_RUNS.json').read_text())
    def measure(run):
        raw=json.loads(c.gh_read('run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,jobs'))
        assert raw['status']=='completed' and raw['conclusion']=='success'
        jobs=[j for j in raw['jobs'] if j['name'].startswith('bench (')]
        events=[];starts=[];ends=[]
        for job in jobs:
            start=datetime.fromisoformat(job['startedAt'].replace('Z','+00:00')).timestamp()
            end=datetime.fromisoformat(job['completedAt'].replace('Z','+00:00')).timestamp()
            starts.append(start);ends.append(end);events.extend([(start,1),(end,-1)])
        active=0;peak=0
        for _,delta in sorted(events):active+=delta;peak=max(peak,active)
        count=sum(i%len(plan['repositories'])==run['shard'] for i in range(len(plan['cases'])))
        elapsed=max(ends)-min(starts)
        return dict(repository=run['repository'],cases=count,jobs=len(jobs),observed_peak_parallel_jobs=peak,
            elapsed_minutes=elapsed/60,cases_per_minute=count/elapsed*60,
            max_parallel_configured=20,all_bench_jobs_successful=all(j['conclusion']=='success' for j in jobs))
    with ThreadPoolExecutor(max_workers=6) as pool:rows=list(pool.map(measure,runs))
    result=dict(repositories=rows,quality_scores_not_used=True,solver_budget_unchanged=True,
        observation='Equal case counts can produce a long tail when effective account capacities differ',
        next_run_rule='Before dispatch, balance batches using observed concurrency and duration; do not rerun current audit cases')
    c.write(c.RUNS/'SIX_ACCOUNT_THROUGHPUT.json',result);print(json.dumps(result,indent=2))


if __name__=='__main__':main()
