"""Electrical trace assessments derived from literature, not 8-inch SRAM silicon."""
from .base import *
from fractions import Fraction as F
def get(key):
    m=read(ROOT/'sources/gaa.json')[key];p=ROOT/'sources/gaa'/m['name']
    require(sha(p.read_bytes())==m['sha256'])
    v=read(p)
    r=dict(tier='P0',family='GAA',source='ESDED '+m['name'],material='literature_digitization',
           provenance=m['url']+' | '+v['Title']+' | '+v['DOI']+' | 10.1109/IEEEDATA.2026.3664034')
    return r,v['Records']
def lin(x,y,a):
    k=next(k for k in range(len(x)-1) if x[k]<=a<=x[k+1])
    return F((a-x[k])*y[k+1]+(x[k+1]-a)*y[k],x[k+1]-x[k])
def lattice(rows,n,step,start):
    curves=[]
    for r in rows:
        xy=sorted((round(v*10**6),round(math.log10(abs(i))*10**6))for v,i in zip(r['Vgs'],r['Ids']))
        x,y=map(list,zip(*xy))
        curves.append([round(lin(x,y,(start+j*step)*1000)/1000)for j in range(n)])
    return curves
def active(key,descr,n,start,step,k,tag):
    base,raw=get(key)
    y=lattice(raw,n,step,start);cal=y[:-1];blind=y[-1]
    def loss(w,c):
        pts=[0,*w,n-1];err=[abs(F(c[j])-lin(pts,[c[h]for h in pts],j))for j in range(n)]
        return 8*math.ceil(max(err))+sum(math.ceil(e) for e in err)
    def cost(w,c):
        tot=0;mx=0
        for i,j in zip((0,*w),(*w,n-1)):
            for a in range(i+1,j):
                z=abs(c[a]*(j-i)-c[i]*(j-a)-c[j]*(a-i))
                err=(z+j-i-1)//(j-i);tot+=err;mx=max(mx,err)
        return 8*mx+tot
    u={};base_u={}
    for idx in itertools.combinations(range(1,n-1),k):
        u[idx]=-cost(idx,blind)
        base_u[idx]=-sum(cost(idx,c) for c in cal)
    naive=min(u,key=lambda w:(-base_u[w],w))
    require(loss(naive,blind)==-u[naive])
    if tag=='TEMP':require([x['T'] for x in raw]==['50','75','100'])
    else:require([x['State'] for x in raw]==['After hot-carrier stress','A week later','After recovery by GIDL'])
    prompt=f"""GAA 器件 I-V 测试机选点。ESDED 论文图提取值已重采样为等间隔网格，单位为千分之一 decade，数值是原图电流绝对值取 log10 再乘1000后取整。电流量纲以原图为准。索引 0..{n-1} 对应 Vgs 从 {start} mV 起步长 {step} mV。{descr} 仅校准曲线可见，目标曲线未知，跨曲线迁移有不确定性。
{table(cal)}
端点 0 和 {n-1} 固定测量，再选 {k} 个不同的内部索引。评测器用目标曲线在所选点和端点的实际值作分段线性插值（不外推、插值不取整），在目标网格逐点计算 e=ceil(|预测值-实值|)。效用为 -(8*max(e)+Σe)。只交升序内部索引。"""
    return rank(dict(base,id='XB2-GAA-'+tag,kind='blind',prompt=prompt,grid=[start,step],calibration=cal,hidden=blind,
                     calibration_best=list(naive),calibration_best_test_utility=u[naive]),u)
