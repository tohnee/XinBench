"""XinBench 4. Controller engineering tasks. No network, model calls or arbitrary candidate code."""
import hashlib, importlib.util, itertools, json, os, subprocess, functools
from pathlib import Path
DATA=Path(__file__).resolve().parent/'control_data'
ROOT=DATA.parents[2]
DB=Path(os.environ.get('DRAM_BENCH',ROOT/'dram-bench')).resolve()
PRIVATE=Path(os.environ.get('XIN4_CONTROL_PRIVATE',ROOT/'private-xinbench/v4/control')).resolve()
SNAP=json.loads((DATA/'inputs.json').read_text())
EVIDENCE=json.loads((DATA/'evidence.json').read_text())
LIMITS=[[12,18,64000,62000],[8,16,66000,59000],[16,20,82000,64000],[34,28,165000,68000],[15,24,89000,65000]]

def _load(name,file):
    spec=importlib.util.spec_from_file_location(name,file)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def verify_file(rel):
    f=DB/rel
    if hashlib.sha256(f.read_bytes()).hexdigest()!=EVIDENCE['sha256'][rel]:
        raise RuntimeError('External asset SHA mismatch')
    return f

def compact(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'))

def digest(obj):
    return hashlib.sha256(compact(obj).encode()).hexdigest()

def _ask_timing(obj):
    return """恢复指定 DRAM 器件的控制器缺失参数，并审计两段生产队列。只提交严格 JSON 对象 {"ck":[按 fields 顺序填写各未知项的 CK 整数],"traces":[[第一个目标的全部发令 tick],[第二个目标的全部发令 tick]]}。从校准数据反推，参数和每一条命令的首次合法发令 tick 都必须正确。参数还须泛化至隐藏队列。不送命令名。
这是固定开源模型的单域四 bank FIFO，非 JEDEC 全规格。请求字符串如 RA1 表示 RD、bank A、行1，W 同理，F 表示全域刷新。A/B 同组，G/H 同组。每段独立、初始全关、游标0，第 i 个请求释放于 2*i（i 从0），严格顺序，前一请求完成前不能预发下一请求。关闭行先 ACT 再读写，命中只读写，冲突先 PREpb 关本 bank 再 ACT 再读写。F 遇任意开行先 PREab 清空全部，再 REFab，若全关只发 REFab。每条命令 t 取不小于游标、当前请求释放、全部历史约束的最小整数，跳过 blocked 内的闭区间（只约束发令时刻）。游标更新为 t+命令长度。ACT 长 m+1，RD/WR 长2，其他长1，m=ticks_per_ck。
每个历史命令 X 对当前命令 Y 的约束为 tY>=tX+m*距离CK+len(X)-len(Y)。以下均取最大约束，参数名前省略 n，L=同组含同 bank，S=异组。ACT→ACT 有 RRDL/S，同 bank 另有 RC，第五次起还需距倒数第4个 ACT 至少 FAW。ACT→本 bank 读写分别 RCDRD/RCDWR（DDR5 均为 RCD），ACT→涵盖它的 PRE 是 RAS，ACT→REFab 是 RC。PRE→涵盖 bank 的 ACT、任意 PRE→REFab 为 RP；PRE→PRE 为 PPD。REFab→任一 ACT、PRE 或 REFab 是 RFC。RD→涵盖 bank 的 PRE 是 RTP；WR→涵盖 bank 的 PRE 是 CWL+BL+WR。相同方向的两列命令要满足 BL 与 CCDL/S，DDR5 同组双写用 CCDL_WR 代替 CCDL。RD→WR 是 RTW，WR→RD 是 CWL+BL+WTRL/S。无其他时序约束。
calibration 每项是 [请求串,完整发令 tick 数组]，无阻塞。target 每项是 [请求串,blocked]。Agent 公开测试仅反馈校准和结构，不返回目标或私有队列的正误。
"""+compact(obj)

def _ask_dream():
    return """DreamRAM HBM3 设计空间容错选型。用下表中任意三个不同设计编号各装一栈（编号从0起，即数组下标）。五个订单相互独立。每行设计数据依次是 [GB,裸片数,MB/s,mW,ps]，均为已经量化的精确整数。各订单格式 [任一栈失效后剩余总GB最小值,三栈总裸片数上限,三栈总功率上限mW,任一栈时延上限ps]，边界均可等。带宽与容量在工作栈间相加，失效时不迁移负载。
在满足全部硬约束的方案中严格按优先级选唯一方案：最大化任一栈失效后的最坏总带宽，再最大化完好总带宽，再最小化完好总功率，再最小化最慢的时延，最后按升序编号三元组字典序取最小。每单提交 [i,j,k,最坏剩余MB/s]，0<=i<j<k，无解则提交 null。仅返回严格 JSON 对象 {"orders":[五单答案]}。Agent 公开反馈仅检查非空解的可行性和带宽证书，空解及最优性由终验穷举。
订单="""+compact(LIMITS)+"\n设计表="+compact(SNAP['CTL-DREAM'])

def _unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate key')
        out[k]=v
    return out

def _require(ok):
    if not ok:raise ValueError('format')

def _result(passed,text):
    return {'pass':passed,'feedback':text}

def _timing(k,a,public):
    obj=SNAP[k]
    _require(set(a)=={'ck','traces'} and type(a['ck']) is list and len(a['ck'])==len(obj['fields']) and all(type(x) is int and 0<x<=4096 for x in a['ck']))
    _require(type(a['traces']) is list and len(a['traces'])==len(obj['target']) and all(type(t) is list and 0<len(t)<=40 and all(type(v) is int and 0<=v<=65535 for v in t) for t in a['traces']))
    eng=_load('xin4_v24',verify_file('tools/v24/timing.py'))
    p=obj['profile']|{'ck':obj['profile']['ck']|dict(zip(obj['fields'],a['ck']))}
    def evaluate(c):return [row[0] for row in eng.schedule(p,c)]
    def stream(pattern,blocked):
        return dict(requests=[[i*2,'REFab' if t=='F' else ('RD' if t[0]=='R' else 'WR'), '*' if t=='F' else t[1], 0 if t=='F' else int(t[2])] for i,t in enumerate(pattern.split())],blocked=blocked)
    ok=sum(evaluate(stream(s,[]))==y for s,y in obj['calibration'])
    if public:return _result(ok==len(obj['calibration']),f"校准 {ok}/{len(obj['calibration'])}，终验目标未检查")
    hidden=json.loads((PRIVATE/'timing.json').read_text())[k]
    if digest(hidden)!=EVIDENCE['results'][k]['hidden_commit']:raise RuntimeError('Bad withheld lock')
    n=hidden['public_count']
    passed=(p==hidden['profile'] and [evaluate(s) for s in hidden['streams']]==hidden['traces'] and a['traces']==hidden['traces'][n:n+2])
    return _result(passed,'三路锁定时序，参数与发令轨迹均正确' if passed else '参数或发令轨迹未通过')
def _rank(ids,limits):
    c,d,b,p,t=zip(*(SNAP['CTL-DREAM'][i] for i in ids))
    if sum(c)-max(c)<limits[0] or sum(d)>limits[1] or sum(p)>limits[2] or max(t)>limits[3]:return None
    return (max(b)-sum(b),-sum(b),sum(p),max(t),tuple(ids))
@functools.lru_cache
def _best():
    ans=[]
    for lim in LIMITS:
        r=min((r for ids in itertools.combinations(range(len(SNAP['CTL-DREAM'])),3) if (r:=_rank(ids,lim)) is not None),default=None)
        ans.append([*r[-1],-r[0]] if r else None)
    return ans

def _dream(a,public):
    _require(set(a)=={'orders'} and type(a['orders']) is list and len(a['orders'])==len(LIMITS))
    if digest(SNAP['CTL-DREAM'])!=EVIDENCE['results']['CTL-DREAM']['table_sha256']:raise RuntimeError('Bad DreamRAM table')
    nonempty=0
    for i,(x,lim) in enumerate(zip(a['orders'],LIMITS)):
        if x is None:continue
        nonempty+=1
        _require(type(x) is list and len(x)==4 and all(type(n) is int for n in x) and 0<=x[0]<x[1]<x[2]<len(SNAP['CTL-DREAM']))
        r=_rank(x[:3],lim)
        if r is None or -r[0]!=x[3]:return _result(False,f'第{i+1}单违反硬约束或带宽证书错误')
    if public:return _result(nonempty>0,f'{nonempty} 个非空解通过硬约束检查，未验证最优性和空解')
    ok=a['orders']==_best()
    return _result(ok,'通过穷举终验' if ok else '存在非最优或可行性误判')

def tasks():
    rtl=_load('xin4_control_rtl',DATA/'rtl.py')
    return [dict(id=k,lane='controller-timing',prompt=_ask_timing(SNAP[k])) for k in ('CTL-DDR5','CTL-HBM3','CTL-HBM4')]+[dict(id='CTL-DREAM',lane='controller-design',prompt=_ask_dream())]+[dict(id=k,lane='controller-rtl',prompt=v) for k,v in rtl.PROMPTS.items()]

def grade(id,answer:str,public:bool):
    try:
        _require(type(answer) is str and 0<len(answer)<=16384)
        a=json.loads(answer,object_pairs_hook=_unique)
        _require(type(a) is dict)
        if id=='CTL-DREAM':return _dream(a,public)
        if id in SNAP:return _timing(id,a,public)
        if id not in ('CTL-OPENHBM','CTL-LITEDRAM'):return _result(None,'unknown task')
        rtl=_load('xin4_control_rtl',DATA/'rtl.py')
        return rtl.run(id,a,public,DB,PRIVATE,verify_file,EVIDENCE)
    except (ValueError,RecursionError,TypeError,OverflowError):return _result(False,'格式、类型或受限表达式无效')
    except (OSError,RuntimeError,ImportError,subprocess.SubprocessError,KeyError) as exc:return _result(None,'需复核工具环境或冻结文件 '+type(exc).__name__)
