"""Commit only owned tuning paths, freeze exact Git blobs, sync allowed runners."""
import subprocess
from pathlib import Path
import manage_e2e as common
ROOT=common.ROOT
def call(*args):
    result=subprocess.run(['git',*args],cwd=ROOT,capture_output=True,text=True)
    if result.returncode:
        print(result.stderr);result.check_returncode()
    print(result.stdout.strip())
call('add','--','e2e26','lib/m_arch/e2e_tune_block.py','lib/m_arch/stable_blocks.py','.github/workflows/e2e26-tune.yml',
     '.github/workflows/e2e26.yml','lib/m_arch/e2e_tuned_pipeline.py','lib/m_arch/test_e2e_tuned_pipeline.py',
     'lib/m_arch/e2e_pairs.py','lib/m_arch/test_e2e_pairs.py')
call('add','--','lib/m_arch/e2e_proxy_block.py','lib/m_arch/test_e2e_proxy_block.py',
     'lib/m_arch/e2e_geometry_pipeline.py','lib/m_arch/test_e2e_geometry_pipeline.py','.github/workflows/e2e26-val.yml')
call('add','--','lib/m_arch/e2e_window_lns.py','lib/m_arch/test_e2e_window_lns.py','.github/workflows/e2e26-lnsprep.yml')
call('add','--','lib/m_arch/e2e_lns_probe.py','lib/m_arch/test_e2e_lns_probe.py','.github/workflows/e2e26-lns.yml')
call('add','--','lib/m_arch/e2e_solver.py','lib/m_arch/test_e2e_solver.py','.github/workflows/e2e26-lnsaudit.yml')
call('add','--','lib/m_arch/e2e_lns_hybrid.py','lib/m_arch/test_e2e_lns_hybrid.py',
     'lib/m_arch/e2e_lns_pipeline.py','lib/m_arch/test_e2e_lns_pipeline.py','lib/m_arch/e2e_lns_probe.py')
call('add','--','.github/workflows/e2e26-qualify.yml')
call('add','--','.github/workflows/e2e26-large.yml')
call('add','--','.github/workflows/e2e26-capacity.yml')
call('commit','-m','bench: freeze allowed-cohort data and parallel audit runner (GREEN)')
common.freeze()
call('add','--','e2e26/SOURCES.json')
call('commit','-m','bench: pin complete reproducible E2E runtime')
common.git('push','origin','main')
common.sync()
common.private_source()
target=common.RUNS/'tools';target.mkdir(exist_ok=True)
names=['prepare_codex_e2e.py','build_e2e_step1.py','setup_e2e_protocol.py','manage_e2e.py','analyze_e2e.py',
       'e2e_block_stats.py','test_e2e_block_stats.py','close_e2e_step1.py','set_e2e_step2.py','close_e2e_step2.py',
       'prepare_e2e_tune_search.py','manage_e2e_tune.py','package_e2e_tune.py','freeze_e2e_selection_rule.py',
       'e2e_parameter_model.py','test_e2e_parameter_model.py','select_e2e_parameters.py',
       'analyze_e2e_confirmation.py','prepare_e2e_step3_pipeline.py','repair_e2e_step3_permissions.py',
       'enable_e2e_cohorts.py','prepare_e2e_validation.py','prepare_e2e_step4_validation.py',
       'analyze_e2e_validation.py','close_e2e_step3.py','prepare_e2e_step4.py','analyze_e2e_step4.py']
names+=['collect_e2e_lns_inputs.py']
names+=['manage_e2e_lns.py','analyze_e2e_lns.py','close_e2e_step4.py']
names+=['regrade_e2e_lns.py','prepare_e2e_step5_last.py']
names+=['close_e2e_step5.py']
names+=['close_e2e_step6.py','prepare_e2e_large.py','manage_e2e_large.py']
names+=['analyze_e2e_large.py','prepare_e2e_cached.py','pin_e2e_audit_candidate.py','prepare_e2e_blackbox_reuse.py']
names+=['authorize_e2e_six_accounts.py','enable_e2e_six_runner.py']
names+=['collect_e2e_capacity.py']
for name in names:(target/name).write_bytes((ROOT.parent/name).read_bytes())
print('Exact runtime and original operator scripts archived in our private research directory')
