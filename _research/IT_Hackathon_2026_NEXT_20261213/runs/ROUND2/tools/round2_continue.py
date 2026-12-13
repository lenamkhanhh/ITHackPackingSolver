"""Execute the already authorized gates in sequence; never retune or open locked.

Stops for final review when all three large cohorts finish. A passing audit
stops at the freeze boundary instead of accessing any locked input here.
"""
import subprocess,sys
from pathlib import Path
import round2_manage as m
import round2_analyze as a
import round2_large as large


def execute(action):
    print('OPERATOR '+action,flush=True)
    subprocess.run([sys.executable,'-u',str(Path(__file__).resolve().parent/'round2_manage.py'),action],check=True)


def wait_collect():
    print('Waiting for original dispatches; no retries of native cases',flush=True)
    subprocess.run([sys.executable,'-u',str(Path(__file__).resolve().parent/'round2_watch.py')],check=True)
    execute('collect')


def main():
    state=m.read(m.R/'STATE.json');assert state['current']=='R3'
    plan=m.read(m.PROTO/'PLAN.json');assert plan['epoch']=='R3_DEV1'
    execute('dispatch') # Resume only missing receipts; existing runs are never rerun.
    wait_collect();a.analyze()
    result=m.read(m.R/'R3_DEV1_SUMMARY.json')
    if result['selected']:
        execute('validation');execute('package');execute('dispatch');wait_collect();a.analyze()
    execute('finish')
    assert m.read(m.R/'STATE.json')['current']=='large'
    for cohort in ['holdout','reference','btc']:
        print('LARGE second-use '+cohort,flush=True)
        large.plan(cohort);execute('package')
        if cohort=='holdout':large.pin()
        execute('dispatch');wait_collect();large.analyze(cohort)
    state=m.read(m.R/'STATE.json')
    assert not state['locked_used'] and not state['default_changed']
    print('FINAL_REVIEW '+state['current'],flush=True)


if __name__=='__main__':main()
