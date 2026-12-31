"""Local rendering/interaction regression for the standalone report."""

from pathlib import Path
from playwright.sync_api import sync_playwright
import json

base = Path(__file__).resolve().parents[2]
out = base / "output/XinBench-4.0"
with sync_playwright() as p:
    exe = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    browser = p.chromium.launch(
        executable_path=exe if Path(exe).is_file() else None, headless=True
    )
    page = browser.new_page(viewport=dict(width=1400, height=900))
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto((out / "index.html").as_uri())
    page.wait_for_selector("#raw tr", timeout=9000)
    assert page.locator("#raw tbody tr").count() == 932
    assert page.locator("#detail tbody tr").count() == 27
    assert page.locator("#board tbody tr").count() == 6
    assert page.locator("#glmCount").inner_text() == "54/54"
    assert page.locator("#totalCount").inner_text() == "109/324"
    assert page.locator("#diff tbody tr").count() == 7
    for value, count in [("prior", 9), ("core", 11), ("shared", 280), ("unused", 913), ("all", 932)]:
        page.locator("#pool").select_option(value)
        assert page.locator("#raw tbody tr").count() == count
    page.locator("#pairAgent").click()
    assert page.locator("#diff tbody tr").count() == 4
    page.locator("#closed").click()
    page.locator("#agent").click()
    assert page.locator("#agent").get_attribute("aria-pressed") == "true"
    page.locator("#model").select_option("kimi")
    page.locator("#query").fill("cvdp_copilot_sdram_controller_0001")
    assert page.locator("#raw tbody tr").count() == 2
    page.locator("#query").fill("")
    page.locator("#model").select_option("astra")
    for width in (1440, 390):
        page.set_viewport_size(dict(width=width, height=960))
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        ), width
        assert page.locator("#board td").first.bounding_box()["width"] > 140
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=str(base / f"private-xinbench/v4/preview-{width}.png"))
    assert not errs, errs
    print(
        "rendered, switched modes and models, filtered shared identities, desktop and phone widths OK"
    )
    browser.close()
