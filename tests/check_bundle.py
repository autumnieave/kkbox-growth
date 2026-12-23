from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,subprocess,os

root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as td:
    folder=Path(td)
    for name in ['source','demo']:
        with ZipFile(root/'dist'/f'kkbox-{name}.zip') as z:
            for file in z.namelist():
                assert (folder/file).resolve().is_relative_to(folder)
                if file in ("out/tools47/answers.json","out/report46/answers.json","out/rank45b/answers.json") or file.startswith(("out/insight/","out/scale36/","out/check40/")) and file.endswith(".json") or file in ('out/review26/agreement.json','out/increment/topic_metrics.json','out/increment/aspect_metrics.json','out/final/aa.json','out/final/choices.json','out/final/aspect_audit.json','out/voc/feedback.json','out/voc/discovery.json','out/rca/routing.json','out/voc/semantic.json','out/rca/qwen.json','out/rca/route.json') or not file.startswith('out/') or file.endswith('.csv') and Path(file).name not in ['ranked.csv','alerts.csv','budget.csv','profile.csv','comparison.csv','summary.csv']:
                    z.extract(file,folder)
    for cmd in [['accept.py','study'],['dashboard.py'],['decision.py'],['evidence.py'],['diagnosis.py'],['growth_agent.py'],['tests/check_growth.py'],['review_next.py'],['budget_view.py'],['report16.py'],['tests/check16.py'],['tests/check16_browser.py'],['report15.py'],['tests/check15.py'],['report26.py'],['tests/check26.py'],['report23.py'],['tests/check23.py'],['report22.py'],['tests/check22.py'],['report35.py'],['tests/check35.py'],['score36.py'],['daily39.py'],['check40.py'],['verify40.py'],['locate44.py'],['check44.py'],['locate45.py'],['check45.py'],['build46.py'],*([['score46.py']] if (folder/'out/report46/answers.json').exists() else []),['check46.py'],['build47.py'],*([['score47.py']] if (folder/'out/tools47/answers.json').exists() else []),['check47.py'],['build45b.py'],*([['score45b.py'],['check45b.py']] if (folder/'out/rank45b/answers.json').exists() else []),['hub.py'],['tests/check_hub.py'],['tests/check_browser.py']]:
        result=subprocess.run([sys.executable,'-X','utf8',*cmd],cwd=td,capture_output=True,encoding='utf8',timeout=45)
        assert result.returncode==0,result.stderr
    for file in [f'locate45/{seed}/{name}.csv' for seed in [4501,4511] for name in ['summary','trials','cal']]+(['rank45b/scores.csv'] if (folder/'out/rank45b/answers.json').exists() else [])+(['report46/'+f for f in 'scores.csv blind_blank.csv key.csv index.html'.split()] if (folder/'out/report46/answers.json').exists() else [])+(['tools47/scores.csv','tools47/report.md'] if (folder/'out/tools47/answers.json').exists() else [])+['tools47/cases.json','report46/cases.json','rank45b/cases.json','locate44/summary.csv','locate44/trials.csv','check40/index.html','scale36/index.html','insight/index.html','review26/index.html','review26/report.md','increment/report.md','increment/index.html','increment/scenarios.csv','final/report.md','final/index.html','final/verification.csv','journey/report.md','journey/index.html','journey/transitions.csv','analysis/index.html','analysis/report.md','analysis/ranked.csv','index.html','evaluation.md','weekly.md','traces.json','study/report.html','validation/dashboard.html','policy/index.html','policy/evidence.json','rca/cases.json','rca/report.md','rca/rules.json','review.md','budget/index.html']:
        assert (folder/'out'/file).read_bytes()==(root/'out'/file).read_bytes(),file
    print('PASS: offline reconstruction from packaged sources and aggregate inputs')




