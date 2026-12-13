"""Resume after one pre-input host failure; preserve every completed result."""
import subprocess,sys
from pathlib import Path
import round2_manage as m
import round2_large as large


def action(name):
    print('OPERATOR '+name,flush=True)
    subprocess.run([sys.executable,'-u',str(Path(__file__).resolve().parent/'round2_manage.py'),name],check=True)


def collect():
    subprocess.run([sys.executable,'-u',str(Path(__file__).resolve().parent/'round2_watch.py')],check=True)
    action('collect')


def main():
    state=m.read(m.R/'STATE.json');assert state['current']=='large'
    assert state['large_used']['holdout']['completed'] and not state['large_used']['reference'].get('completed')
    assert m.read(m.PROTO/'PLAN.json')['cohort']=='reference' and 'btc' not in state['large_used']
    collect();large.analyze('reference')
    large.plan('btc');action('package');action('dispatch');collect();large.analyze('btc')
    print('FINAL_REVIEW '+m.read(m.R/'STATE.json')['current'],flush=True)


if __name__=='__main__':main()
