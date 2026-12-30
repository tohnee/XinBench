"""Standalone offline core exam. Never calls a provider or executes model output."""
import argparse,sys
from registry import *
from engine.grade import assess
from recount import count
from exact_guard import checked
def cases():
    return {r['id']:r for _,rows in registry().values() for r in rows}
def export():
    return b''.join(pack({k:r[k]for k in ('id','prompt')})+b'\n'for r in cases().values())
def score(lines):
    data=cases();seen={}
    for line in lines:
        require(len(line)<=1048576,'line too long')
        x=parse(line)
        require(type(x)==dict and set(x)=={'id','answer'} and isinstance(x['id'],str) and isinstance(x['answer'],str),'expected id and raw answer string')
        i=x['id'];require(i in data and i not in seen,'unexpected or duplicate ID')
        seen[i]=x['answer']
    rows=[]
    for i,r in data.items():
        s=checked(assess,r,seen[i]) if i in seen else dict(passed=None,reason='missing',quality=None)
        rows.append(dict(s,id=i,kind=r['kind'],family=r['family'],exact_or_optimal=s.get('optimal',s['passed'])))
    return dict(version='XinBench 2.0',mode='offline scores only',summary=count(rows),rows=rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();s=p.add_mutually_exclusive_group(required=True)
    s.add_argument('--export',action='store_true');s.add_argument('--score',type=Path)
    a=p.parse_args()
    if a.export:sys.stdout.buffer.write(export())
    else:
        with a.score.open('rb') as stream:print(json.dumps(score(stream),ensure_ascii=False,indent=2))
