"""Standalone validation of all 13 past submissions, no EDA or external worktree."""
import sys,zipfile,io,tempfile,subprocess,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from archive.audit import verify
from engine.common import *
def check():
    ids=verify();s=ROOT/'silicon'
    v1=ROOT/'archive/XinBench-1.0.zip';nb=0
    with zipfile.ZipFile(v1)as a,zipfile.ZipFile(io.BytesIO(a.read('XinBench/upstream/inputs.zip')))as src:
        locks=parse(a.read('XinBench/original/source-lock.json'))['local_files']
        for k,z in ids.items():
            if z['stage']!='00-sil':continue
            nb+=1
            prefix='SiliconBench/tasks/'+k+'/'
            m=read(s/'inputs'/(k+'.json'))
            tree={'vault/v3/si/'+p[len('SiliconBench/'):]:sha(src.read(p))for p in src.namelist() if p.startswith(prefix)}
            require(sha(tree)==m['task_tree_sha256']and all(locks[n]==v for n,v in tree.items()),k+' tree')
            require(m['harness_sha256']==sha(src.read(prefix+'tests/test.sh')))
            r=parse(a.read('XinBench/results/00-sil/'+k+'/receipt.json'))
            require(m['answer_sha256']==sha(r['answer'].encode())==z['answer'])
            edits={};issues=[]
            for fn,replacements in parse(r['answer']).items():
                require(not fn.startswith('/')and not set(fn.split('/'))&{'','..','.git','.'}and chr(92)not in fn)
                if isinstance(replacements,str):edits[fn]=replacements;continue
                buf=src.read(prefix+'environment/public/'+fn).decode().replace('\r\n','\n')
                for j,p in enumerate(replacements,1):
                    require(set(p)=={'old','new'} and p['old'])
                    count=buf.count(p['old'])
                    if count!=1:
                        issues.append((fn,j,count,sha(p['old'].encode())));break
                    buf=buf.replace(p['old'],p['new'],1)
                edits[fn]=buf
            if issues:
                require(k=='case_25018' and issues==[(m['file'],2,0,m['old_sha256'])]and m['contract']=='invalid_unique_match')
            else:require(sha(edits)==m['edits_sha256'] and len(edits)==m['edit_count'],k+' edit')
            orig=src.read(prefix+'tests/private/grader/run.py')
            for f in (s/'records'/k).glob('*.json'):
                rec=read(f);require(rec['task_tree_sha256']==m['task_tree_sha256'] and rec['harness_sha256']==m['harness_sha256'])
                if 'grader_sha256'not in rec:continue
                require(sha(orig)==rec['original_grader_sha256'])
                lines=orig.splitlines(keepends=True)
                for i,old,new in rec['timeouts']:
                    require(rec['profile']=='extended' and new>old and f'timeout={old}'.encode() in lines[i-1])
                    lines[i-1]=lines[i-1].replace(f'timeout={old}'.encode(),f'timeout={new}'.encode(),1)
                require(sha(b''.join(lines))==rec['grader_sha256'])
        require(nb==8)
        with tempfile.TemporaryDirectory(prefix='xb2audit-')as d:
            dest=Path(d)/'XinBench2/commercial';dest.mkdir(parents=True)
            for f in (ROOT/'commercial').iterdir():
                if f.suffix=='.json'or f.name in ('lab.py','summarize.py'):shutil.copyfile(f,dest/f.name)
            for name in a.namelist():
                if name.startswith(('XinBench/portable/dataset/','XinBench/results/00-commercial/'))or name=='XinBench/portable/lock.json':
                    require('..'not in Path(name).parts and not name.startswith('/'))
                    a.extract(name,d)
            subprocess.run([sys.executable,'-IBS','summarize.py','--check'],cwd=dest,check=True,timeout=180)
    print('13 archived submissions checked. Unique replacement and timeouts verified offline.')
if __name__=='__main__':check()
