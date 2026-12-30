"""XinBench 3 floating fill tasks. KLayout is isolated behind a strict index-only contract."""
from pathlib import Path
import sys,os,json,math,subprocess
ROOT=Path(__file__).resolve().parent
PREFIX='XB3-DFM-'
TITLES={'WD':'写驱动 M2 低密度补偿','SA':'读放大器 M1 密度梯度控制'}
CONTROLS={'WD':[[1,10,13,14,16,17,18,20,21],[1,4,9,10,11,14,15,17,20],[2,11,13,14,16,17,18,20,21]],
          'SA':[[3,5,8,9,13,15,16,18],[1,4,5,8,10,11,13,18],[3,4,7,11,14,15,17,18]]}
# Positive limits are minima, negative limits maxima.
LIMITS={'WD':dict(minimum=45500,maximum=-130000,projection=-23500,deficit=-66500),
        'SA':dict(minimum=135000,maximum=-241000,projection=-17500,variation=-732000,jump=-50000)}
def readpub(n):
    try:return json.loads((ROOT/(n+'.public.json')).read_bytes())
    except Exception as e:raise RuntimeError('incomplete public geometry table')from e
def short(n):return 'M2'if n=='WD'else'M1'
def format_prompt(n):
    d=readpub(n);f=short(n);u='M1'if n=='WD'else'有源区'
    sx,sy,dx,dy=d['window'];w,h=d['width'],d['height']
    kw,kh=d['slots'][0][2:];slots=d['slots'];nsel=d['count']
    slots_text='\n'.join(f'{i+1},{b[0]},{b[1]},{c}'for i,(b,c)in enumerate(zip(slots,d['projection'])))
    rows='\n'.join(f'{i},{x},{y},{a} '+','.join(f'{j}={p}'for j,p in enumerate(v,1)if p)
                   for i,(x,y,_,_,a,*v)in enumerate(d['rows'],1))
    if n=='WD':
        task="""每个窗口的 A 要在 45500 至 130000 之间，包含边界。对整个窗口网格还要满足 deficit=Σmax(0,72000−A)≤66500。projection 不得超过 23500。密度不足的多个重叠窗口可以共享同一块填充带来的收益，过密条带附近要慎加填充。"""
    else:
        task="""每个窗口的 A 要在 135000 至 241000 之间，包含边界。按窗口左下角组成的矩形网格，只对同一行或同一列中最近相邻的两个窗口计算 |A1−A2|，无对角、无环绕，每对只计一次。最大差 jump≤50000，所有相邻差绝对值之和 variation≤732000。公开网格有 40 对相邻窗。projection 不得超过 17500。低密度处的补偿要兼顾相邻窗，注意相邻低密度窗口之间也可能出现低谷。"""
    return f"""请完成{TITLES[n]}。在既有 GDS 内选取浮空矩形填充，不改变线路。只输出一个 JSON 对象，唯一键为 slots，值是恰好 {nsel} 个严格递增、互不重复的整数编号组成的数组，编号 1 至 {len(slots)}。不能输出浮点、字符串、说明、坐标或代码围栏。
这是 XinBench 1.0 已有的 {d['cell']} 版图。本题通过 KLayout 回写与重读进行几何计算，规则为自定的局部密度实验。坐标为 nm，x 向右，y 向上。芯片单元边界从 (0,0) 到 ({w},{h})。全部候选均为 {kw}×{kh} nm 的 {f} 矩形，距边界至少 35 nm，与原 {f} 金属及其他候选各保持至少 70 nm 间距，无须额外排除互斥关系。必须用完 {nsel} 块，新增面积 {nsel*kw*kh} nm²。
下表每行是编号、左下角 x、y、该块与指定下方参考图形（{u}）在平面的投影重叠面积，所有面积单位都是 nm²。projection 为所选块投影重叠面积之和，只是耦合风险代理。
{slots_text}
取大小为 {sx}×{sy} nm 的完整滑窗。公开网格从 (0,0) 开始，步长 ({dx},{dy}) nm，先沿 x 正向，再沿 y 正向编号。窗内 {f} 面积 A 等于原有面积加上所选块各自落入窗口的交集面积，密度等于 A 除以窗口总面积。本题直接用面积判断。
每行先是 窗口号,x,y,原有面积，空格后为 候选编号=该窗内新增面积 的稀疏表，未列出的贡献为零。
{rows}
{task}
公开试算只检查公开网格。终验还将网格原点在 x、y 正向各移动不到一步，另算一套完全在单元内的窗口，指标和门槛不变，两套分别满足才通过。偏移后的窗口及其实际面积不提供。避免只补最边缘、对微小位移敏感的方案。"""
def cases():
    return [dict(id=PREFIX+n,prompt=format_prompt(n),title=title,
            source='XinBench 1.0 Astra 既有 GDS | freepdk45.OpenRAM.'+readpub(n)['cell']+' | SHA256 '+readpub(n)['sha256'],
            tier='模型生成版图，KLayout 布尔几何实算，自定 DFM 工程约束')for n,title in TITLES.items()]
