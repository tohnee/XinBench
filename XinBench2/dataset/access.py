"""Observe publicly visible download controls using an empty browser profile."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import json,datetime
d=Path(__file__).resolve().parent
m=json.loads((d/'manifest.json').read_text())
def check(b,k):
    ctx=b.new_context(accept_downloads=True)
    try:
        p=ctx.new_page();found=[];p.on('download',lambda obj:found.append(obj));p.goto(m[k]['public'],wait_until='domcontentloaded',timeout=70000)
        p.get_by_text(m[k]['name'],exact=True).first.wait_for(timeout=50000)
        p.get_by_text('数据文件',exact=True).first.click(timeout=12000)
        name={'sem':'2021ZD0110801-002 晶圆缺陷数据集','gaa':'11-8 英寸GAA SRAM 原型电路集成研制数据','nand':'2023YFB4402500-004 新结构的3D NAND阵列数据集'}[k]
        main=p.get_by_text(name,exact=True).first
        main.dblclick(timeout=10000)
        for child in {'gaa':['2-原始数据'],'sem':['晶圆缺陷分类数据集'],'nand':['3D NAND阵列开发','电学性能']}[k]:
            p.get_by_text(child,exact=True).first.dblclick(timeout=12000)
        p.wait_for_timeout(2200)
        csv=p.get_by_text(next(iter(m[k]['required'])),exact=True)
        if csv.count():
            csv.first.hover(timeout=6000)
            csv.first.dblclick(timeout=6000)
            p.wait_for_timeout(2800)
        print('buttons',p.locator('[title]').evaluate_all("els=>els.map(e=>e.title).filter(t=>/下载|预览|查看|数据文件/.test(t)).slice(0,20)"),flush=True)
        t=p.locator('body').inner_text()
        def cut(u):return [s[:80] for s in u.splitlines() if any(w in s for w in ['下载','登录','共享','注册','获取数据','申请数据','预览'])]
        print(t[t.rfind("数据文件"):][:630],flush=True)
        print(p.locator('button').all_text_contents()[:20],flush=True)
        r=dict(selected=next(iter(m[k]['required'])),url=m[k]['public'],checked=datetime.datetime.now(datetime.timezone.utc).isoformat(),before=cut(t))
        for s in ['下载数据','数据下载','立即下载','下载','获取数据','在线下载']:
            obj=p.get_by_text(s,exact=True)
            if obj.count() and obj.first.is_visible():
                obj.first.click(timeout=6000);p.wait_for_timeout(1800)
                r.update(action=s,after=cut(p.locator('body').inner_text()),location=p.url.split('?')[0])
                break
        if found:
            folder=Path('/private/tmp/xb2raw/public')/k
            folder.mkdir(parents=True,exist_ok=True)
            for obj in found:
                if obj.suggested_filename in m[k]['required']:
                    obj.save_as(folder/obj.suggested_filename)
        r.update(download_count=len(found),cart=p.get_by_text('加入购物车',exact=True).count(),location=p.url.split('?')[0])
        print(k,r,flush=True)
        (d/(k+'-web.json')).write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    finally:ctx.close()
if __name__=='__main__':
    with sync_playwright() as pl:
        b=pl.chromium.launch(channel='chrome',chromium_sandbox=True,headless=True)
        for k in ('sem','gaa','nand'):
            try:check(b,k)
            except Exception as e:print(k,str(e)[:350],flush=True)
        b.close()
