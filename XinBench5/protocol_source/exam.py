"""Construct a local-only clean exam. No answers, test bundles, credentials or holdout files."""
from core import *
from collections import Counter
def build():
    os.umask(0o077)
    cards=[]
    for s in TARGETS:
        lock=validate(s)
        for t,r in zip(tasks(s),lock['contract']['inputs'],strict=True):
            check(t['id']==r['id'] and key(t)==r['prompt'],'exam identity')
            cards.append({k:t[k]for k in ['id','title','lane','prompt']})
    check(len(cards)==len({t['id']for t in cards})==len({key(t)for t in cards})==100,'exam size')
    d=PRIV/'exam'
    d.mkdir(mode=0o700,parents=True,exist_ok=True)
    b=''.join(pack(t)+'\n'for t in cards).encode()
    path=d/'main100.jsonl'
    if path.exists():check(path.read_bytes()==b,'exam drift')
    else:
        with path.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
    old=read(ROOT/'XinBench-public/publication/prior4.json')
    hist=set(sum(old.values(),[]))
    hist.update(t['prompt']for t in read(ROOT/'XinBench-public/output/XinBench-4.0/evidence.json'))
    digestset=set(map(key,cards));pool={r['prompt'] for r in adapter.index().values()}
    check(len(hist)==156 and len(hist & digestset)==41 and len(hist | digestset)==215,'history')
    check(len(hist|pool|digestset)==1116,'index')
    summary=dict(exam_sha256=sha(b),bytes=len(b),count=len(cards),historical_anchors=41,from_original=12,
        own_new=47,historical_selected=215,indexed=1116,unselected=len(pool-(hist|digestset)),
        snapshots={s:read(freeze_path(s))['sha256']for s in TARGETS})
    emit=HERE/'exam_manifest.json'
    if not emit.exists():put(emit,summary,True)
    check(read(emit)==summary,'manifest')
    print({k:v for k,v in summary.items() if k!='snapshots'})
if __name__=='__main__':build()
