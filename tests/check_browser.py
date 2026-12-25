"""Optional smoke test: install Playwright and Chromium or set BROWSER_CHANNEL."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

folder = Path(__file__).resolve().parents[1] / 'demo'
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv('BROWSER_CHANNEL'))
    page = browser.new_page()
    for name, value in [('decision','12.70%'), ('report','76.48%')]:
        page.goto((folder / (name+'.html')).as_uri())
        assert value in page.inner_text('body')
        page.click('a[href="daily_report.html"]')
        assert page.locator('option').count() == 45
        audit = page.locator('#audit')
        assert audit.is_hidden()
        page.select_option('#date', value='2017-01-31')
        assert '统计模板回退' in page.inner_text('.hero')
        assert audit.is_hidden()
        page.locator('#report > details > summary').click()
        assert audit.is_visible()
        assert 'delta_total_change' in page.inner_text('#audit')
    browser.close()
