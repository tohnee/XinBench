"""Build locally only. Validate both archives in a clean directory before publishing locally."""
from pathlib import Path
import sys,tempfile,zipfile,subprocess,json,os,hashlib,shutil
from engine.common import ROOT,sha,read,require
OUT=ROOT.parent/'output'
SKIP={'.git','.tool','.work','.venv','.pytest_cache','.ruff_cache','.cache','__pycache__'}
def walk():
    from sources.restore import tables
    external=tables()
    for path,dirs,fn in os.walk(ROOT):
        dirs[:]=sorted(d for d in dirs if d not in SKIP)
        for name in sorted(fn):
            if name in ('.DS_Store','.gitignore','SHA256SUMS') or name.endswith(('.pyc','.part'))or '.tmp-'in name:continue
            p=Path(path)/name
            if p.parent==ROOT/'sources' and name in external:continue
            require(p.is_file()and not p.is_symlink()and not name.startswith('.') and name not in ['auth.json','credentials.json'],'unexpected file '+str(p))
            yield p
def inventory():
    return ''.join(sha(p.read_bytes())+'  '+p.relative_to(ROOT).as_posix()+'\n'for p in walk())
def verify():
    x=inventory();require((ROOT/'SHA256SUMS').read_text()==x,'file set or bytes changed')
    print(len(x.splitlines()),'files checked',flush=True)
def finish(t,p):
    with zipfile.ZipFile(t)as z:
        require(z.testzip()is None and len(z.namelist())==len(set(z.namelist())))
    digest=hashlib.sha256(t.read_bytes()).hexdigest();os.replace(t,p)
    p.with_suffix('.zip.sha256').write_text(digest+'  '+p.name+'\n')
    print(p.name,p.stat().st_size,digest,flush=True)
def paper():
    OUT.mkdir(exist_ok=True)
    p=OUT/'XinBench-2.0-Exam36.zip';t=p.with_suffix('.zip.part')
    text="""# XinBench 2.0 · 新增卷

public.jsonl 是 26 个独立文本题，lab/public.jsonl 是 6 个图像题和 4 个电学读回题。每次只展示当前行的 prompt 和对应图像。专项图片相对路径以 lab/ 为基准，按 images 中的顺序逐一提供原图。禁止外部工具、文件或网络检索。独立空会话单轮作答，每题 1,800 秒，按题面要求仅返回一个 JSON 数组，不附加解释。交付评分方时每卷分开，每行是 id 与 answer 两个字段，answer 保持模型原输出的字符串。

引用说明　图像来自 P.-M. Coulon, University of Bath, DOI 10.15125/BATH-00726, CC BY 4.0，作者归档 TIFF 经像素不变的 PNG 转码。实验数值来自严强 ScienceDB 10.57760/sciencedb.space.02792（CC BY 4.0）、Kofler 和 Hasić 的 Carinthia-S（CC BY 4.0）与 Jing Shi 量测、Shen 等 ESDED（CC BY 4.0）、OpenYield、HBM-Power 及 Salami 等 BRAM 读回。表格经过计数、重采样、舍入或筛选。许可不随材料合并，供本地评审。完整来源清单由测评方保管。
"""
    from exam import export
    from lab.score import export as lab_export
    # Derive the public projection from the seals. Hashes bind both filenames and bytes.
    payload={'public.jsonl':export(),'lab/public.jsonl':lab_export()}
    for name,b in payload.items():
        require((ROOT/name).read_bytes()==b,'public exam drift: '+name)
    for raw in payload['lab/public.jsonl'].splitlines():
        for im in json.loads(raw)['images']:
            expect=im['sha256']
            require(set(im)=={'file','sha256'} and im['file']=='inputs/'+expect+'.png')
            key='lab/'+im['file'];b=(ROOT/key).read_bytes()
            require(sha(b)==expect and key not in payload)
            payload[key]=b
    require(len(payload)==12)
    with zipfile.ZipFile(t,'w',zipfile.ZIP_DEFLATED)as z:
        for name,b in [('README.md',text.encode()),*sorted(payload.items())]:
            z.writestr(zipfile.ZipInfo('Exam36/'+name,(2026,12,30,0,0,0)),b,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(t)as z:
        ids=set();pics=set()
        for folder,n in [('Exam36/',26),('Exam36/lab/',10)]:
            L=z.read(folder+'public.jsonl').splitlines();require(len(L)==n)
            for v in L:
                d=json.loads(v);require(set(d)==({'id','prompt'} if n==26 else {'id','prompt','images'}));ids.add(d['id'])
                for a in d.get('images',[]):
                    require(sha(z.read(folder+a['file']))==a['sha256']);pics.add(a['file'])
        require(len(ids)==36 and len(pics)==10 and len(z.namelist())==13)
    finish(t,p)
def archive():
    OUT.mkdir(exist_ok=True)
    p=OUT/'XinBench-2.0-Public.zip';t=p.with_suffix('.zip.part')
    subprocess.run([sys.executable,'-B','publish.py','--check'],cwd=ROOT,check=True)
    (ROOT/'SHA256SUMS').write_text(inventory());verify()
    with zipfile.ZipFile(t,'w',zipfile.ZIP_DEFLATED,compresslevel=5)as z:
        for f in [*walk(),ROOT/'SHA256SUMS']:z.write(f,'XinBench2/'+f.relative_to(ROOT).as_posix())
    with tempfile.TemporaryDirectory(prefix='xb2-final-')as d,zipfile.ZipFile(t)as f:
        f.extractall(d);path=Path(d)/'XinBench2'
        env={k:v for k,v in os.environ.items()if k in ('PATH','HOME','LANG','TMPDIR')}
        for args in [('release.py','--verify'),('verify_all.py','--public'),('release.py','--verify')]:
            subprocess.run([sys.executable,'-B',*args],cwd=path,check=True,env=env,timeout=1800)
    verify();finish(t,p);paper()
if __name__=='__main__':
    if sys.argv[1:]==['--verify']:verify()
    elif sys.argv[1:]==['--paper']:paper()
    elif sys.argv[1:]==['--build']:archive()
    else:print('release.py --verify | --paper | --build')
