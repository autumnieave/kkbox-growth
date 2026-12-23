from pathlib import Path
from playwright.sync_api import sync_playwright

page_file=Path(__file__).resolve().parents[1]/'out/policy/index.html'
with sync_playwright() as p:
    edge=Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
    chrome=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    exe=next((str(f) for f in [edge,chrome] if f.exists()),None)
    browser=p.chromium.launch(executable_path=exe,headless=True)
    page=browser.new_page(offline=True)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.set_default_timeout(3500)
    page.goto(page_file.as_uri())
    for width,month,days in [(1280,'jan',24),(375,'feb',28)]:
        page.set_viewport_size({'width':width,'height':820})
        page.click('#'+month)
        assert not errors,errors
        assert page.locator('#plot button').count()==days
        assert page.locator('#summary tr').count()==4
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.select_option('#strategy','release');page.locator('#plot button').last.click()
        assert ('01-31' if days==24 else '02-28') in page.inner_text('#detail')
        page.select_option('#date',index=1)
        assert page.input_value('#date')[:10] in page.inner_text('#reason')
        page.select_option('#ask','risk');assert '224' in page.inner_text('#answer')
        page.select_option('#ask','action');assert '随机' in page.inner_text('#answer')
        page.select_option('#ask','budget');assert ('180' if days==24 else '100') in page.inner_text('#answer')
    assert not errors,errors
    page.goto((page_file.parents[1]/'budget/index.html').as_uri())
    for width in [375,1280]:
        page.set_viewport_size({'width':width,'height':820})
        for pct,hits in [('5',[2991,2990,2990]),('10',[4134,4133,4132]),('15',[4643,4641,4640])]:
            page.select_option('#pct',pct)
            for gap,hit in zip(['0','7','30'],hits):
                page.select_option('#gap',gap)
                assert page.get_attribute('progress','value')==str(hit)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors,errors
    page.goto((page_file.parents[1]/'index.html').as_uri())
    for width in [375,1280]:
        page.set_viewport_size({'width':width,'height':820})
        assert page.locator('tbody tr').count()==7
        assert page.locator('#week option').count()==9
        page.select_option('#day','2017-01-29')
        page.select_option('#tool','composition')
        assert '21.70' in page.inner_text('#insight')
        page.select_option('#tool','coverage')
        assert '/112' in page.inner_text('#insight')
        page.select_option('#pct','10')
        page.select_option('#gap','0')
        page.select_option('#week','2017-01-02')
        assert '91 / 110' in page.inner_text('#summary'),(page.input_value('#week'),page.inner_text('#summary'),errors)
        page.select_option('#week','2017-02-27')
        page.select_option('#gap','30')
        assert '91 / 110' not in page.inner_text('#summary')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors,errors
    page.click('a[href="analysis/index.html"]')
    for width in [375,1280]:
        page.set_viewport_size({'width':width,'height':820})
        assert page.locator('table').count()==6
        assert '0.8995' in page.inner_text('body')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors,errors
    browser.close()
    print('PASS offline desktop/mobile, month, strategy, alerts and evidence')

