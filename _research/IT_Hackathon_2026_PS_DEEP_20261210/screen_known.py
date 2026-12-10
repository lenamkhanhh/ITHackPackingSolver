"""Known-feasible target probes, prompted by hard-target screen; not full120 results."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
import statistics
import threading
import time
import psutil
from native import ROOT,JUDGE,ASSET,PROFILES
from benchmark_fair import ensure_gate,run_process,save_rows,sha
from checker import check_files

def main():
    ensure_gate(JUDGE);plan=json.loads((ROOT/'dataset_plan.json').read_text());plan['screen_target']={k:v-1 for k,v in plan['screen_target'].items()};folder=ROOT/'artifacts/screen_known';folder.mkdir(parents=True,exist_ok=False)
    hashes={str(p):sha(p) for p in [ROOT/'native.py',ROOT/'native_worker.py',ROOT/'screen_known.py',ROOT/'dataset_plan.json',JUDGE/'checker.py']}
    (folder/'plan.json').write_text(json.dumps(dict(hashes=hashes,profiles=PROFILES,targets=plan['screen_target'],native_seconds=24,outer_seconds=30),indent=2))
    groups=plan['cpu_groups'];coordinator=[i for i in psutil.Process().cpu_affinity() if i not in sum(groups,[])]
    if coordinator:psutil.Process().cpu_affinity(coordinator)
    rows=[];lock=threading.Lock();start=time.perf_counter()
    def group(index):
        case=next(c for c in plan['cases'] if c['phase']=='development' and c['group']==index)
        profiles=list(PROFILES);profiles=profiles[index:]+profiles[:index]
        for profile in profiles:
            for path,want in hashes.items():assert sha(path)==want,path
            target=folder/case['id']/profile;target.mkdir(parents=True);output=target/'output.json'
            cmd=[str(ASSET/'.venv/Scripts/python.exe'),str(ROOT/'native_worker.py'),'--input',case['path'],
                 '--output',str(output),'--profile',profile,'--target',str(plan['screen_target'][case['id']]),'--seconds','24','--seed','42']
            execution=run_process(cmd,30,groups[index],target/'process.log');verdict=check_files(case['path'],output)
            row=dict(case_id=case['id'],profile=profile,target_n=plan['screen_target'][case['id']],
                     accepted=execution['status']=='OK' and verdict['valid'],n=verdict['n'] if verdict['valid'] and execution['status']=='OK' else 0,
                     WA=verdict['WA'],wall_seconds=execution['wall_seconds'],execution_status=execution['status'],command=cmd)
            row['full_target']=row['accepted'] and row['n']==row['target_n']
            with lock:
                rows.append(row);save_rows(folder,rows);print(json.dumps(dict(progress=f'{len(rows)}/36',**{k:row[k] for k in ['case_id','profile','n','full_target','wall_seconds']})),flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for f in as_completed([pool.submit(group,g) for g in range(4)]):f.result()
    ranking=[]
    for profile in PROFILES:
        rr=[r for r in rows if r['profile']==profile]
        ranking.append(dict(profile=profile,accepted=sum(r['accepted'] for r in rr),full_targets=sum(r['full_target'] for r in rr),
                            sum_WA=sum(r['WA'] for r in rr),mean_seconds=statistics.mean(r['wall_seconds'] for r in rr)))
    ranking.sort(key=lambda r:(-r['accepted'],-r['full_targets'],r['sum_WA'],r['mean_seconds']))
    candidates=[r for r in ranking if r['profile']!='auto_open' and r['accepted']==4]
    assert candidates
    selection=dict(selected_profile=candidates[0]['profile'],ranking=ranking,elapsed_seconds=time.perf_counter()-start,
                   results_sha256=sha(folder/'results.json'),hashes=hashes)
    (ROOT/'KNOWN_SELECTION.json').write_text(json.dumps(selection,indent=2),encoding='utf8')
    (folder/'COMPLETED.json').write_text(json.dumps(dict(runs=36,results_sha256=sha(folder/'results.json'))))
    print(json.dumps(selection,indent=2),flush=True)

if __name__=='__main__':main()
