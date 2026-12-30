"""Read two pinned public HBM-Power data files as inert CSV; no raw files written."""
from collections import defaultdict
from decimal import Decimal
from statistics import median
from pathlib import Path
from hashlib import sha256
import json, subprocess, csv, sys
ROOT=Path(__file__).resolve().parent
REV='4642c61f856cbd9d5d3f37d56214e5dbfa663703'
API='https://api.github.com/repos/CMU-SAFARI/HBM-Power/contents/data/'
FILES=['beat_pattern_combined_measurements.csv','bitflip_measurements.csv']
def read(name):
    b=subprocess.check_output(['curl','--compressed','--http1.1','--max-time','140','-fsSL','https://raw.githubusercontent.com/CMU-SAFARI/HBM-Power/'+REV+'/data/'+name])
    it=csv.reader(b.decode().splitlines())
    head=next(it);print(name,len(b),sha256(b).hexdigest(),head,flush=True)
    stats=[set()for _ in head]
    rows=defaultdict(dict)
    for row in it:
        for s,v in zip(stats,row):s.add(v)
        chip,loop,sample,*key,T,D,P=row
        z=rows[chip,loop,*key]
        if int(sample)in z:raise RuntimeError('duplicate sample')
        z[int(sample)]=tuple(map(Decimal,(D,P,T)))
    for k,v in zip(head,stats):print(k,len(v),sorted(v)[:15],flush=True)
    print('groups',len(rows),'length',set(map(len,rows.values())),flush=True)
    small={}
    for key,z in rows.items():
        if len(z)==91:small['|'.join(key)]=[[round(median(z[i][m] for i in range(a,a+21)))for m in (0,1)] for a in (10,38,70)]
    return dict(sha256=sha256(b).hexdigest(),rows=small)
PINS=['bc4ba85a7f64461306ff8d59ef68e40ce3af244ebd200ec442a980dd8ecff175','541b1a2c8290aa3b14a207bc58e6cfd1c512153088a8438bebfff46bb181495a']
def derive(data):
    if [d['sha256']for d in data]!=PINS:raise RuntimeError('raw digest mismatch')
    a,b=(d['rows']for d in data)
    def aggregate(tab,keys,time):
        vals=[tab[k][time]for k in keys]
        if min(min(r)for r in vals)<=0:raise RuntimeError('missing')
        return [sum(v)//len(v)for v in zip(*vals)]
    out=[]
    for t in range(3):
        beat=[[aggregate(a,[f'{c}|max_power_loop|{k:b}|{j}' for c in range(4,20)],t)for j in [0,1]]
              for k in [0,1,2,3,4,5,7,8,9,10,11,12]]
        grid=[aggregate(b,[f'{c}|max_power|{k}' for c in range(12*t,12*t+12)],t)for k in range(2,65,2)]
        out.append(dict(BEAT=beat,GRID=grid))
    return out
def save(data,write):
    out=derive(data)
    for name,v in [('public',out[:2]),('hidden',out[2])]:
        p=ROOT/(name+'.json')
        raw=(json.dumps(v,separators=(',',':'))+chr(10)).encode()
        if write:p.write_bytes(raw)
        if raw!=p.read_bytes():raise RuntimeError('derived data mismatch')
        print(name,sha256(raw).hexdigest())
if __name__=='__main__':save([read(n)for n in FILES],False)
