"""Optional integration check in a separate local Chromium profile."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
with sync_playwright()as pw:
    b=pw.chromium.launch(channel='chrome',headless=True,chromium_sandbox=True)
    for width in [1340,390]:
        p=b.new_page(viewport={'width':width,'height':900});errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto((root/'index.html').as_uri(),wait_until='domcontentloaded',timeout=60000)
        p.set_default_timeout(40000)
        if len(sys.argv)>1:p.screenshot(path=str(Path(sys.argv[1])/f'XinBench-{width}.png'))
        assert p.locator('#list details').count()==36
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        p.locator('#state').select_option('miss');p.locator('#state').dispatch_event('input')
        assert p.locator('#list details:visible').count()==2
        p.locator('#list details:visible summary').first.click()
        p.wait_for_function('document.querySelector("#list details[open] img").naturalWidth > 100')
        p.locator('[data-tab=blind]').click()
        assert p.locator('#blind tbody tr:visible').count()==13
        assert '11/11' in p.locator('#hits').inner_text()
        p.locator('#threshold').select_option("3")
        assert '8/11' in p.locator('#hits').inner_text() and 'XB2-BRAM-B2' in p.locator('#which').inner_text()
        p.locator('#threshold').select_option("5")
        assert '4/11' in p.locator('#hits').inner_text() and '3/11' in p.locator('#hits').inner_text()
        p.locator('[data-tab=old]').click()
        assert p.locator('#old details:visible').count()==13
        links=p.locator('a').evaluate_all('els=>els.map(e=>e.getAttribute("href"))')
        assert all((root/x).is_file() for x in links if x!='README.md')
        assert not errors,errors
        print(width,len(links),'links, filters and images checked');p.close()
    b.close()
