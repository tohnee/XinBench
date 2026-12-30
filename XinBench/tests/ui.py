"""Optional local-only dashboard smoke check using Playwright."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os
def check():
    h=Path(__file__).resolve().parents[1]/'index.html'
    with sync_playwright() as api:
        opts={}
        mac=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
        if not Path(api.chromium.executable_path).exists() and mac.exists():opts['executable_path']=str(mac)
        b=api.chromium.launch(headless=True,args=['--disable-background-networking','--disable-extensions','--no-first-run'],**opts)
        issues=[]
        p=b.new_page(viewport={'width':1280,'height':920})
        p.set_default_timeout(90000)
        p.on('pageerror',lambda err:issues.append(str(err)))
        p.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
        p.goto(h.as_uri(),timeout=120000)
        assert p.locator('details').count()==72,issues
        assert p.locator('#cards section').count()==3
        assert all(p.locator('img').evaluate_all('nodes=>nodes.map(n=>n.complete && n.naturalWidth>0)'))
        p.locator('#track').select_option('engineering')
        assert p.locator('details').count()==47
        p.locator('#status').select_option(label='未决')
        assert p.locator('details').count()==1
        assert p.locator('details summary').first.inner_text().startswith('CORE-TIM-04')
        p.locator('#reset').click()
        p.locator('#search').fill('sdram_controller_0001')
        assert p.locator('details').count()==1
        p.locator('details summary').first.click()
        p.locator('details .body').first.wait_for()
        assert 'sdram_cke' in p.locator('details .body').first.inner_text()
        for w in [1280,390]:
            p.set_viewport_size({'width':w,'height':880})
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        p.locator('#reset').click()
        assert p.locator('details').count()==72
        assert not issues,issues
        print('OK',p.locator('img').count(),'images; 72 items, offline, filters, expanded answer, 1280 and 390')
        b.close()
if __name__=='__main__':check()
