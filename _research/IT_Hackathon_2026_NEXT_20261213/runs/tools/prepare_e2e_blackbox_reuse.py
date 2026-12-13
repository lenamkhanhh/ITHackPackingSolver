"""Reuse immutable authorized baseline build artifacts instead of rebuilding."""
import base64,json,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
sources=[('lenamkhanhh/geo-sweeps',49068072194),('wibulord2k7/geo-sweeps',49068080717),('KenGieth/geo-sweeps',49068076796)]
result={}
for repo,run in sources:
    info=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/runs/{run}']))
    assert info['conclusion']=='success'
    file=json.loads(subprocess.check_output(['gh','api',f"repos/{repo}/contents/.github/workflows/minh.yml?ref={info['head_sha']}"]))
    workflow=base64.b64decode(file['content']).decode()
    assert 'MINH_REF: eceb083bc320055a578426441c0198373790b264' in workflow
    assert 'SPARROW_REF: 6186a79' in workflow and '-C target-cpu=x86-64-v3' in workflow
    artifacts=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/runs/{run}/artifacts']))['artifacts']
    artifact=next(a for a in artifacts if a['name']=='minh-sparrow')
    assert not artifact['expired']
    result[repo]=dict(run_id=run,source_commit=info['head_sha'],workflow_git_blob=file['sha'],
        artifact_id=artifact['id'],artifact_digest=artifact.get('digest'),artifact_bytes=artifact['size_in_bytes'],
        MINH_REF='eceb083bc320055a578426441c0198373790b264',SPARROW_REF='6186a79',
        third_party_runtime_only=True,our_solver_unchanged=True)
(R/'STEP7_BLACKBOX_REUSE.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result,indent=2))
