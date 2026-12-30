"""Independent route. Read the presented integer rows only. No generator imports.
For sequencing problems, use a forward, dominance-pruned frontier."""
import re,json,itertools,collections
from pathlib import Path
D=Path(__file__).resolve().parent
def hbm(x):
    def place(done,power,choice):
        if len(done)==8:
            return (max(sum(pair) for pair in zip(power[-1:]+power[:-1],power)),max(power),sum(power),*choice)
        return min(place(done|{j},power+[x[len(done)][j]],choice+[j+1]) for j in set(range(8))-done)
    return place(set(),[],[])
def sram(x):
    best=None
    for c in itertools.combinations(range(12),3):
        left=[sum(k not in c for k in row[1:]) for row in x]
        # Fixed columns allow independently ranking rows removed by each spare.
        order=sorted(range(12),key=lambda i:(-int(left[i]>2),-max(left[i]-2,0),-left[i],i))
        rem=[left[i] for i in order[3:]]
        key=(sum(t>2 for t in rem),sum(t-2 for t in rem if t>2),sum(rem),*sorted(order[:3]),*c)
        if best is None or key<best:best=key
    return best
def nand(x):
    from bisect import bisect_right
    codes=['00','01','11','10']
    def sums(k):
        # Derive interval counts using prefix totals.
        errors=[]
        for d in (-2,0,1):
            edges=[0]+[max(0,min(28,i+d)) for i in k]+[28]
            counts=[0,0]
            for old,row in enumerate(x):
                for new,(a,b) in enumerate(zip(edges,edges[1:])):
                    for bit in [0,1]:
                        if codes[old][bit]!=codes[new][bit]:counts[bit]+=sum(row[a:b])
            errors.extend(counts)
        return max(errors),sum(errors),*k,*errors
    return min(sums((i,j,k)) for i in range(1,23) for j in range(i+2,25) for k in range(j+2,27))
def ssd(x):
    def ways(done,after,spare,moves):
        if len(done)==4:
            yield (max(after),sum(moves),max(moves),sum(z*z for z in after),*done);return
        for row in x:
            index=row[0];n=row[2+len(done)];avail=spare+16-n-[7,11,8,10][len(done)]
            if index in done or avail<0:continue
            w=after.copy();w[index]+=1
            yield from ways(done+[index],w,avail,moves+[n])
    return min(ways([], [r[1] for r in x],0,[]))
def forward(x,dram):
    # A time and physical state with the same completed subset only keeps its best prefix.
    n=len(x);layers=[{} for _ in range(n+1)]
    layers[0][(frozenset(),0,(-1,-1,-1) if dram else (-1,))]=(0,0,0,())
    def choices(rem,cur,state):
        for i in rem:
            a=x[i]
            if dram:
                _,r,b,row,wr,due=a
                old=list(state);switch=0 if old[-1] in (-1,wr) else 2
                cost=5 if old[b]==-1 else (7 if row!=old[b] else 2)
                old[b]=row;old[-1]=wr
                yield (i,),max(r,cur)+switch+cost,tuple(old),i+1
            else:
                _,r,recipe,w,due=a
                duration=(5,7,6)[recipe]+3*(state[0] not in (-1,recipe))
                yield (i,),max(r,cur)+duration,(recipe,),10*(i+1)
                for j in rem:
                    if i<j and recipe==x[j][2] and x[j][3]+w<=3:
                        yield (i,j),max(r,x[j][1],cur)+duration,(recipe,),10*(i+1)+j+1
    all_ids=frozenset(range(n))
    for size in range(n):
        for (done,t,state),(late,pos,batches,trace) in layers[size].items():
            for inds,end,post,which in choices(all_ids-done,t,state):
                u=done.union(inds);bucket=layers[len(u)]
                penalties=[end-x[i][-1] for i in inds if end>x[i][-1]]
                key=u,end,post
                val=late+len(penalties),pos+sum(penalties),batches+1,trace+(which,)
                if key not in bucket or val<bucket[key]:bucket[key]=val
    return min((a,b,end,*(() if dram else (m,)),*order) for (_,end,_),(a,b,m,order) in layers[n].items())
def main():
    out={}
    for r in json.loads((D/'items.json').read_text()):
        table=[list(map(int,s.split()))for s in r['prompt'].splitlines() if re.fullmatch(r'[0-9 ]+',s)]
        name=r['id'][4:]
        y={'HBM':hbm,'SRAM':sram,'NAND':nand,'SSD':ssd,'DRAM':lambda a:forward(a,True),'FAB':lambda a:forward(a,False)}[name](table)
        assert list(y)==r['answer'],(name,y,r['answer'])
        out[name]=y;print(name,y,flush=True)
    return out
if __name__=='__main__':main()
