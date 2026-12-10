from playwright.sync_api import sync_playwright, expect
import sys

failures=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1280,'height':1000})
    page.goto('http://127.0.0.1:3000')
    page.wait_for_selector('.metric')
    fixture=page.evaluate('demoData()');fixture['mode']='live';fixture['sampleAgeSeconds']=0
    response={'demoOnly':True}
    page.route('**/api/telemetry',lambda route:route.fulfill(json=response))
    def check(name,task):
        try:
            task();print('PASS:',name)
        except Exception as exc:
            failures.append(name);print('FAIL:',name,str(exc)[:180])
    def focus():
        page.locator('[data-drive="sda"]').click()
        page.evaluate('render()')
        page.keyboard.press('Escape')
        expect(page.locator('[data-drive="sda"]')).to_be_focused(timeout=1500)
    check('Closing refreshed dialog restores drive-button focus',focus)
    def invalid_nested():
        assert page.evaluate("(()=>{const d=demoData();d.mode='live';d.memory.used='broken';return validTelemetry(d)})()") is False
    check('Reject malformed nested readings before displaying them',invalid_nested)
    def critical():
        page.evaluate("paused=true;data.drives[0].status='critical';render()")
        assert page.locator('[data-drive="sda"] .track').evaluate("(e)=>e.classList.contains('critical')")
    check('Failed drive does not show a healthy green life bar',critical)
    def core_ids():
        page.evaluate('data.cpu.cores=[10,20];data.cpu.coreIds=[0,3]')
        page.locator('[data-view="cpu"]').click()
        assert 'CPU 03' in page.locator('.cores').inner_text()
    check('CPU tile labels retain actual Linux processor IDs',core_ids)
    def server_mode():
        page.locator('[data-view="overview"]').click()
        response.clear();response.update(fixture)
        expect(page.locator('#demo-banner')).to_be_hidden(timeout=5000)
        expect(page.locator('#source-label')).to_contain_text('LIVE TELEMETRY')
        page.locator('#mode-switch').click()
        expect(page.locator('#demo-banner')).to_be_visible()
    check('Preview recovers when server switches back to live mode',server_mode)
    browser.close()
if failures:
    sys.exit('Failed: '+', '.join(failures))
