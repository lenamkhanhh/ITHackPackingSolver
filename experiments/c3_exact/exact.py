"""Run inside the pinned T1 harness on Actions. One CPU-affined job per prep."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import t1_common as tc

clock = time.monotonic
sep = 1.005
exe = Path('solver/parity_i1/bin/sparrow_i1').resolve()


def phase(doc, folder, deadline, exact, watch8=False):
    folder.mkdir()
    (folder/'input.json').write_text(json.dumps(doc))
    start = clock()
    initial = doc['solution']['strip_width']
    width = initial
    env = {k:v for k,v in os.environ.items() if not k.startswith('SPARROW_')}
    if exact:
        env['SPARROW_EXACT_GEOM'] = '1'
    stop = 'exit'
    log = folder/'output/log.txt'
    proc_log = folder/'process.log'
    with proc_log.open('w') as f:
        proc = subprocess.Popen([exe,'-i','input.json','-e','0','-c',str(max(1,round(deadline-start)-1)),'-s','42',
                                 '--workers','3'],cwd=folder,env=env,stdout=f,stderr=f)
        offset = 0
        last = None
        while proc.poll() is None:
            path = log if log.exists() else proc_log
            if path != last:
                offset = 0
                last = path
            with path.open('rb') as stream:
                stream.seek(offset)
                for line in stream:
                    if not line.endswith(b'\n'):
                        break
                    offset += len(line)
                    match = tc._CMPR_OK_RE.search(line.decode(errors='replace'))
                    if match:
                        width = min(width, float(match[2]))
            if width <= prep['L'] + 2*sep:
                stop = 'fit_width'
            elif watch8 and clock()-start >= 8 and width >= initial - 0.0005:
                stop = 'stalled8'
            elif clock() >= deadline - .65:
                stop = 'deadline'
            else:
                time.sleep(.025)
                continue
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(timeout=max(.01,deadline-clock()))
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                stop = 'kill'
            break
    out = folder/'output'/('final_'+doc.get('name','kit')+'.json')
    try:
        res = tc.st.unnest(json.loads(out.read_text())) if out.exists() else None
    except json.JSONDecodeError:
        res = None
        stop = 'incomplete_json'
    sol = res.get('solution') if res else None
    txt = (log if log.exists() else proc_log).read_text(errors='replace')
    return sol, dict(stop=stop, rc=proc.returncode, seconds=round(clock()-start,3),
                     exact=exact, exact_confirmed='C4 exact geometry enabled' in txt,
                     successes=tc.parse_sparrow_log(txt)['n_cmpr_ok'],
                     width=sol['strip_width'] if sol else None)


def measure(tag):
    start = clock()
    doc = tc.set_doc_separation(prep['warm_doc'],sep)
    doc['solution']['strip_width'] = max(doc['solution']['strip_width'],prep['start_len'])
    padded = tc.pad_warm(doc,sep)
    sol, info = phase(padded,Path(tag),start+(33 if tag=='E1' else 45),False,tag=='E2')
    phases = [info]
    restart = tag=='E1' or info['stop']=='stalled8'
    if sol and restart and sol['strip_width'] > prep['L']+2*sep and clock()<start+44.5:
        # The output coordinates already contain the warm pad. Never pad twice.
        padded['solution'] = sol
        end = min(start+45,clock()+(12 if tag=='E1' else 37))
        sol, info = phase(padded,Path(tag+'x'),end,True)
        phases.append(info)
    wall = clock()-start
    placed = tc.unpad_warm(sol['layout']['placed_items'],sep=sep) if sol else None
    result = tc.evaluate_solution_strip(data,placed,int(prep['target_n']),prep['start_len'],
                                        seed=42,required_margin=1.0001,allow_jitter_rescue=True)
    return dict(case=prep['case_id'],variant=tag,initial_excess=prep['initial_excess'],
                start_len=prep['start_len'],target_n=prep['target_n'],L=prep['L'],
                wall=round(wall,4),including_check=round(clock()-start,4),phases=phases,
                repo=os.environ['GITHUB_REPOSITORY'],run=os.environ['GITHUB_RUN_ID'],**result)


if __name__=='__main__':
    cpus = sorted(os.sched_getaffinity(0))[:3]
    assert len(cpus)==3
    os.sched_setaffinity(0,cpus)
    prep = json.loads(Path('prep.json').read_text())
    plan = json.loads(Path(sys.argv[1]).read_text())
    case = plan['cases'][prep['case_index']]
    assert case['id']==prep['case_id']==sys.argv[2]
    data = json.loads((Path(plan['data_dir'])/case['file']).read_text(encoding='utf-8-sig'))
    with open('rows.jsonl','w') as f:
        for name in ['E0','E1','E2']:
            row = measure(name)
            print(json.dumps(row),file=f,flush=True)
            print(name,row['valid'],row['fits'],row['wall'],row['phases'],flush=True)
