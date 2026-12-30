"""Generate local spatial-transfer tasks. Never put held-out labels in the public prompt."""
from pathlib import Path
import sys,itertools,statistics
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from builders.base import rank,table,read,write,summary

DIR=Path(__file__).resolve().parent
SOURCE="https://doi.org/10.57760/sciencedb.space.02792 | 严强，Science Data Bank，YMTC 128 Layer 3D NAND Flash Single Event Effect Data，V1，2025-05-12，CC BY 4.0。"
def make(n,prompt,provenance,utility):
    return rank(dict(id=f'XB2-NAND-B{n}',tier='P0',source='ScienceDB YMTC 128L',kind='blind',
                     family='3D NAND',material='embedded_experiment',tol=0,prompt=prompt,
                     provenance=SOURCE+provenance),utility)
def zone_case(d):
    # Within each six-layer zone, measure the first layer of each adjacent pair
    # then deploy on the other layer. Neither partition includes layers 41–68.
    zones=list(range(1,37,6))+list(range(69,129,6))
    def counts(shift):
        return [[sum(d['Layer_Error_Cl_'+mode][i-1+shift:i+5:2]) for mode in ('SLC','TLC')] for i in zones]
    seen=counts(0);hidden=counts(1)
    def objective(xy):
        out={}
        for a in itertools.combinations(range(1,7),2):
            for b in itertools.combinations(range(7,17),3):
                x,y=(sum(xy[i-1][j] for i in a+b) for j in (0,1))
                out[a+b]=10*min(x*14,y)+x*14+y
        return out
    prompt=f"""从 YMTC 128 层 3D NAND 的 Cl 辐照实测中选择复核区。表中每行是区号、该区起始层 L、校准 SLC 错误位数、校准 TLC 错误位数。每区 6 层。校准计数为 L、L+2、L+4 三层之和。部署在同区另外三层 L+1、L+3、L+5，隐藏其真实计数。相邻层可能相似但有局部波动，校准值只供估计。这里只比较观测计数，不估算误码率。
{table([[j+1,l,*seen[j]] for j,l in enumerate(zones)])}
两个工位分属不同层区。必须从区号 1–6 中选 2 区、7–16 中选 3 区。设所选 5 区的部署层 SLC 错误位数合计为 S，TLC 合计为 T。为兼顾两种模式，题设效用为 10×min(14×S,T)+14×S+T，数值越高越好。按隐藏层实际结果评分。请输出 5 个严格升序的区号。"""
    return make(1,prompt,'Layer_Error_Cl_SLC 和 TLC 的 1–36、69–128 层，各区前后交错分层。权重与工位限制为题设。',objective(hidden)),objective(seen),seen,hidden
def stripe_case(d):
    def counts(suffix,parity):
        y=[0]*9
        for layer,col in d['Bit_Error_Map_Cl_TLC'+suffix]:
            stripe=(col-20000)//128
            if layer<=126 and stripe<214 and stripe%2==parity:y[(layer-1)//14]+=1
        return y
    seen=counts('',0);hidden=counts('_1',1)
    def objective(x):
        out={}
        for a in itertools.product(range(4),repeat=9):
            if sum(a)==8 and all(p+q<=4 for p,q in zip(a,a[1:])):
                out[a]=sum((0,10,18,25)[slots]*n for slots,n in zip(a,x))
        return out
    prompt=f"""YMTC 128 层 3D NAND 的两张 Cl 辐照后 TLC 误码点图分别记作 A、B。使用前 126 层，每 14 层为一区。按物理列从 20000 起，每 128 列为一条带。仅取编号 0–213 共 214 条完整带。每区校准负荷来自 A 图偶数带的标记点数。部署负荷来自 B 图奇数带，各区覆盖面积相同。两张图的层趋势可参考，但局部热点可能漂移，部署点数未给出，也不假设同一单元被重复测量。
每行是区号、起始层、终止层、校准点数。
{table([[i+1,i*14+1,(i+1)*14,k] for i,k in enumerate(seen)])}
为九个区分配总计恰好 8 个筛查时隙。每区整数 0 至 3 个，任意两个相邻区的时隙和不得超过 4，首尾不相邻。给某区 0、1、2、3 个时隙，该区效用依次为其实际部署点数乘以 0、10、18、25。总效用为九区之和。时隙和效用规则是工程题设，按隐藏图带实际数据评分。请按区号 1 到 9 的顺序输出各区时隙数。"""
    return make(2,prompt,'Bit_Error_Map_Cl_TLC 偶数带校准，Bit_Error_Map_Cl_TLC_1 奇数带评估。仅使用列 20000–47391、层 1–126。',objective(hidden)),objective(seen),seen,hidden
def gen():
    d=read(DIR/'observed.json')
    return [zone_case(d)[0],stripe_case(d)[0]]
if __name__=='__main__':
    rows=gen();write(DIR/'blind.json',rows);summary(rows)
