"""Read actual remote job progress; count finished cases without opening scores."""
from concurrent.futures import ThreadPoolExecutor
import argparse,json,re
import manage_e2e as c


def main(cohort):
    tag='STEP7_'+cohort.upper();plan=json.loads((c.ROOT/f'e2e26/large/{cohort}.json').read_text())
    runs=json.loads((c.RUNS/(tag+'_RUNS.json')).read_text());size=1 if cohort=='reference' else 2
    def observe(run):
        raw=json.loads(c.gh_read('run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,headSha,jobs'))
        assigned=[x for i,x in enumerate(plan['cases']) if i%len(plan['repositories'])==run['shard']]
        counts=dict(completed=0,in_progress=0,queued=0,failed=0);finished=[]
        for job in raw['jobs']:
            match=re.fullmatch(r'bench \((\d+)\)',job['name'])
            if not match:continue
            batch=int(match.group(1));state=job['status']
            if state=='completed' and job['conclusion']=='success':
                counts['completed']+=1;finished+=[x['id'] for x in assigned[batch*size:batch*size+size]]
            elif state=='completed':counts['failed']+=1
            else:counts[state]=counts.get(state,0)+1
        return dict(repository=run['repository'],run_id=run['databaseId'],status=raw['status'],conclusion=raw['conclusion'],
            assigned_cases=len(assigned),finished_cases=len(finished),jobs=counts)
    with ThreadPoolExecutor(max_workers=6) as pool:rows=list(pool.map(observe,runs))
    summary=dict(cohort=cohort,finished_cases=sum(r['finished_cases'] for r in rows),total_cases=len(plan['cases']),
        active_jobs=sum(r['jobs']['in_progress'] for r in rows),repositories=rows,
        completion_counts_not_quality_claims=True)
    c.write(c.RUNS/(tag+'_PROGRESS.json'),summary);print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cohort',default='btc',choices=['holdout','reference','btc']);a=p.parse_args();main(a.cohort)
