"""Offline browser acceptance for the historical desk; requires Playwright Chromium."""
from pathlib import Path
import json
import os
from playwright.sync_api import sync_playwright, expect as verify

folder = Path(__file__).resolve().parents[1] / 'demo'


def exercise(page, width):
    def click(action):
        page.locator(f'[data-act="{action}"]').first.click()

    def expect(text, area='main'):
        assert text in page.inner_text(area), (area, text, page.inner_text(area)[:400])

    def layout():
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')

    def exported(action):
        with page.expect_download() as download:
            click(action)
        return download.value.path().read_text(encoding='utf8')

    page.goto((folder/'workbench.html').as_uri())
    expect('28.83%')
    layout()
    if width == 1360:
        page.screenshot(path=str(folder/'workbench.png'), full_page=True)
    click('B')
    click('parse')
    click('verify')
    expect('合并判断 · 支持','.review')
    page.select_option('#dir0','>')
    assert '合并判断' not in page.inner_text('.review')
    click('verify')
    expect('合并判断 · 反驳','.review')
    expect('分析师修订','.review')
    page.fill('#claim','重训后名单一定会变准，名单命中率上升')
    click('parse')
    click('verify')
    expect('证据不足','.review')
    expect('合并判断 · 反驳','.review')
    page.fill('#claim','名单中真正流失的占比下滑，全队列AP下降')
    click('parse')
    page.locator('#reviewPlan summary').click()
    request=json.loads(exported('request'))
    assert request['base']==[None,['ap','<']] and 'facts' not in request
    response=dict(request=request,pairs=[['precision','<'],['ap','<']],
                  model='Qwen/Qwen2.5-7B-Instruct',revision='a09a35458c702b33eeacc393d103063234e8bc28')
    def upload(res):
        page.set_input_files('#candidate',dict(name='candidate.json',mimeType='application/json',buffer=json.dumps(res).encode()))
    upload(dict(response,request=dict(request,scope='B-matched')))
    verify(page.locator('#toast')).to_contain_text('窗口')
    upload(dict(response,pairs=[['precision','<'],['ap','<=']]))
    verify(page.locator('#toast')).to_contain_text('改写')
    upload(response)
    verify(page.locator('#term0')).to_have_value('precision')
    click('verify')
    expect('合并判断 · 支持','.review')
    expect('自报 Qwen','.review')
    click('save')
    page.fill('#claim','覆盖率提高')
    assert '合并判断' not in page.inner_text('.review')
    click('page3')
    snapshot=exported('export')
    assert request['claim'] in snapshot and 'B-weeks/precision' in snapshot and '自报 Qwen' in snapshot
    click('remove:0')
    click('page0')
    click('B')
    click('sample')
    expect('样例复核提示','.review')
    verify(page.locator('#term0')).to_have_value('risk')
    page.select_option('#term0','precision')
    click('verify')
    expect('分析师修订（原Qwen2.5-7B 离线样例：总体流失率下降）','.review')
    click('verify')
    expect('分析师修订','.review')
    layout()
    click('page0')
    click('C')
    click('sample')
    click('verify')
    expect('合并判断 · 支持','.review')
    layout()
    click('page0')
    click('A')
    click('sample')
    page.select_option('#dir0','<')
    click('verify')
    expect('合并判断 · 反驳','.review')
    expect('命中次数不降','.review')
    layout()
    page.reload()
    click('plot2')
    click('six')
    expect('42.76%')
    assert not page.locator('#suggest').count()
    click('win0')
    expect('-15.825 pp')
    expect('0.7029 → 0.5384')
    click('sample')
    page.select_option('#term0','precision')
    click('verify')
    if width == 1360:
        page.screenshot(path=str(folder/'diagnosis.png'), full_page=True)
    page.click('#suggest summary')
    click('model')
    expect('全队列 AP不升')
    page.click('#suggest summary')
    click('strict')
    expect('全队列 AP下降')
    expect('证据不足')
    page.fill('#memo','名单复查 <test>')
    click('save')
    layout()
    click('scene1')
    expect('77 / 171')
    assert page.locator('#memo').input_value() == ''
    click('probe:cancelled')
    expect('证据不足')
    click('group1')
    assert not page.locator('#suggest').count()
    assert page.locator('#date option').count() == 45
    page.select_option('#date','44')
    expect('2017-02-28')
    click('save')
    layout()
    click('page2')
    click('parse')
    click('verify')
    expect('合并判断 · 反驳','.review')
    click('eps0')
    assert '合并判断' not in page.inner_text('.review')
    expect('当前目标：不满足约束')
    page.fill('#limit','')
    click('save')
    assert page.evaluate('log.length') == 2
    page.fill('#limit','0.10')
    expect('当前目标：满足约束')
    expect('反驳')
    page.select_option('#gap','30')
    expect('重复 987 人次')
    click('save')
    click('policy1')
    click('goal1')
    expect('当前目标：满足约束')
    expect('命中 +46 次')
    layout()
    click('page3')
    text = exported('export')
    assert '−3' in text or '命中 -3 次' in text
    assert '命中 +46' not in text and '0.10 pp' in text and '名单复查 &lt;test&gt;' in text
    assert '2017-02-28' in text and '全队列 AP下降' in text and '人工复核原句' in text
    page.select_option('#daily','4')
    click('daily')
    assert '77 / 171' in exported('dayexport')
    page.keyboard.press('Escape')
    click('remove:0')
    assert '动态结转对比' not in exported('export')
    layout()


with sync_playwright() as pw:
    shell = next((Path.home()/'AppData/Local/ms-playwright').glob(
        'chromium_headless_shell-*/**/chrome-headless-shell.exe'), None)
    browser = pw.chromium.launch(executable_path=str(shell) if shell else None,
                                 channel=os.getenv('BROWSER_CHANNEL'))
    for width in (1360,390):
        page = browser.new_page(viewport={'width':width,'height':920}, offline=True)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.set_default_timeout(3500)
        try:
            exercise(page, width)
        finally:
            page.close()
            assert not errors, errors
        print(width, 'offline: navigation, denominators, model boundary, policy, exports OK')
    browser.close()
