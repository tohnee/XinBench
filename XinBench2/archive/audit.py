"""Offline integrity and exclusion inventory. Do not extract or execute submissions."""
from pathlib import Path
import zipfile,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.common import *
def verify():
    path=ROOT/'archive/XinBench-1.0.zip'
    require(sha(path.read_bytes())=='1117c476073d0de524672aff095c92e672758a7488115ce46440133129b4c1b6')
    rows={}
    with zipfile.ZipFile(path) as z:
        get=lambda n:parse(z.read('XinBench/'+n))
        for name in sorted(z.namelist()):
            if name.startswith('XinBench/data/') and name.endswith('/lock.json'):
                s=name.split('/')[2];l=get('data/'+s+'/lock.json');q=get('data/'+s+'/questions.json')
                require(sha(l['binding'])==l['digest'] and sha(q)==l['binding']['public'])
                for item in q:
                    i=item['id'];p='results/'+s+'/'+i+'/'
                    t=get(p+'ticket.json');r=get(p+'receipt.json')
                    require(i not in rows and i==t['id']==r['id'] and t['binding']==l['digest'])
                    require(sha(item['prompt'].encode())==t['prompt_sha256'] and sha(t)==r['ticket'])
                    digest=r.pop('receipt_sha256');require(sha(r)==digest)
                    if 'answer' in r:require(sha(r['answer'].encode())==r['answer_sha256'])
                    rows[i]=dict(stage=s,prompt=t['prompt_sha256'],answer=r.get('answer_sha256'),status=r['status'],receipt=digest)
    require(len(rows)==72 and len({v['prompt'] for v in rows.values()})==72)
    return rows
if __name__=='__main__':
    v=verify();out=ROOT/'archive/exclusions.json'
    if out.exists():require(v==read(out))
    else:write(out,v)
    print(len(v),'v1 excluded')
