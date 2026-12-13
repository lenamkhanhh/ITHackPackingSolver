"""Change only scheduling for the never-run BTC790 cohort, per user override."""
import json
from pathlib import Path
P=Path(__file__).resolve().parent;B=P/'benchpub';R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
state=json.loads((R/'E2E_STATE.json').read_text());assert state['six_accounts_user_override']['authorized']
assert not state.get('STEP7_BTC_started') and not state['test_locked_used']
path=B/'e2e26/large/btc.json';plan=json.loads(path.read_text());before=plan['repositories']
assert len(plan['cases'])==790 and plan['seed']==42 and plan['budget_seconds']==120
plan['repositories']=state['authorized_repositories'];assert len(plan['repositories'])==6
text=json.dumps(plan,indent=2)
path.write_text(text,encoding='utf8');(R/'STEP7_BTC_PLAN.json').write_text(text,encoding='utf8')
(R/'SIX_ACCOUNT_SCHEDULE.json').write_text(json.dumps(dict(user_authorized=True,previous_repositories=before,
    repositories=plan['repositories'],case_counts=[132,132,132,132,131,131],jobs_per_repository=66,
    cases_per_job=2,max_parallel_per_repository=20,reference33_unchanged=True,solver_changes=False,
    input_changes=False,seed_changes=False,budget_changes=False),indent=2),encoding='utf8')
print('BTC790 now assigned once across6 existing repos:132/132/132/132/131/131;native solver unchanged')
