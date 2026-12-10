"""Reproductions for routing, focus, telemetry freshness, and sparse hardware."""
from playwright.sync_api import sync_playwright, expect
import json
import sys

failures=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium', headless=True, args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1280,'height':1000})
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto('http://127.0.0.1:3000')
    page.wait_for_selector('.metric')
    fixture=page.evaluate('demoData()')
    fixture['mode']='live'
    fixture['sampleAgeSeconds']=0
    fixture['gpu']['temperature']=None
    def response(route):
        route.fulfill(json=fixture)
    page.route('**/api/telemetry', response)
    page.reload()
    page.wait_for_selector('.metric')
    def check(name, task):
        try:
            task()
            print('PASS:',name)
        except Exception as exc:
            failures.append(name)
            print('FAIL:',name,str(exc)[:250])
    def focus():
        page.locator('[data-range="180"]').focus()
        page.evaluate('render()')
        assert page.locator('[data-range="180"]').evaluate('(e)=>document.activeElement===e')
    check('Keyboard focus survives telemetry refresh',focus)
    def missing_gpu_temp():
        assert 'partial hardware visibility' in page.locator('.status-text').inner_text()
    # Remove the demo drive warning so availability is evaluated.
    fixture['drives']=fixture['drives'][:1]
    page.evaluate('data.drives=data.drives.slice(0,1); data.cpu.temperature=42; data.gpu.usage=20; data.gpu.temperature=null; render()')
    check('Missing GPU temperature marks visibility as partial',missing_gpu_temp)
    def invalid_route():
        page.goto('http://127.0.0.1:3000/#constructor')
        page.wait_for_selector('.metric',timeout=4000)
        assert page.locator('#breadcrumb').inner_text()=='OVERVIEW'
    check('Unknown hash routes fall back to overview',invalid_route)
    page.goto('http://127.0.0.1:3000/#overview')
    page.wait_for_selector('.metric')
    def stale():
        fixture['sampleAgeSeconds']=60
        page.wait_for_timeout(2600)
        assert page.locator('#connection-banner').is_visible()
        assert 'LIVE STREAM' not in page.locator('.telemetry-foot').inner_text()
    check('Stalled collector is not labeled live',stale)
    fixture['sampleAgeSeconds']=0
    def sparse_gpu():
        fixture['gpu']={'name':'Partial NVIDIA','usage':None,'temperature':52,'used':536870912,'total':8589934592}
        page.goto('http://127.0.0.1:3000/#gpu')
        expect(page.locator("#content")).to_contain_text("Partial NVIDIA", timeout=5000)
        assert '52°C' in page.locator('#content').inner_text()
        assert '512.0 MiB' in page.locator('#content').inner_text()
    check('Partial GPU telemetry remains visible',sparse_gpu)
    def malformed():
        good=dict(fixture)
        fixture.clear()
        fixture['mode']='live'
        page.wait_for_timeout(2500)
        assert page.locator('#connection-banner').is_visible()
        fixture.clear()
        fixture.update(good)
        page.wait_for_timeout(2500)
        assert not page.locator('#connection-banner').is_visible()
    check('Malformed response recovers on the next valid sample',malformed)
    assert not errors, errors
    browser.close()
if failures:
    sys.exit('Failed: '+', '.join(failures))
