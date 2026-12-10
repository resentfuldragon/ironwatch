"""Functional and responsive checks; requires Playwright and Chromium."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ARTIFACTS = Path(__file__).resolve().parents[1]/'artifacts'
ARTIFACTS.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium', headless=True, args=['--no-sandbox'])
    page = browser.new_page(viewport={'width':1440,'height':1100}, device_scale_factor=1)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto('http://127.0.0.1:3000')
    page.wait_for_selector('.metric')
    page.evaluate('document.fonts.ready')
    assert page.locator('#demo-banner').is_visible()
    assert page.request.get('http://127.0.0.1:3000/api/telemetry').json() == {'demoOnly': True}
    page.screenshot(path=str(ARTIFACTS/'overview-desktop.png'), full_page=True)
    for view in ['cpu','gpu','memory','drives','network','logs','overview']:
        page.locator(f'[data-view="{view}"]').click()
        page.wait_for_timeout(80)
        assert page.locator('#content').inner_text().strip()
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), view
    page.locator('[data-range="180"]').click()
    assert page.locator('[data-range="180"]').get_attribute('aria-pressed') == 'true'
    page.locator('#pause-button').click()
    before=page.locator('.metric-value').first.inner_text()
    page.wait_for_timeout(2400)
    assert page.locator('.metric-value').first.inner_text()==before
    assert page.locator('#pause-button').get_attribute('aria-pressed')=='true'
    page.locator('#pause-button').click()
    page.locator('[data-drive="sdb"]').click()
    assert page.locator('#drive-dialog').is_visible()
    assert 'Current pending sectors' in page.locator('#drive-detail').inner_text()
    page.screenshot(path=str(ARTIFACTS/'drive-inspection.png'), full_page=True)
    page.keyboard.press('Escape')
    assert not page.locator('#drive-dialog').is_visible()
    page.locator('[data-view="logs"]').click()
    page.locator('#log-search').fill('sector')
    assert page.locator('#log-results tbody tr').count()==1
    page.locator('#log-level').select_option('error')
    assert 'No matching entries' in page.locator('#log-results').inner_text()
    page.locator('#log-search').fill('')
    assert page.locator('#log-results tbody tr').count()==1
    with page.expect_download() as dl:
        page.locator('#export-button').click()
    report=json.loads(Path(dl.value.path()).read_text())
    assert report['source']=='demo'
    assert report['telemetry']['mode']=='demo'
    page.locator('[data-view="overview"]').click()
    page.locator('#toast').wait_for(state='hidden')
    for width in [390,768,1024,1920]:
        page.set_viewport_size({'width':width,'height':900})
        for view in ['overview','cpu','gpu','memory','drives','network','logs']:
            page.locator(f'[data-view="{view}"]').click()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), (width,view)
        page.locator('[data-view="overview"]').click()
        if width==390:
            page.screenshot(path=str(ARTIFACTS/'overview-mobile.png'), full_page=True)
    page.set_viewport_size({'width':1440,'height':1000})
    page.goto('http://127.0.0.1:3001')
    page.wait_for_selector('.metric')
    assert not page.locator('#demo-banner').is_visible()
    assert 'LIVE TELEMETRY' in page.locator('#source-label').inner_text()
    assert 'Hardware telemetry unavailable' in page.locator('#content').inner_text()
    page.locator('#mode-switch').click()
    assert page.locator('#demo-banner').is_visible()
    page.locator('#exit-demo').click()
    assert not page.locator('#demo-banner').is_visible()
    page.screenshot(path=str(ARTIFACTS/'live-desktop.png'), full_page=True)
    page.route('**/api/telemetry', lambda route: route.abort())
    page.wait_for_timeout(2500)
    assert page.locator('#connection-banner').is_visible()
    page.unroute('**/api/telemetry')
    page.wait_for_timeout(2500)
    assert not page.locator('#connection-banner').is_visible()
    page.route('**/api/telemetry', lambda route: route.abort())
    page.evaluate("paused=true; data=demoData(); data.drives=[]; data.cpu.temperature=97; render();")
    assert 'High hardware temperature detected' in page.locator('.status-text').inner_text()
    page.evaluate("data.cpu.temperature=42; data.storage.usage=94; render();")
    assert 'Root filesystem is nearly full' in page.locator('.status-text').inner_text()
    page.evaluate("data.logs=[{time:Date.now()/1000,level:'info',source:'test',message:'<img src=x onerror=alert(1)>'}]; logQuery=''; logLevel='all';")
    page.locator('[data-view="logs"]').click()
    assert page.locator('#log-results img').count()==0
    assert '<img src=x' in page.locator('#log-results').inner_text()
    assert not errors, errors
    print('PASS: seven views; 4 viewport sizes; SMART dialog; pause; range; log search/filter; export; live/demo switching; disconnection/recovery; no JavaScript errors.')
    browser.close()
