"""Offline arithmetic over published measurements. Never unpickle or execute upstream data."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from itertools import combinations
from collections import Counter, defaultdict
from decimal import Decimal
from statistics import median
import json, csv, argparse

HERE=Path(__file__).resolve().parent
REF=HERE.parents[1]/'XinBench2'
BR=HERE.parents[1]/'private-xinbench/BRAM-original/56b34b8b25097fbe9cbcf58b279a218d37e5362c.zip'
def need(ok):
    if not ok:raise RuntimeError('unexpected source or counts')
def digest(p):return sha256(p.read_bytes()).hexdigest()
def pack(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()

def bram(z,board,mv,expected):
    file,=[n for n in z.namelist() if n.endswith(f'/{board}-0.{mv//10}.bin')]
    b=z.read(file)
    need(b[::4]==b[2::4] and b[1::4]==b[3::4])
    need(len(b)==4096*(890 if board=='KC705B' else 2060))
    r=defaultdict(list)
    for i,x in enumerate(bytes.fromhex(b.decode())[::2]):
        if x!=255:r[i//1024].extend((i%1024,k) for k in range(8) if not x>>k&1)
    need(sum(map(len,r.values()))==expected)
    return r

def repair(bits):
    # Minimum residual bit reports after r logical word groups and c lane spares.
    table=[]
    for c in range(3):
        res=[]
        for lanes in combinations(range(8),c):
            cnt=Counter(i//32 for i,k in bits if k not in lanes)
            values=sorted(cnt.values(),reverse=True)
            res.append([sum(values[r:])for r in range(5)])
        table+=list(map(min,zip(*res)))
    return table
def routing(words,ids):
    # 16 interleaved code blocks per pair; count excess and stranded reports.
    H=[Counter((i//64)^(k*3%16) for i,k in words[j]) for j in ids]
    def cost(x,y,d):
        res=0
        for n in range(16):
            m=x[n]+y[(n-d)%16]
            if m>2:res+=24+3*m+2*(m-2)**2
        return res
    return [[ [cost(x,y,d) for d in [0,3,7,11]] for y in H[8:]]for x in H[:8]]

def nand_tlc(points):
    rows=[Counter() for _ in range(16)]
    for l,c in points:rows[(l-1)//8][(c-20000)//256]+=1
    return [[sum(40+4*(n-t)**2+n for n in line.values() if n>t)for t in (2,4,6,9)]for line in rows]
def nand_slc(points):
    grid=[[0]*16 for _ in range(16)]
    for l,c in points:
        if 10000<=c<47457:grid[(l-1)//8][(c-10000)*16//37457]+=1
    return grid

def measurements(path):
    samples=defaultdict(dict)
    with path.open()as f:
        for r in csv.DictReader(f):
            col=r['bank_offset'] if 'bank_offset'in r else r['bankgroup_0']+r['bankgroup_1']
            idx=(int(r['chip_id']),col);j=int(r['sample_id'])
            need(j not in samples[idx])
            samples[idx][j]=[Decimal(r[k])for k in ('idd','ipp','temperature')]
    need(all(set(v)==set(range(91)) for v in samples.values()))
    return samples
def rail(samples,ids,a):
    return [[[round(median(samples[i,str(col)][j][k]for j in range(a,a+29)))for k in (0,1)]
             for col in range(4)] for i in ids]
def trims(samples,holdout):
    # Each entry is an early temperature flag, small ramp flag, late rail drift pair.
    result=[]
    for key in sorted(samples):
        i,g=key
        if (i%3==2)!=holdout:continue
        r=samples[key]
        x=[median(r[j][k] for j in range(4,9))for k in range(3)]
        y=[sorted(r[j][k]for j in range(61,91))[26]for k in (0,1)]
        result.append([int(x[2]>=75),int(r[6][0]-r[1][0]<75),round(y[0]-x[0]),round(y[1]-x[1])])
    return result

def derive(ref,br):
    pins={}
    bm=json.loads((ref/'sramraw/manifest.json').read_bytes())
    need(digest(br)==bm['sha256']=='595d29b7a8bc6dbe3cf9f958c90ec02521b8148fd6ff3345b6e09f68512dd461')
    pins['BRAM ZIP']=digest(br)
    with ZipFile(br)as z:
        u,v=[bram(z,'VC707',*p)for p in [(550,3760),(540,11853)]]
        x,y=[bram(z,'KC705B',*p)for p in [(540,345),(530,1137)]]
    chipids=[i for i in range(36)if i%3!=2][:16]
    vc=sorted(u,key=lambda i:(-len(u[i]),i))[:10]
    kc=sorted(x,key=lambda i:(-len(x[i]),i))[:16]
    # Alternate strong and weak logical banks between ports.
    kc=kc[::2]+kc[1::2]
    tlc=json.loads((ref/'nand/observed.json').read_bytes())
    slc=json.loads((ref/'nand/fullSLC/observed.json').read_bytes())
    m=json.loads((ref/'nand/fullSLC/manifest.json').read_bytes())
    for name,rec in m.items():
        if 'Bit_Error_Map_Cl_'in name:
            p=ref/'nand/fullSLC'/name;need(digest(p)==rec['sha256']);pins[p.name]=digest(p)
    for p in ['nand/observed.json','nand/fullSLC/observed.json']:pins[p]=digest(ref/p)
    h=json.loads((ref/'sources/hardware.json').read_bytes());streams=[]
    for name in ('bank_offset_measurements','bank_group_measurements'):
        path=ref/'sources'/(name+'.csv');need(digest(path)==h[name]['sha256'])
        pins[path.name]=digest(path);streams.append(measurements(path))
    offset,group=streams
    result=[{'VC707':vc,'KC705B':kc,'HBM':chipids,'sources':pins}]
    for hidden,suffix in enumerate(['','_1']):
        data={'BIRA':[repair(raw[i])for raw in [[u,v][hidden]] for i in vc],
              'PAIR':routing([x,y][hidden],kc),
              'CODE':nand_tlc(tlc['Bit_Error_Map_Cl_TLC'+suffix]),
              'SPARE':nand_slc(slc['Bit_Error_Map_Cl_SLC'+suffix+'.fig']['points']),
              'RAIL':rail(offset,chipids,[11,62][hidden]),
              'TRIM':trims(group,bool(hidden))}
        need(sum(map(sum,data['SPARE']))==[481,452][hidden])
        result.append(data)
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--ref',type=Path,default=REF)
    ap.add_argument('--bram',type=Path,default=BR);ap.add_argument('--write',action='store_true');args=ap.parse_args()
    for name,obj in zip(('sources','public','holdout'),derive(args.ref,args.bram),strict=True):
        p=HERE/(name+'.json')
        if args.write:p.write_bytes(pack(obj))
        need(p.read_bytes()==pack(obj));print(name,digest(p))
