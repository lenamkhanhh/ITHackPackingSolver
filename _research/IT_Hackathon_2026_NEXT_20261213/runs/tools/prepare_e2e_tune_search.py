"""Freeze random parameter design before outcomes. Metadata only, DEV inputs untouched."""
import hashlib,importlib.util,json,math,random
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P/'benchpub';PROTO=ROOT/'e2e26'
PRIVATE=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
spec=importlib.util.spec_from_file_location('patch_schema',PROTO/'tune_patch.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
schema=module.PARAMETERS;rng=random.Random(2026121303);configs=PROTO/'tune_configs';configs.mkdir(exist_ok=True)
dev=json.loads((PROTO/'DEV40.json').read_text(encoding='utf8'));blocks=[]
def frozen(path,value):
    if path.exists():assert json.loads(path.read_text(encoding='utf8'))==value,'Already frozen: '+str(path)
    else:path.write_text(json.dumps(value,indent=2),encoding='utf8')
frozen(configs/'default.json',{})
for index,case in enumerate(dev['cases']):
    npk=case['features']['pieces_per_kit'];ub=case['features']['area_upper_bound']
    sizes=[k for k in range(1,13) if k*npk<=96 and k<=ub][:4] or [1]
    paths=['e2e26/tune_configs/default.json']
    for variant in range(1,5):
        while True:
            values={}
            for name,default,low,high,integer,_ in schema:
                value=math.exp(rng.uniform(math.log(low),math.log(high)))
                values[name]=max(low,min(high,round(value))) if integer else float(f'{value:.9g}')
            if values['poles0']>=values['poles1']>=values['poles2'] and values['gls_max_inc']>=values['gls_min_inc']:break
        relative=f'e2e26/tune_configs/case{index:02d}_setting{variant}.json'
        frozen(ROOT/relative,values);paths.append(relative)
    blocks.append(dict(case_id=case['id'],k=max(sizes),configs=paths))
plan=dict(version='E2E_STEP3_SEARCH1',mode='search',step=3,attempt=1,cases=dev['cases'],blocks=blocks,
    repositories=['lenamkhanhh/geo-sweeps','wibulord2k7/geo-sweeps','KenGieth/geo-sweeps'],
    seed=42,variants=[1,2,3,4],sampler_seed=2026121303,parameters=[dict(name=n,upstream_default=d,low=lo,high=hi,integer=i) for n,d,lo,hi,i,_ in schema],
    native_seconds=40,per_method_hard_seconds=50,pair_hard_seconds=120,cpus=3,
    design='Default+4randomsettings per frozen DEV case. Each trial paired with default on same runner/3CPU. Four setting jobs concurrent; default rerun for pairing. Case-cluster inference; not160independent cases.',
    objective='Certified mm/kit; 40-60s native tuning, not a final120s solver quality claim',
    reference='Same tuned portable binary with empty overrides isolates parameters; new-seed confirmation uses existing deadline-only binary; SIMD/parallel OFF')
frozen(PROTO/'TUNE_SEARCH.json',plan);frozen(PRIVATE/'STEP3_SEARCH1_PLAN.json',plan)
for name,expected in [('sparrow_tuned_plain','c7c7e52fb3462918ad20fdc943aaa69dc167523f51092b81cae04fcc1f87cac7'),
                      ('sparrow_tuned_simd','e0d69bc4ac64309aa8db31a38326ca7fa5c24f7b61e90ea12a829277dbd7a3ee')]:
    assert hashlib.sha256((PROTO/'tuned-native'/name).read_bytes()).hexdigest()==expected
frozen(PRIVATE/'TUNED_BUILD.json',dict(run_id=49092616038,url='https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49092616038',
    result='success',parameters=23,rust_tests_passed=5,upstream='6186a79ecc33ba74a4b559b74eb68910c830e073',
    executed_on_laptop=False,simd_enabled_in_retained_engine=False))
print(json.dumps(dict(cases=40,random_settings=160,baseline_plus_random=5,case_seed=42,sampler_seed=2026121303)))
