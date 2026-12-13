"""Record clarified evaluation order and parameter selection before reading search rows."""
import hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=P/'runs'
state=json.loads((R/'E2E_STATE.json').read_text())
new=hashlib.sha256((P/'CODEX_E2E.md').read_bytes()).hexdigest()
if state['plan_sha256']!=new:
    state.setdefault('plan_revisions',[]).append(dict(previous_sha256=state['plan_sha256'],new_sha256=new,
        reason='User chose preserve locked; reread amended steps7-8 on2026-12-13'))
    state['plan_sha256']=new
state.pop('pending_user_decision',None)
state['resolved_split_policy']=dict(user_approved=True,step7_btc_cases=790,step7_reference_cases=33,
    step8_locked_btc=210,step8_locked_other=90,step8_locked_reference=7,
    freeze_after_step7=True,no_old_default_rerun=True,cached_comparisons_exact_subset=True,
    candidate_locked_reference_reused_from_locked_run=True)
(R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
rule=dict(version='E2E_STEP3_SELECTION_V1',frozen_before_search_outcome_access=True,
    target='paired log(trial_mm_per_kit/default_mm_per_kit)',
    features='23 log(value/upstream_default) predictors normalized by log(high/low)',
    fitting='Add zero default anchor per case; demean X,y by case; equal weight per case; ridge1e-6',
    uncertainty='Case-cluster sandwich standard errors; exploratory effect ranking only',
    selection='Change the6parameters with largest absolute coefficient/clusterSE to geometric75percentile if coefficient<0,25percentile otherwise; others upstream defaults',
    constraints='Integer round and domain clipping; poles nonincreasing; GLSmax>=min; compression min<=max',
    confirmation=dict(block_seed_pairs_planned=400,cases=40,fresh_seeds=list(range(20261213,20261223)),
        baseline='Existing deadline-only plain binary6e6de7de; same Cargo.lock/Rust version',
        candidate='New plain CLI binary c7c7e52f with one frozen combined setting',
        trials_per_pair=2,native_seconds_each=40,pair_hard_seconds=120,
        bootstrap_cases=10000,bootstrap_seed=20261213,
        gates=['At least300finite paired block/seed observations','Overall case-mean mm/kit CI95 entirely negative',
               'BTC case-mean mm/kit improves','No trial native failure when its control succeeded']),
    later='Only if confirmation passes, fullpipeline DEV seed42 then one-time VAL49; keep default unchanged')
target=R/'STEP3_SELECTION_RULE.json'
if target.exists():assert json.loads(target.read_text())==rule
else:target.write_text(json.dumps(rule,indent=2),encoding='utf8')
print('Recorded user-approved790/33 then locked freeze; selected-rule frozen before reading search rows')
