"""Independent audit. No third-party packages, model calls or MATLAB runtime."""
from array import array
from collections import Counter
from fractions import Fraction as F
from itertools import combinations,product
from pathlib import Path
import hashlib, json, math, re, struct, sys, zlib
ROOT=Path(__file__).resolve().parent

def need(ok,label):
    if not ok:raise ValueError(label)
def mat(n,identity):
    raw=(ROOT/'raw'/n).read_bytes()
    need((len(raw),hashlib.sha256(raw).hexdigest(),hashlib.md5(raw).hexdigest())==
        tuple(identity[k] for k in ('bytes','sha256','md5')),n)
    need(raw[126:128]==b'IM','endianness')
    start=128;blocks=[]
    while start<len(raw):
        typ,size=struct.unpack_from('<II',raw,start)
        chunk=raw[start+8:start+8+size];start+=8+size
        need(typ==15,'unexpected compressed data type')
        blocks.append(zlib.decompress(chunk))
    need(len(blocks)==4,'MAT structure')
    return max(blocks,key=len)
def doubles(raw,count):
    # Cross-check exact published MAT v5 streams. Not a general FIG parser.
    tag=struct.pack('<II',9,8*count); pos=0
    while (pos:=raw.find(tag,pos))!=-1:
        a=array('d');pos+=8
        a.frombytes(raw[pos:pos+8*count])
        if sys.byteorder=='big':a.byteswap()
        yield a
        pos+=8*count
def audit_numeric():
    manifest=json.loads((ROOT/'manifest.json').read_text())
    rows=json.loads((ROOT/'observed.json').read_text())
    need(set(rows)=={n[:-4] for n in manifest} and len(rows)==9,'input roster')
    for name,identity in manifest.items():
        buf=mat(name,identity);y=rows[name[:-4]]
        if name.startswith('Bit'):
            reader=iter(doubles(buf,27457));actual=[]
            validx=array('d',range(20000,47457))
            for layer in range(128,0,-1):
                x=next(reader);v=next(reader)
                need(x==validx,'map x axis')
                for j,k in enumerate(v):
                    if not math.isnan(k):
                        need(k==layer,'map layer')
                        actual.append([layer,20000+j])
            need(next(reader,None) is None and actual==y,'map coordinates')
        elif name.startswith('Data'):
            tx,ty=list(doubles(buf,9));need(list(tx)==list(range(1,10)),'TLC index')
            vals=list(doubles(buf,4))
            slc=[vals[j+1] for j in range(len(vals)-1) if list(vals[j])==[10,11,12,13] and all(0<v<0.001 for v in vals[j+1])]
            need(len(slc)==1 and list(ty)+list(slc[0])==[v[1] for v in y],'cross sections')
            need([v[0] for v in y]==['111','011','001','000','010','110','100','101','random','0','1','5A','random'],'pattern labels')
        else:
            count=128 if name.startswith('Layer') else (1134 if '_Cl.' in name else 836)
            x,v=list(doubles(buf,count));scale=1 if count==128 else 1000
            need(list(x)==list(range(1,count+1)) and len(y)==count,'axis or length')
            need(all(abs(a*scale-b)<1e-8 for a,b in zip(v,y)),'measured values')
        print(name,len(y),'verified',flush=True)
        del buf
    return rows

