"""Capture the three actual SVG layouts as an offline comparison."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from tempfile import TemporaryDirectory
from html import escape
import json
root=Path(__file__).resolve().parents[1]
with sync_playwright() as api, TemporaryDirectory() as tmp:
    opts={}
    mac=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    if not Path(api.chromium.executable_path).exists() and mac.exists():opts['executable_path']=str(mac)
    b=api.chromium.launch(headless=True,args=['--disable-background-networking','--disable-extensions','--no-first-run'],**opts)
    page=b.new_page(viewport={'width':1400,'height':570},device_scale_factor=1.4)
    css='body{background:#f4f5f1;font-family:-apple-system,sans-serif;margin:0;color:#153541}article{padding:30px}section{display:flex;gap:20px}img{width:100%;display:block}div{width:33%;text-align:center}p{font-size:19px;color:#066253;margin:15px 0 5px}h1{font-size:25px;letter-spacing:.3px;margin:0 0 22px}small{float:right;line-height:32px;color:#536871;font-size:16px;font-weight:400}footer{color:#65777A;font-size:14px;margin-top:10px;text-align:right}'
    docs=[]
    for f in sorted((root/'results/00-layout').glob('*/physical/validation.json')):
        q=json.loads(f.read_bytes());im=f.with_name('view.svg')
        assert im.is_file() and q['drc']['status']==q['lvs']['status']=='passed'
        area=q['outline']['details']['area_um2']
        docs.append(f'<div><img src="{im.as_uri()}"><p>{area:.6f}'.rstrip('0').rstrip('.')+' µm²　·　DRC ✓　LVS ✓</p></div>')
    assert len(docs)==3
    out=Path(tmp)/'preview.html'
    out.write_text('<!doctype html><meta charset="utf-8"><style>'+css+'</style><article><h1>XinBench　|　SRAM 版图交付<small>GPT-6.3 Astra　/　Max　·　FreePDK45</small></h1><section>'+''.join(docs)+'</section><footer>图形来自单次作答，按各自比例尺绘制。DRC 与 LVS 仅反映物理检查结果。</footer></article>')
    page.goto(out.as_uri(),timeout=120000)
    assert page.locator('img').evaluate_all('els=>els.every(e=>e.complete && e.naturalWidth>0)')
    page.locator('article').screenshot(path=str(root/'results/layouts.png'),timeout=120000)
    b.close()
