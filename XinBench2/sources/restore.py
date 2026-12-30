"""Explicitly download eight upstream tables for source-level reruns. No model or account required."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen
import os,json,sys,tempfile,subprocess,shutil
from argparse import ArgumentParser
D=Path(__file__).resolve().parent
def tables():
    found={}
    for group,repo,rev in [('hardware','CMU-SAFARI/HBM-Power','4642c61f856cbd9d5d3f37d56214e5dbfa663703'),('sem','JShi12/sem-wafer-defects','f47c564069af56c6e758c2927186cd904094222b')]:
        prefix='https://raw.githubusercontent.com/'+repo+'/'+rev+'/'
        for name,rec in json.loads((D/(group+'.json')).read_bytes()).items():
            if group=='hardware' and not name.startswith('bank_'):continue
            if not (name.replace('_','').isalnum() and rec['url'].startswith(prefix) and rec['url'].endswith('.csv')):
                raise ValueError('invalid source '+name)
            found[name+'.csv']=rec
    if len(found)!=8:raise ValueError('unexpected upstream inventory')
    return found
def download(url):
    if shutil.which('curl'):
        return subprocess.check_output(['curl','-q','--proto','=https','--proto-redir','=https',
                     '--fail','--silent','--show-error','--location','--retry','2','--max-time','120','--max-filesize','12582912',url])
    with urlopen(url,timeout=120) as f:return f.read(12582913)
def verify(f,b,r):
    if sha256(b).hexdigest()!=r['sha256']:raise ValueError('SHA-256 mismatch for '+f.name)
def restore(dest,fetch):
    dest.mkdir(parents=True,exist_ok=True)
    for name,r in tables().items():
        f=dest/name
        if f.is_symlink():raise ValueError('refusing symlink '+name)
        if f.exists():verify(f,f.read_bytes(),r)
        else:
            if not fetch:raise FileNotFoundError('Run python3 -B sources/restore.py --fetch to obtain '+name)
            data=download(r['url']);verify(f,data,r)
            with f.open('xb')as out:out.write(data)
        print('SHA256 OK',name,flush=True)
if __name__=='__main__':
    p=ArgumentParser(description=__doc__);p.add_argument('--fetch',action='store_true');p.add_argument('--dest',type=Path,default=D)
    opts=p.parse_args();restore(opts.dest,opts.fetch)