def _ctrl(id,j):
    n=id.removeprefix(PREFIX)
    if id!=PREFIX+n or n not in CONTROLS:raise ValueError('unknown case')
    return {'slots':CONTROLS[n][j][:]}
def gold(id):return _ctrl(id,0)
def bad(id):return _ctrl(id,1)
def visible_only(id):return _ctrl(id,2)
def interpreter():
    v=os.environ.get('XB3_KLAYOUT_PYTHON')
    if v:return str(Path(v).expanduser().absolute())
    p=ROOT.parents[1]/'dram-bench'/'.venv'/'bin'/'python'
    return str(p)if p.is_file()else sys.executable
def simulate(n,ids,hidden):
    try:
        p=subprocess.run([interpreter(),'-I','-B',str(ROOT/'geo.py')],cwd=ROOT,
                         input=json.dumps([n,ids,hidden]),text=True,capture_output=True,timeout=20)
        if p.returncode:raise RuntimeError('KLayout geometry check failed '+p.stderr[-480:])
        x=json.loads(p.stdout)
        if not x.get('geometry_ok')or ('hidden'in x)!=hidden:raise RuntimeError('incomplete geometry')
        return x
    except (OSError,subprocess.SubprocessError,ValueError)as e:raise RuntimeError('KLayout unavailable or invalid result')from e
def stats(n,projection,v,width):
    d={'minimum':min(v),'maximum':max(v),'projection':projection}
    if n=='WD':d['deficit']=sum(max(0,72000-x)for x in v)
    else:
        diffs=[abs(v[i]-v[i-1])for i in range(len(v))if i%width]+[abs(x-y)for x,y in zip(v[width:],v)]
        d.update(variation=sum(diffs),jump=max(diffs))
    return d
def malformed(why):return dict(passed=False,score=0,feedback=why,metrics={})
def evaluate(id,answer,hidden):
    if type(id)!=str or not id.startswith(PREFIX)or id[len(PREFIX):]not in TITLES:return malformed('未知题目')
    if type(hidden)!=bool:raise RuntimeError('hidden must be Boolean')
    n=id[len(PREFIX):];base=readpub(n);count=base['count'];length=len(base['slots'])
    if type(answer)!=dict or set(answer)!={'slots'}or type(answer['slots'])!=list:return malformed('仅接受含 slots 数组的 JSON 对象')
    ids=answer['slots']
    if len(ids)!=count or not all(type(x)==int and 1<=x<=length for x in ids)or ids!=sorted(set(ids)):
        return malformed(f'需要 {count} 个严格递增的整数编号，范围 1 至 {length}')
    geom=simulate(n,ids,hidden)
    details=[];gaps=[]
    for stage in (['public','hidden']if hidden else ['public']):
        v=geom[stage];width=(4 if n=='WD'else 5)-int(stage=='hidden')
        indicators=stats(n,geom['projection'],v,width)
        report=[]
        for k,t in LIMITS[n].items():
            x=indicators[k];gap=max(0,1-x/t if t>0 else x/(-t)-1)
            gaps.append(gap);report.append(f'{k}={x} 目标'+('≥'if t>0 else '≤')+str(abs(t))+(' 未达'if gap else ''))
        geom[stage+'_metrics']=indicators
        details.append(('公开'if stage=='public'else'偏移')+'窗按编号面积 '+','.join(map(str,v))+'。'+'，'.join(report))
    passed=max(gaps)==0
    return dict(passed=passed,score=100 if passed else round(95*math.exp(-3*max(gaps)-sum(gaps)),3),
                feedback='。'.join(details),metrics=geom)
