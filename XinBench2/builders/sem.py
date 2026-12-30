"""Independent SEM policy selection, pre-existing expert mask measurements, no image access."""
from .base import *
def group_sum(hist,policy,k):
    levels=collections.defaultdict(lambda:[0,0])
    for features,(n,w) in hist.items():
        x=levels[sum(a*b for a,b in zip(policy,features))];x[0]+=n;x[1]+=w
    acc=0
    for _,(n,w)in sorted(levels.items(),reverse=True):
        if k<n:return acc+(1000*k*w)//n
        acc+=1000*w;k-=n
    return acc
def gen():
    fetch=lambda k:source(k,'sem')
    split=fetch('splits');d={x['filename']:x for x in split}
    require(len(d)==4591)
    require(len({x['group_id']for x in split})==len({(x['group_id'],x['split'])for x in split}))
    a,b=[{r['filename']:r for r in fetch(k)}for k in ['phase1_scores','phase2_scores']]
    require(a.keys()==b.keys()==d.keys())
    cnn={r['filename']:r for r in fetch('phase4_predictions')if r['model']=='cnn' and r['variant']=='original'}
    m=collections.defaultdict(dict)
    for x in fetch('phase3_measurements'):m[x['filename']][x['source']]=x
    src='https://github.com/JShi12/sem-wafer-defects/tree/f47c564069af56c6e758c2927186cd904094222b/data/processed'
    base=dict(tier='P0',family='SEM',source='Carinthia-S / Jing Shi',material='derived_measurements',provenance=src+' | https://doi.org/10.5281/zenodo.16895427')
    rows=[]
    for meth,cap,tag in [(a,86,'A'),(b,49,'B')]:
        h={s:collections.defaultdict(lambda:[0,0]) for s in ('val','test')}
        for id,r in d.items():
            if r['split']=='train':continue
            for x in (a[id],b[id],cnn[id]):require(x['split']==r['split'] and x['label']==r['label'])
            require(a[id]['gt_px']==b[id]['gt_px'])
            A,B=int(a[id]['pred_px']),int(b[id]['pred_px'])
            prob=float(b[id]['max_prob']);cls=cnn[id]
            f=tuple(map(int,[A<370,0<B<520,abs(A-B)*5>max(A,B),max(A,B)>4200,prob<.98,float(cls['p_3'])<.9,float(cls['p_6'])>.8]))
            y=meth[id];den=int(y['pred_px'])+int(y['gt_px']);u=2*int(y['inter_px'])
            require(0<=u<=den)
            cost=0 if not den else 15*(2*u<den)+6*(5*u<4*den)+2*(10*u<9*den)+(100*(den-u))//den
            bucket=h[r['split']][f];bucket[0]+=1;bucket[1]+=cost
        W=[w for w in itertools.product(range(-1,4),repeat=7) if sum(map(abs,w))==7 and sum(w)>0]
        val={w:group_sum(h['val'],w,cap)for w in W}
        test={w:group_sum(h['test'],w,cap)for w in W}
        best=min(val,key=lambda w:(-val[w],w))
        keys=sorted(set(h['val'])|set(h['test']))
        display=[[''.join(map(str,k)),*h['val'].get(k,[0,0]),h['test'].get(k,[0,0])[0]]for k in keys]
        prompt=f"""针对真实晶圆 SEM 的 {tag} 分割器设人工复核优先级。A 为传统法，B 为 U-Net。输入为外部模型的测量汇总。两组按上游 group_id 隔离，校准 689 张、隐藏 688 张，标签分布有偏。七个二值位依次为 A像素面积<370，0<B面积<520，两面积绝对差>较大面积的20%，较大面积>4200，B最大概率<0.98，另一 CNN 的 P(类别3)<0.9，CNN 的 P(类别6)>0.8。分割器 {tag} 对专家标注的 Dice 为 D，双空算 1。每例复核收益定义为 floor(100*(1-D))+15*I[D<0.5]+6*I[D<0.8]+2*I[D<0.9]。下表四列为位串、校准数、校准总收益、隐藏数。隐藏实际收益不可见，需推断。
{table(display)}
提交七个整数权重，逐项 -1 到 3，绝对值和等于 7 且代数和大于 0。按位串与权重的点积从大到小，在隐藏组仅复核前 {cap} 张。跨截止点的同分病例均匀抽样，效用为隐藏复核收益期望乘 1000 后向下取整。"""
        rows.append(rank(dict(base,id='XB2-SEM-TRIAGE-'+tag,kind='blind',prompt=prompt,capacity=cap,
                              calibration_best=list(best),calibration_best_test_utility=test[best],
                              hidden=[[''.join(map(str,k)),*v]for k,v in sorted(h['test'].items())]),test))
    # Paired metrology audit from pre-existing expert erosions/dilations
    def area(g):return int(float(g['main_area_px'] or '0'))
    available=sorted((i for i in m if d[i]['split']=='val' and len(m[i])==5 and all(area(r)>0 for r in m[i].values())),key=lambda i:sha([i,'metrology']))
    idx=available[:30];v=[];pairs=[]
    for i in idx:
        z=m[i];v.append([area(z[k]) for k in ['expert_eroded_1px','expert','expert_dilated_1px','classical','unet']])
    # integer ratios, inclusive tests
    exclude=both=onlyA=onlyB=neither=delta=0
    for j,(l,g,u,x,y) in enumerate(v):
        if not(0<l<=g<=u) or u>2*l:exclude+=1;continue
        A=100*x>=81*l and 100*x<=121*u
        B=100*y>=81*l and 100*y<=121*u
        both+=A and B;onlyA+=A and not B;onlyB+=B and not A;neither+=not A and not B
        if A!=B:delta+=(j+1)*(int(B)-int(A))
        pairs.append((abs(100*x-100*g)//g-abs(100*y-100*g)//g,j))
    ans=[exclude,both,onlyA,onlyB,neither,delta,sorted(pairs)[(len(pairs)-1)//2][0]]
    prompt=f"""逐行审核 SEM 主连通区域，列为专家掩膜腐蚀1px、原值、膨胀1px、传统A、网络B 的面积 L,G,U,X,Y。行号自 1 起。若不满足 0<L≤G≤U≤2L 整行排除。其余图将等效直径 2√(面积/π) 与专家的区间比。若直径落在 [0.9*直径(L),1.1*直径(U)]（含端点）则该方法合格。仅不一致的合格判定贡献 行号*(B合格指示-A合格指示) 到签名。每个保留行的误差差定义为 floor(100*|X-G|/G)-floor(100*|Y-G|/G)。\n{table(v)}\n只交一维 JSON 整数数组 [排除数,双合格数,仅A合格数,仅B合格数,双不合格数,签名总和,误差差的下中位数]。下中位数取从小到大第ceil(n/2)项，不加解释。"""
    rows.append(dict(base,id='XB2-SEM-ECD',kind='exact',prompt=prompt,answer=ans,images=idx))
    # Audit a proposed split by visible group IDs. Group collisions are never actually used as a holdout.
    gg=collections.defaultdict(list)
    for r in split:gg[r['group_id']].append(r)
    du=[g for g in gg if len(gg[g])>1]
    bag=du+sorted([g for g in gg if len(gg[g])==1 and gg[g][0]['label'] in ['1','2','4','6','3']],key=lambda g:sha([g,'fresh']))[:32]
    dat=sorted([[int(g),int(r['label']),int(sha([r['filename'],'stage'])[:5],16)%3] for g in bag for r in gg[g]],key=lambda r:sha(r))
    bad=[g for g in set(r[0]for r in dat)if len({s for a,l,s in dat if a==g})>1]
    loss={};coh=collections.defaultdict(list)
    for g,l,s in dat:coh[g].append((l,s))
    for g in bad:
        o=coh[g];loss[g]=min(range(3),key=lambda t:(sum([1,3,6][s]for _,s in o if t!=s),t))
    moved=[(g,l,s)for g,l,s in dat if g in bad and loss[g]!=s]
    ans=[len(bad),len(moved),sum([1,3,6][s] for g,l,s in moved),sum(g*(loss[g]+1)for g,l,s in moved)]+[sum(loss.get(g,s)==2 and l==k for g,l,s in dat)for k in (1,2,3,4,5,6)]
    prompt=f"""审核晶圆 SEM 样本分组。每行是近重复组号、真实类别、提议分区(0训练/1验证/2测试)。这是人为构造的待审核分区。禁止同组跨区。每移动一张按原区 0/1/2 分别付 1/3/6。将每组整体放在迁移代价最小的区，平局选区号最小者。\n{table(dat)}\n对每个被移动样本累加 组号*(1+新分区) 为签名。只输出十个整数的一维 JSON 数组 [原跨区组数,迁移张数,总代价,签名,修复后测试区类别1数量,类别2数量,类别3数量,类别4数量,类别5数量,类别6数量]，不附解释。"""
    rows.append(dict(base,id='XB2-SEM-LEAK',kind='exact',prompt=prompt,answer=ans,group_count=len(gg),duplicate_groups=len(du)))
    return rows
if __name__=='__main__':
    rows=gen();summary(rows);freeze(rows,'02-sem')
