"""Check public navigation and recompute the displayed strategy rates."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
for name in ('README.md', 'demo/README.md', 'demo/decision.html', 'demo/report.html', 'demo/daily_report.html'):
    page = root / name
    text = page.read_text(encoding='utf8')
    for ref in re.findall(r'(?:\]\(|href=")([^" )]+)', text):
        if not ref.startswith(('http', '#')):
            assert (page.parent / ref.split('#')[0]).is_file(), ref
    if name in ('README.md', 'demo/decision.html'):
        for n, hits in [(9858,3464), (9858,4134), (8606,4131), (9858,4180)]:
            assert f'{hits/n:.2%}' in text and f'{hits/5545:.2%}' in text
print('Public navigation and strategy rates OK')
