"""Pre-registered SRAM design decisions on simulation records. No silicon claims."""
from .base import *
def vectors(t):
    rows=source(t)
    def point(i,r):
        def q(k,m):return round(m*float(r[k]))
        x=[int(r['rows']),int(r['cols']),*[q(f+'_width',1e9)for f in ('pu','pd','pg')],q('cell_length',1e9),''.join(r[k+'_model'][-1]for k in ('pu','pd','pg'))]
        y=[q('read_snm',1000),q('hold_snm',1000),q('write_snm',1000),q('raw_read_delay',1e12),q('raw_write_delay',1e12),q('area_um2',.001)]
        return i,x,y
    # Do not allow multiple rows with the same displayed geometry in the split.
    v={};out=[]
    for i,r in enumerate(rows,2):
        if r['valid_design']!='True':continue
        a=point(i,r);k=tuple(a[1]);v.setdefault(k,a)
    return sorted(v.values(),key=lambda z:sha([t,z[0],'xb2-sram']))
def gen():
    out=[]
    for t,limit in [('6t',(145,308,610,1200,860,420)),('10t',(215,388,680,1380,980,750))]:
        src=read(ROOT/'sources/hardware.json')[t]
        base=dict(tier='P1',family='SRAM',source='OpenYield '+t,provenance=src['url'],material='simulation',sha256=src['sha256'])
        v=vectors(t)
        # Visible robust library. Each SKU can select one of four characterized instances.
        cand=v[:24];sc=[]
        for a in range(18):
            s=[round(k*(.74+(int(sha([a,j,'xb2'])[:5],16)%14)*.04))for j,k in enumerate(limit)]
            sc.append([2+a%5,*s])
        def utility(p):
            margins=[]
            for w,*L in sc:
                m=max(min(100*(z-b)//b if j<3 else 100*(b-z)//b for j,(z,b) in enumerate(zip(cand[i][2],L))) for i in p)
                margins.append((w,m))
            return sum(w*(40*int(m>=0)+max(-25,min(20,m)))for w,m in margins)+12*min(m for w,m in margins)
        budget=4*sorted(z[2][-1] for z in cand)[13]
        u={p:utility(p)for p in itertools.combinations(range(24),4) if sum(cand[i][2][-1] for i in p)<=budget and len({cand[i][1][0]for i in p})>=3}
        prompt=f"""给 {t} SRAM 选 4 个不同宏形成可复用库，须涵盖至少三种行数，四项面积之和不超过 {budget}。只用下面的取整数。候选列为 ID、行数、读/保持/写 SNM(mV)、读/写延迟(ps)、面积(千μm²)。
{table([[j,x[0]]+y for j,(i,x,y) in enumerate(cand)])}
每个产品情景给权重 w 和六个同序门限，前三下限、后三上限。每个宏每个指标的余量定义为 floor(100*(实值-门限)/门限)，上限指标交换分子两项。情景 m 是所选各宏的六指标最小余量中的最大值。效用是 Σ w*(40*I[m>=0]+clip(m,-25,20)) + 12*min情景(m)。每个情景独立择宏，允许复用。
{table(sc)}
交付严格递增的四个 ID。"""
        out.append(rank(dict(base,id='XB2-SRAM-'+t+'-LIB',kind='visible',prompt=prompt,lines=[i for i,x,y in cand],scenarios=sc,budget=budget),u))
        # Blind transfer, selection in a new set from calibration examples. Includes unknown circuitry.
        train=v[24:144];test=v[144:167]
        def gain(y):
            margin=[100*(z-b)//b if j<3 else 100*(b-z)//b for j,(z,b) in enumerate(zip(y,limit))]
            return 80*int(min(margin)>=0)+max(-60,min(margin))+sum(max(-20,min(20,a)) for a in margin)
        u={p:sum(gain(test[i][2])for i in p) for p in itertools.combinations(range(len(test)),3)}
        prompt=f"""盲选 {t} SRAM 复仿队列中的 3 个不同设计，使实际效用和最大。前段独立样本有六个仿真响应，候选的响应在评测器内，外围器件等未展示，存在不可消除的不确定性。均来自 valid_design=True，按行采样。特征为行数、列数、PU/PD/PG 宽与单元长度(nm 取整)、PU/PD/PG 阈值档(L/G/H)。响应为读/保持/写 SNM(mV)、读/写延迟(ps)、面积(千μm²)。所有数已取整。门限 {list(limit)}，前三是下限、后三是上限。每个余量 a=floor(100*(实值-门限)/门限)，上限项将分子反号后再向下取整。单项设计效用为 80*I[min(a)>=0]+max(-60,min(a))+Σclip(a,-20,20)。
校准样本（特征+响应）
{table([x+y for i,x,y in train])}
候选（ID+特征）
{table([[j]+x for j,(i,x,y)in enumerate(test)])}
交付严格递增的三个 ID。"""
        out.append(rank(dict(base,id='XB2-SRAM-'+t+'-BLIND',kind='blind',prompt=prompt,calibration=[i for i,x,y in train],lines=[i for i,x,y in test],limits=list(limit),response=[y for _,_,y in test]),u))
    return out
if __name__=='__main__':
    rows=gen();summary(rows);freeze(rows,'01-sram')
