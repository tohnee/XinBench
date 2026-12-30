"""Read publicly published 3D NAND FIGs through ScienceDB's visible download controls."""
from pathlib import Path
import hashlib,re,shutil,os
from playwright.sync_api import sync_playwright,TimeoutError as PlaywrightTimeout
ROOT=Path(__file__).resolve().parent
out=ROOT/'raw'
out.mkdir(exist_ok=True)
URL='https://www.scidb.cn/detail?dataSetId=69ddb9b76fd14b20a5e3740a7b37190b'
NAMES=['Layer_Error_Cl_TLC.fig','Layer_Error_Cl_SLC.fig','Data_Pattern_Cl.fig','Data_Pattern_Ta.fig','YMTC_Fluent_Cl.fig','YMTC_Fluent_Ta.fig','Bit_Error_Map_TLC_Before.fig','Bit_Error_Map_Cl_TLC.fig','Bit_Error_Map_Cl_TLC_1.fig']
def main():
    chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    hold=ROOT/'.cache'/'downloads'
    hold.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pl:
        b=pl.chromium.launch(executable_path=chrome if Path(chrome).is_file() else None,headless=True,chromium_sandbox=True,downloads_path=hold)
        ctx=b.new_context(accept_downloads=True)
        p=ctx.new_page()
        p.goto(URL,wait_until='domcontentloaded',timeout=100000)
        p.get_by_text('数据文件下载',exact=True).first.scroll_into_view_if_needed(timeout=70000)
        p.get_by_text(NAMES[0],exact=True).first.wait_for(timeout=50000)
        text=p.locator('body').inner_text()
        assert 'CC BY 4.0' in text and 'PUBLIC' in text
        checksums=dict(re.findall(r'([\w]+\.fig)\nMD5:([0-9a-f]{32})',text))
        print('Files:',len(checksums),flush=True)
        for name in NAMES:
            assert name in checksums
            dest=out/name
            if dest.exists() and hashlib.md5(dest.read_bytes()).hexdigest()==checksums[name]:continue
            entry=p.get_by_text(name,exact=True).first
            entry.hover(timeout=20000)
            for depth in [4,5,6]:
                row=entry.locator('xpath='+'/'.join(['..']*depth))
                if row.inner_text().count('.fig')!=1:break
                down=row.locator('.mdi-download:visible')
                if down.count()!=1:continue
                print('Clicking',name,flush=True)
                down.click(timeout=5000)
                for _ in range(150):
                    p.wait_for_timeout(600)
                    for src in hold.glob('*'):
                        if src.is_file() and hashlib.md5(src.read_bytes()).hexdigest()==checksums[name]:
                            shutil.copyfile(src,dest)
                            break
                    if dest.exists() and hashlib.md5(dest.read_bytes()).hexdigest()==checksums[name]:break
                if not dest.exists() or hashlib.md5(dest.read_bytes()).hexdigest()!=checksums[name]:
                    raise ValueError('No matching file downloaded')
                print(name,dest.stat().st_size,flush=True)
                break
            if not dest.exists():raise ValueError('No public download on row')
        b.close()
if __name__=='__main__':main()
