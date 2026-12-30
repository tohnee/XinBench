"""Image inputs are same-pixel copies of author-archived SEM plates."""
from .protocol import *
import math,statistics
def im(panel):
    p=ROOT/'semraw/BATH-00726/png'/('Figure'+panel+'.png')
    return dict(file=p.relative_to(ROOT).as_posix(),sha256=sha(p.read_bytes()),panel=panel)
def job(num,panels,text,fields,ref,tol,rule):
    imgs=[im(k)for k in panels]
    r='、'.join(f'{f}（允许绝对误差 {d}）' for f,d in zip(fields,tol))
    msg='输入为 GaN 纳米孔 SEM 图，按附件顺序使用。图下方标尺长度为一排刻度点首末中心距，标注为整段长度。'+text+'\n只交一维 JSON 整数数组，各项依次是'+r+'。各项独立比较，全部在含端点容差内通过。不附文字。'
    return dict(id=f'XB2-PIXEL-{num:02}',family='SEM pixels',tier='P0',source='University of Bath 00726',kind='image',material='author_sem_panels',
       provenance='https://researchdata.bath.ac.uk/726/ | https://doi.org/10.1038/s41598-020-62539-1 | '+rule,assets=imgs,
       prompt=msg,fields=fields,answer=ref,tolerances=tol)
def components(panel,stop,threshold):
    from PIL import Image
    i=Image.open(ROOT/im(panel)['file']);p=i.load();w=i.width
    left={(x,y) for y in range(stop)for x in range(w)if p[x,y][0]<threshold}
    vals=[]
    while left:
        q=[left.pop()];b=False
        for x,y in q:
            b|=x in (0,w-1) or y in (0,stop-1)
            for a in (x-1,x,x+1):
                for c in (y-1,y,y+1):
                    if (a,c)in left:q.append((a,c));left.remove((a,c))
        if not b and len(q)>=100:vals.append((len(q),sum(x for x,y in q)/len(q),sum(y for x,y in q)/len(q)))
    return sorted(vals)
def gen():
    r=[]
    r.append(job(1,['1.b','1.i'],'两幅等时刻蚀横截面，取典型完整孔从局部表面到孔底的垂直深度，忽略剥落和局部边缘。由两图估计第二幅相对第一幅的深度增幅百分数，按 100*(深度2/深度1−1) 计算。参照论文报告的标称深度，允许图像读数误差。',['第一幅深度 nm','第二幅深度 nm','增幅百分点'],[3000,5900,97],[400,650,24],'Table 1, 1.b, 1.i'))
    r.append(job(2,['3.a_low_inset','3.b_low_inset'],'这是两种密排三角点阵的俯视图。沿同排相邻孔中心估计标称节距 p。假设无缺孔，理想阵列单位面积孔数为 2/(√3 p²)。求第二幅面密度与第一幅之比乘10。注意放大倍率，按论文图注标称节距评分。',['第一幅节距 nm','第二幅节距 nm','密度比×10'],[1500,500,90],[150,50,16],'Fig. 3 caption, nominal pitches'))
    r.append(job(3,['3.a_up_inset','3.b_up_inset'],'截面刻蚀时间分别为 1 和 2 小时。测量各图典型完整孔从表面到孔底的垂直深度并估算速率。按原论文标称深度作参考。若目标深度为 3000 nm，按各自线性速率推算第二配方比第一配方多花多少分钟。该线性假设只用于本题。',['图1速率 nm/h','图2速率 nm/h','额外分钟'],[2350,1200,round(180000/1200-180000/2350)],[250,130,16],'Fig. 3 caption, times and depths'))
    r.append(job(4,['1.a','1.f'],'两图为浅孔截面，取主要 V 形孔的代表性垂直深度，沿局部表面到 V 形底部测量，忽略孤立裂缝、亮斑与背景。按原论文标称深度评分。两者都处理了整一小时。厂家提出每小时深度至少 620 nm，取满足要求的配方编号之和（编号1和2，均不满足返回0）。',['第一幅深度 nm','第二幅深度 nm','达标编号和'],[550,700,2],[100,110,0],'Table 1, 1.a and 1.f'))
    for num,panel,h,bar in [(5,'1.e',400,191),(6,'4.a_inset',252,125)]:
        m=components(panel,h,45);area=[a[0] for a in m]
        D=lambda x:round(4000/bar*math.sqrt(x/math.pi))
        msg=f'图像计量。只取原图 y=0..{h-1} 的全部列，坐标从0起。图中 2000 nm 标尺对应 {bar} 个原始像素。定义暗孔为红通道灰度值严格小于45的8连通分量，去掉面积不足100像素或接触上述区域任一边界的分量。按实际分割面积 A 估算等效圆直径 2√(A/π)，再按比例换算成 nm。不要把外部亮环计入孔径。'
        if num==5:
            mid=statistics.median(area);out=[len(area),D(mid),D(max(area)),round(100*(1-min(area)/max(area)))]
            f=['完整孔数','直径中位数 nm','最大直径 nm','100×(1−最小面积/最大面积)'];tol=[0,45,55,11]
        else:
            by_y=sorted(m,key=lambda r:r[2])
            small=min(m);j=1+sum(s[2]<small[2]-38 for s in m)
            # Assign rows by fixed region, not by ordering individual components.
            row=1+int(small[2]>=100)+int(small[2]>=175)
            out=[len(m),row,round(small[1]),D(small[0]),D(statistics.median(area))]
            msg+='对面积最小的完整暗孔定位，以像素坐标均值为质心。按质心 y<100、100≤y<175、y≥175 分为第1、2、3排。'
            f=['完整孔数','最小孔所在排号','最小孔质心x 像素','最小直径 nm','直径中位数 nm'];tol=[0,0,16,55,55]
        q=job(num,[panel],msg,f,out,tol,'8-connected area, red <45, author plate pixel values');q['areas']=area;r.append(q)
    return r
if __name__=='__main__':
    rows=gen()
    for r in rows:print(r['id'],r['answer'])
    freeze_lab('sem',rows)
