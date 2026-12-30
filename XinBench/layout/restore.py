"""Recreate 42 external support files from five pinned originals. No simulation."""
import tomllib,hashlib,subprocess,shutil,json
from pathlib import Path
from urllib.request import urlopen
from argparse import ArgumentParser
D=Path(__file__).resolve().parent
models='https://raw.githubusercontent.com/VLSIDA/OpenRAM/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/models/tran_models/models_nom/'
tech='https://raw.githubusercontent.com/rjordans/freepdk45-open-pdks/784b1a483a5f4de362d6f3629378de1199453f3c/freepdk45/libs.tech/magic/freepdk45.tech'
def checked(b,h):
    if hashlib.sha256(b).hexdigest()!=h:raise ValueError('Unexpected source bytes')
    return b
def read(url):
    if shutil.which('curl'):
        return subprocess.check_output(['curl','-q','--proto','=https','--proto-redir','=https','--fail','--silent','--show-error','--location','--retry','2','--max-time','100',url])
    with urlopen(url,timeout=100)as f:return f.read(2000000)
def magic():
    t=checked(read(tech),'f6d8f7936f449cec8d19068881cccf1f79773a07dad2abee4dcb68c33b3a538e').decode()
    for change in tomllib.loads((D/'pdk.toml').read_text())['profiles']['magic-vtg']['files']['freepdk45.tech']['replace']:
        if t.count(change['old'])!=1:raise ValueError('Magic rules drift')
        t=t.replace(change['old'],change['new'])
    k='  calma M10_TEXT 29 2\n\n'
    if t.count(k)!=1:raise ValueError('Unexpected layer table')
    return t.encode(),t.replace(k,k+'\n  ignore ICLAYOUT_IGNORED\n  calma ICLAYOUT_IGNORED 6,7,8,230,239 0\n').encode()
def restore(dest,fetch):
    entries=json.loads((D/'external.json').read_bytes());cached={}
    for name,sha in entries.items():
        p=dest/name
        if p.is_symlink()or not p.resolve().is_relative_to(dest.resolve()):raise ValueError('Invalid target')
        if not p.exists():
            if not fetch:raise FileNotFoundError(name)
            if p.suffix=='.tech':
                if 'magic'not in cached:cached['magic']=magic()
                b=cached['magic']['/rc/'in name]
            elif p.name in ('NMOS_VTG.inc','NMOS_VTL.inc','PMOS_VTG.inc','PMOS_VTL.inc'):
                if p.name not in cached:cached[p.name]=read(models+p.name)
                b=cached[p.name]
            else:raise ValueError('Unknown dependency')
            checked(b,sha);p.parent.mkdir(exist_ok=True,parents=True)
            with p.open('xb')as out:out.write(b)
        checked(p.read_bytes(),sha)
    print('Verified',len(entries),'layout support files')
if __name__=='__main__':
    p=ArgumentParser(description=__doc__);p.add_argument('--fetch',action='store_true');p.add_argument('--dest',type=Path,default=D)
    a=p.parse_args();restore(a.dest,a.fetch)
