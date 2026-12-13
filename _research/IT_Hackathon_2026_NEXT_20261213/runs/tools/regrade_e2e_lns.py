"""No solver rerun: use original source commit/run with the numerical auditor."""
import json,subprocess
import manage_e2e as c
original=json.loads((c.RUNS/'STEP5_COMPONENT_RUNS.json').read_text())
path=c.RUNS/'STEP5_COMPONENT_REJUDGE_RUNS.json';runs=json.loads(path.read_text()) if path.exists() else []
for row in original:
    if any(r['repository']==row['repository'] for r in runs):continue
    repo=row['repository'];shard=row['shard']
    text=subprocess.check_output(['gh','workflow','run','e2e26-lnsaudit.yml','-R',repo,
        '-f',f"source_run={row['databaseId']}",'-f',f"source_commit={row['headSha']}",'-f',f'shard={shard}'],text=True)
    print(text.strip(),flush=True)
    latest=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-lnsaudit.yml','--limit','1','--json','databaseId,headSha,status,url'))[0]
    runs.append(dict(repository=repo,shard=shard,source_solver_run=row['databaseId'],**latest))
    c.write(path,runs)
