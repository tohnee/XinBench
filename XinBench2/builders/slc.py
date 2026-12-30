from .base import *
def gen():
    t=read(ROOT/'nand/fullSLC/observed.json')
    a,b=[set((i,j)for i,j in t[k]['points'] if j<=47456) for k in ('Bit_Error_Map_Cl_SLC.fig','Bit_Error_Map_Cl_SLC_1.fig')]
    require((len(a),len(b),len(a&b))==(481,452,245))
    base=dict(family='3D NAND',tier='P0',source='ScienceDB YMTC 128L SLC',material='embedded_experiment',provenance='https://doi.org/10.57760/sciencedb.space.02792 | 严强 2025 CC BY 4.0 | Bit_Error_Map_Cl_SLC.fig + Bit_Error_Map_Cl_SLC_1.fig')
    def matrix(z):
        m=[[0]*14 for i in range(16)]
        for i,j in z:m[(i-1)//8][(j-10000)*14//37457]+=1
        return m
    def actions(M):
        for r,s in itertools.combinations(range(16),2):
            for x,y in itertools.combinations(range(14),2):
                by=[sum(row) if k in (r,s) else row[x]+row[y]for k,row in enumerate(M)]
                yield (r,s,x,y),sum(by)*4+sum(min(i,4)for i in by)
    A=matrix(a);B=matrix(b);u=dict(actions(B));train=dict(actions(A))
    k=min(train,key=lambda k:(-train[k],k))
    p=f"""在 128 层 SLC 两张 Cl 实测位图的共同范围内布置复查能力。只见校准图，另图为隐藏回放。两者有重复位置，也有单图独有标记，不能假定上下游因果或同一颗器件。展示的是第一幅的标记数，行号 0–15 为每 8 层一区，列号 0–13 是地址分带。
{table(A)}
选 2 个完整行区和 2 个完整列带复查，并集交点只算一次。对隐藏图各行设 h_i 为该行被复查覆盖的标记个数。效用为 4*Σh_i + Σmin(h_i,4)。目标要在标记迁移的情况下仍覆盖多行。提交 [较小行号,较大行号,较小列号,较大列号]。"""
    r=rank(dict(base,id='XB2-SLC-TRANSFER',kind='blind',prompt=p,visible=A,hidden=B,calibration_best=list(k),calibration_best_test_utility=u[k]),u)
    # Paired evidence on 32 spatial blocks, optimize review by signed imbalance with a budget.
    block=lambda l,j:4*((l-1)//16)+(j-10000)*4//37457
    hist=[[0,0,0]for _ in range(32)]
    for l,j in a|b:hist[block(l,j)][int((l,j)in b)+int((l,j)in a&b)]+=1
    candidates=[]
    for combo in itertools.combinations(range(32),4):
        if len({k//4 for k in combo})!=4 or len({k%4 for k in combo})!=4:continue
        sub=[hist[k]for k in combo]
        if sum(sum(x)for x in sub)>105:continue
        A0,B0,C0=map(sum,zip(*sub))
        cap=min(C0-z[2]-2*abs((A0-z[0])-(B0-z[1]))for z in sub)
        candidates.append((-cap,-C0,A0+B0,combo))
    win=min(candidates);v=win[-1]
    p=f"""两张 SLC 错误位图同一坐标只记一次，限定在共同观测域。以下空间分块按 8 个层区 × 4 个列带排列，每行是块号、仅图甲、仅图乙、两图均有的标记点数，依次记为 i,a,b,c。层区=floor(i/4)，列带=i mod 4。
{table([[i,*z]for i,z in enumerate(hist)])}
抽取四个不同块用于复检。四个层区必须互异，四个列带也必须互异。计入所选四块的 Σ(a+b+c)≤105。为抵御任一块复核失败，分别删去四块之一，在余下三块上算 Σc-2*|Σa-Σb|，取这四个数中最小者作为稳健值。先最大化稳健值，再最大化所选四块 Σc，再最小化所选四块 Σ(a+b)，最后取升序块号向量字典序最小者。只交一维 JSON 整数数组 [无序可行组合总数,四个升序块号逐个列出,稳健值,四块Σc,四块Σ(a+b),同时达到前三项目标的组合数]，共九项。"""
    s=dict(base,id='XB2-SLC-PAIRED',kind='exact',prompt=p,answer=[len(candidates),*v,-win[0],-win[1],win[2],sum(z[:3]==win[:3]for z in candidates)],hist=hist)
    return [r,s]
if __name__=='__main__':
    rows=gen();summary(rows);freeze(rows,'08-slc')
