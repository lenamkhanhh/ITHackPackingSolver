#!/usr/bin/env bash
set -euo pipefail
cd /kaggle/working/ps
python - <<'PY'
import hashlib,json
from pathlib import Path
for p,h in json.loads(Path('BUNDLE_SHA256.json').read_text()).items():
    assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
print('Bundle SHA256 verified')
PY
python -m venv --without-pip /kaggle/working/psenv
python -m pip --isolated --python /kaggle/working/psenv/bin/python install --index-url https://pypi.org/simple numpy==2.3.5 shapely==2.1.2 psutil==7.2.2 pytest==9.1.1 coverage==7.15.2 wrapt==1.17.3
mkdir -p upstream
git -C upstream init
git -C upstream remote add origin https://github.com/fontanf/packingsolver.git
git -C upstream config remote.origin.promisor true
git -C upstream config remote.origin.partialclonefilter blob:none
git -C upstream sparse-checkout init --cone
git -C upstream sparse-checkout set src include extern
git -C upstream -c remote.origin.promisor=true -c remote.origin.partialclonefilter=blob:none fetch --filter=blob:none --depth 1 origin b8653b9db56aaf2193118f9ca7dedf0b52f0399c
git -C upstream checkout --detach FETCH_HEAD
test -f upstream/CMakeLists.txt
cmake -S upstream -B /kaggle/working/psbuild -G Ninja -DCMAKE_BUILD_TYPE=Release -DPACKINGSOLVER_BUILD_TEST=OFF -DBUILD_TESTING=OFF -DPACKINGSOLVER_USE_CLP=OFF -DPACKINGSOLVER_USE_HIGHS=ON -DCMAKE_PROJECT_PackingSolver_INCLUDE=/kaggle/working/ps/_research/IT_Hackathon_2026_PS_WARM_20261210/warm_target.cmake
cmake --build /kaggle/working/psbuild --target PackingSolver_warm_runner PackingSolver_irregular_main -j 3
mkdir -p _research/IT_Hackathon_2026_PS_WARM_20261210/bin
cp /kaggle/working/psbuild/bin/PackingSolver_warm_runner _research/IT_Hackathon_2026_PS_WARM_20261210/bin/warm_runner
cp /kaggle/working/psbuild/src/irregular/packingsolver_irregular _research/IT_Hackathon_2026_PS_WARM_20261210/bin/rebuilt_irregular
python - <<'PY'
import hashlib,json,urllib.request,tarfile
from pathlib import Path
r=json.loads(Path('LINUX_RELEASE.json').read_text());a=r['asset']
url='https://api.github.com/repos/fontanf/packingsolver/releases/assets/'+str(a['id'])
req=urllib.request.Request(url,headers={'Accept':'application/octet-stream','User-Agent':'PackingSolver-reproducible-benchmark'})
data=urllib.request.urlopen(req).read()
assert hashlib.sha256(data).hexdigest()==a['digest'].split(':')[1],'Pinned Linux release digest mismatch'
Path('linux_release.tar.gz').write_bytes(data)
with tarfile.open('linux_release.tar.gz') as archive:archive.extractall('linux_release',filter='data')
exe=next(Path('linux_release').rglob('packingsolver_irregular'))
exe.chmod(0o755)
print('Pinned release verified:',exe)
Path('native_env.sh').write_text('export PS_NATIVE_EXE=/kaggle/working/ps/_research/IT_Hackathon_2026_PS_WARM_20261210/bin/rebuilt_irregular\nexport PS_WARM_EXE=/kaggle/working/ps/_research/IT_Hackathon_2026_PS_WARM_20261210/bin/warm_runner\n')
PY
source native_env.sh
cd _research/IT_Hackathon_2026_PS_WARM_20261210
/kaggle/working/psenv/bin/python -m coverage run --source=warm,experiment -m pytest test_warm.py test_experiment.py test_native_integration.py -q --basetemp .tmp_remote --junitxml remote_tests.xml
/kaggle/working/psenv/bin/python -m coverage json -o coverage.json
/kaggle/working/psenv/bin/python -m coverage report -m
echo REMOTE_SETUP_PASS
