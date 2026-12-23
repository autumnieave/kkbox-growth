from pathlib import Path
import json,sys
root=Path(__file__).resolve().parent
enhanced='--extra' in sys.argv
rca='--rca' in sys.argv
policy=rca or '--policy' in sys.argv
validation='--validation' in sys.argv or policy
k=root/('rca_kernel' if rca else 'policy_kernel' if policy else 'validation_kernel' if validation else 'enhanced' if enhanced else 'kernel');k.mkdir(exist_ok=True)
meta=dict(id='autumnsq/kkbox-growth-early-warning',title='KKBOX Growth Early Warning',code_file='main.py',language='python',kernel_type='script',is_private=True,enable_gpu=False,enable_internet=False,dataset_sources=[],competition_sources=['kkbox-churn-prediction-challenge'],kernel_sources=[])
if enhanced:
    meta.update(id='autumnsq/kkbox-growth-sequence-study',title='KKBOX Growth Sequence Study',enable_internet=True)
if validation:
    assert not enhanced and '--audit' not in sys.argv
    meta.update(id='autumnsq/kkbox-growth-validation',title='KKBOX Growth Validation')
    if policy:
        meta.update(id='autumnsq/kkbox-growth-policy',title='KKBOX Growth Policy')
if rca: meta.update(id='autumnsq/kkbox-growth-rca',title='KKBOX Growth RCA')
(k/'kernel-metadata.json').write_text(json.dumps(meta,indent=2))
files=['audit.py'] if '--audit' in sys.argv else ['pipeline.py']
code='SQL='+repr((root/'features.sql').read_text(encoding='utf-8-sig'))+'\n'+''.join((root/x).read_text(encoding='utf-8-sig') for x in files)
if enhanced:
    code=(root/'extra.py').read_text(encoding='utf-8-sig')+'\n'+code
if validation:
    code=(root/('rca.py' if rca else 'policy.py' if policy else 'validation.py')).read_text(encoding='utf-8-sig')+'\n'+code
    code=code.replace('(values(1),(7),(14),(30))','(values(7))').replace('2017-02-01','2017-01-08').replace('            run(out)','            validate(out)')
    assert '(values(7))' in code and '2017-01-08' in code and '            validate(out)' in code
compile(code,'main.py','exec');(k/'main.py').write_text(code,encoding='utf8')

