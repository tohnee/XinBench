"""Create a local release, then verify it byte-for-byte and replay without workspace paths."""
from pathlib import Path
import sys,os,hashlib,subprocess,tempfile,zipfile,json
here=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(k,reason):
    if not k:raise RuntimeError(reason)
def files():
    import json
    support=set(json.loads((here/'layout/external.json').read_bytes()))
    for root,dirs,fn in os.walk(here):
        dirs[:]=sorted(k for k in dirs if k not in ['.tool','.cache','.git','.venv','__pycache__','.pytest_cache','.ruff_cache'])
        for name in sorted(fn):
            if name in ['SHA256SUMS','.DS_Store'] or name.endswith(('.pyc','.part')):continue
            f=Path(root)/name
            if f.relative_to(here).as_posix() in {'layout/'+x for x in support}:continue
            check(not f.is_symlink() and f.is_file() and name not in ['.env','auth.json','credentials.json'],'unexpected file '+str(f))
            yield f
def inventory():return ''.join(f'{sha(f)}  {f.relative_to(here).as_posix()}\n' for f in files())
def verify():
    x=inventory()
    check((here/'SHA256SUMS').read_text()==x,'file missing, added or changed')
    print('sha256',len(x.splitlines()),'files validated')
def release():
    out=here.parent/'output';out.mkdir(exist_ok=True)
    name='XinBench-1.0-Public'
    p=out/(name+'.zip')
    (here/'SHA256SUMS').write_text(inventory())
    verify()
    temp=out/(name+'.zip.part')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for f in [*files(),here/'SHA256SUMS']:z.write(f,arcname='XinBench/'+str(f.relative_to(here)))
    with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(temp) as z:
        check(z.testzip() is None,'CRC')
        z.extractall(tmp)
        wd=Path(tmp)/'XinBench'
        env={k:v for k,v in os.environ.items() if k in ['LANG','HOME','PATH','TMPDIR']}
        for args in [['release.py','--verify'],['recount.py','--check'],['-m','unittest','discover','-s','tests'],['upstream/bundle.py'],['challenge/independent.py'],['-IBS','portable/replay.py','--lexical']]:
            subprocess.run([sys.executable,'-B',*args],cwd=wd,check=True,env=env,timeout=360)
        py=here.parent/'dram-bench/.venv/bin/python'
        if py.exists():
            for args in [['upstream/layout_score.py'],['portable/selftest.py']]:
                subprocess.run([py,'-IBS',*args],cwd=wd,check=True,env=env,timeout=450)
        print('offline replay passed',len(z.namelist()))
    temp.replace(p)
    (out/(name+'.zip.sha256')).write_text(sha(p)+'  '+p.name+'\n')
    print(p,sha(p),p.stat().st_size)
if __name__=='__main__':
    if sys.argv[1:]==['--build']:release()
    elif sys.argv[1:]==['--verify']:verify()
    else:raise ValueError('--verify for original release or --build for a new local package')