def check_one(idx,prompt,d):
    rows=[l.split() for l in prompt.splitlines() if re.fullmatch(r'[0-9][0-9A-Za-z ]*',l)]
    vector=lambda a:[list(map(int,r)) for r in a]
    if idx==1:
        x=vector(rows)
        need(x==[[k,d['Layer_Error_Cl_SLC'][k-1],d['Layer_Error_Cl_TLC'][k-1]] for k in range(41,69)],'layer crop')
        a,b=[sum(r[z] for r in x) for z in (1,2)]
        clips={x[i][0]:tuple(sum(r[k] for r in x[i:i+4]) for k in [1,2]) for i in range(len(x)-3)}
        states=[]
        for i,r in clips.items():
            for gap in range(2,11):
                j=i+4+gap
                if j not in clips:continue
                c,e=(r[k]+clips[j][k] for k in [0,1])
                states.append((min(F(c,a),F(e,b)),F(c,a)+F(e,b),-i,-j,c,e))
        low,both,i,j,c,e=max(states)
        return [a,b,-i,-j,c,e,int(low*a*b),len(states)]
    if idx==2:
        need(len(rows)==13,'pattern count')
        for j,(i,m,p,c,t) in enumerate(rows):
            need(int(i)==j+1 and m==('TLC' if j<=8 else 'SLC') and p==d['Data_Pattern_Cl'][j][0],'pattern row')
            for v,s,suffix in [(c,10**9,'Cl'),(t,10**7,'Ta')]:
                need(int(v)==math.floor(d['Data_Pattern_'+suffix][j][1]*s+.5),'pattern scaling')
        distances=[[max(abs(int(x[q])-int(y[q])) for q in [3,4]) if x[1]==y[1] else 10**6 for y in rows] for x in rows]
        scores={}
        for mask in range(1<<13):
            if mask.bit_count()!=4:continue
            ids=tuple(i for i in range(13) if mask>>i&1)
            costs=[min(r[k] for k in ids) for r in distances]
            scores[max(costs),sum(costs),ids]=costs
        rad,total,ids=min(scores);costs=scores[rad,total,ids]
        labels=Counter(next(j for j in ids if r[j]==c) for r,c in zip(distances,costs))
        return [*(i+1 for i in ids),rad,total,*(labels[i] for i in ids),costs.index(rad)+1]
    if idx==3:
        x={l[0]+i:y for l in vector(rows) for i,y in enumerate(l[1:])}
        need(x=={t:d['YMTC_Fluent_Ta'][t-1] for t in range(94,188)},'Ta trace')
        opened=None;runs=[]
        for t,y in x.items():
            if opened is None and min(y,x.get(t-1,0))>=220:opened=t-1
            if opened is not None and max(y,x[t-1],x[t-2])<=100:
                runs.append((opened,t-3));opened=None
        if opened:runs.append((opened,187))
        args=[];seconds=total=0
        for start,end in runs:
            area=sum(y-210 for t,y in x.items() if start<=t<=end and y>210)
            args.extend([start,end,area]);seconds+=end-start+1;total+=area
        return [len(runs),*args,seconds,total]
    if idx==4:
        xy=vector(rows)
        need(xy==sorted([l,c-22720] for l,c in d['Bit_Error_Map_Cl_TLC'] if 22720<=c<22880),'map crop')
        n=len(xy);group=list(range(n))
        for i,j in combinations(range(n),2):
            if abs(xy[i][0]-xy[j][0])<4 and abs(xy[i][1]-xy[j][1])<3:
                group=[group[i] if k==group[j] else k for k in group]
        sizes=list(Counter(group).values())
        failures=[]
        for del_col in range(-1,160):
            counts=[[0]*5 for _ in range(8)];removed=0
            for l,c in xy:
                if c==del_col:removed+=1
                else:counts[(l-1)>>4][c>>5]+=1
            failures.append((sum(k>2 for r in counts for k in r),-removed,del_col))
        after,neg,chosen=min(failures[1:])
        return [n,len(sizes),sizes.count(1),max(sizes),failures[0][0],chosen,-neg,after]
    if idx==5:
        x=vector(rows);need(len(x)==26,'bin count')
        costs=[]
        for i,r in enumerate(x):
            p,a,b=[{(l,u) for l,u in d['Bit_Error_Map_'+s] if 20000+1024*i<=u<20000+1024*(i+1)}
                   for s in ('TLC_Before','Cl_TLC','Cl_TLC_1')]
            need(r==[i,len(p),len(a),len(b),len(a.intersection(b))],'overlap bins')
            costs.append(len(a.union(b))+3*len(p))
        scores=[]
        for widths in product(range(4,10),repeat=4):
            if sum(widths)!=len(costs):continue
            ends=[sum(widths[:i]) for i in range(1,5)]
            loads=[sum(costs[b-a:b]) for a,b in zip(widths,ends)]
            scores.append((max(loads),sum(v**2 for v in loads),ends[:-1],loads))
        best,s,cuts,loads=min(scores)
        return [*cuts,*loads,sum(row[0]==best for row in scores),len(scores)]
    if idx==6:
        x=vector(rows);need(x==[[t,d['YMTC_Fluent_Cl'][t-1]] for t in list(range(20,1101,40))+[1134]],'Cl trace')
        edges={}
        for i,(t,y) in enumerate(x):
            allowed=[]
            for j,(u,h) in enumerate(x[i+1:],i+1):
                if all(abs(F(h-y,u-t)*(s-t)+y-z)<=F(1,2) for s,z in x[i+1:j]):allowed.append(j)
            edges[i]=allowed
        levels=[(0,)]
        while all(p[-1]!=len(x)-1 for p in levels):
            levels=[(*p,n) for p in levels for n in edges[p[-1]]]
        valid=[p for p in levels if p[-1]==len(x)-1]
        return [sum(map(len,edges.values())),len(valid[0]),len(valid),*(x[j][0] for j in min(valid))]
    raise ValueError(idx)

if __name__=='__main__':
    obs=audit_numeric()
    tasks=json.loads((ROOT/'items.json').read_text());need(len(tasks)==6,'task count')
    for idx,task in enumerate(tasks,1):
        need(task['id']==f'XB2-NAND-{idx:02}' and task['tol']==0 and task['kind']=='实测','contract')
        a=check_one(idx,task['prompt'],obs)
        need(all(type(j)==int for j in task['answer']) and task['answer']==a,task['id']+repr(a))
        print(task['id'],'verified',a)
    sys.path.insert(0,str(ROOT.parent))
    if (ROOT.parent/'engine/grade.py').is_file():
        from engine.grade import controls
        print('engine controls:',sum(controls(task) for task in tasks))