def gen():
    a=active('6897955','前两行分别是温度标签50、75，目标标签100。',23,-400,80,4,'TEMP')
    b=active('8863391','前两行为热载流子应力后和一周后，目标是 GIDL 恢复后的曲线。',25,-1400,90,4,'STRESS')
    base,raw=get('10631393')
    assert [r['Dopant+Vds'] for r in raw]==['positive+0.5','positive+0.05','negative+0.5','negative+0.05']
    rows=[z[::-1] for z in lattice(raw[:2],27,-(-110),-2860)]+lattice(raw[2:],27,95,1350)
    # Recover threshold crossings under an explicit error envelope
    def cross(c,l,s):
        i=next(i for i in range(1,len(c)) if c[i]>=l)
        return s*(i-1+F(l-c[i-1],c[i]-c[i-1]))
    def ans(r):
        v=[]
        for pair,step in ((r[:2],110),(r[2:],95)):
            for t in [-8000,-7000,-6000]:
                H,L=pair
                lo=(cross(L,t-25,step)-cross(H,t+25,step))*20/9
                hi=(cross(L,t+25,step)-cross(H,t-25,step))*20/9
                v.extend([math.floor(lo),math.ceil(hi)])
        return v
    for r in rows:require(r[0]<-8025 and max(r)>-5975)
    prompt=f"""对 ESDED 的 Ge/Si 叠层互补器件曲线做漏端偏压灵敏度审计。沿开通方向建立局部栅压坐标，两组步长分别为110和95 mV，各组内两行共享起点。每组先高漏压 H=0.50 V 后低漏压 L=0.05 V。各行数据为按原图量纲计算的 1000 log10|Ids|。忽略数字化前的其他误差。
{table(rows)}
定义 u(row,q) 为从左起第一次达到 q 的栅压坐标（从0出发，跨点线性内插，精确计算）。各行有独立未知的全行加性偏差 [-25,25]。对每个目标 q=-8000,-7000,-6000，求偏压灵敏度 (u(L,q)-u(H,q))/0.45 的最紧区间。下界向负无穷取整、上界向正无穷取整，单位 mV/V。只输出一维 JSON 整数数组，先第一组后第二组，组内按给定 q 顺序，每个 q 输出下界再上界，共12项。"""
    c=dict(base,id='XB2-GAA-BIAS',kind='exact',prompt=prompt,answer=ans(rows),series=rows)
    base,raw=get('10413891')
    y=lattice(raw,29,140,-1200)
    labels=[x['Dielectric thickness scaling'] for x in raw]
    # Grid calibration under shared offset and one outlier. Integer arithmetic.
    def fit(c):
        sol=[]
        for l in range(0,14):
            for h in range(l+6,min(l+15,len(c))):
                for skip in range(l+1,h):
                    mag=[abs((c[i]-c[l])*(h-l)-(c[h]-c[l])*(i-l)) for i in range(l+1,h) if i!=skip]
                    if c[h]-c[l]>=3000 and max(mag)<=160*(h-l):
                        sol.append((F(140000*(h-l),c[h]-c[l]),-(h-l),sum(mag),l,h,skip))
        return sol
    v=[(s[0],s[1],s[2],i,*s[3:])for i,z in enumerate(y)for s in fit(z)]
    require(len(v)>1);win=min(v);x,_,err,i,l,h,skip=win
    p=f"""在四条 GAA 曲线上按统一规则找陡峭、近似线性的开通区段。数据来自 ESDED 文献图，行号0..3分别对应 {labels}，列号0..28，栅压步长140 mV，纵坐标 y 为 1000 log10|Ids|（沿用各图原单位）。
{table(y)}
选一行、一个闭区间 [l,h] 及恰好一个忽略的内部点 j。0≤l≤13，6≤h-l≤14，h≤28，y[h]-y[l]≥3000。每个未忽略内部点 i 的 E_i=|(y[i]-y[l])*(h-l)-(y[h]-y[l])*(i-l)|，均须 ≤160*(h-l)。所有通过约束的四元组分别计数，删不同点算不同方案。最小化精确斜率倒数 S=140000*(h-l)/(y[h]-y[l])。并列先选跨度长者，再选未忽略内部点 ΣE 小者，再按(行号,l,h,j)字典序。只交一维 JSON 整数数组 [合格四元组总数,优胜行号,l,h,j,优胜ΣE,floor(1000*S)]，无其他文字。"""
    e=dict(base,id='XB2-GAA-SLOPE',kind='exact',prompt=p,answer=[len(v),i,l,h,skip,err,math.floor(x*1000)],series=y)
    return [a,b,c,e]
if __name__=='__main__':
    rows=gen();summary(rows);freeze(rows,'05-gaa')
