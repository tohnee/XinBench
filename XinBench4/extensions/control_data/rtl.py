"""Compile structural edits against pinned upstream modules. No raw HDL/Python submitted."""
from pathlib import Path
import ast,hashlib,itertools,math,os,random,re,shutil,subprocess,tarfile,tempfile

ROOT=Path(__file__).resolve().parents[3]
DB=Path(os.environ.get('DRAM_BENCH',ROOT/'dram-bench')).resolve()
ARCHIVE='vault/v12/timing/OpenHBM.tgz'
OH='OpenHBM-edd3e975bd81dfe272f72851273e46d3671dbf31/hw/ip/hbm4_ctrl/rtl/'
def sources(f):
    if hashlib.sha256(f.read_bytes()).hexdigest()!='4a910efacd5802e10f0a912ee332c20c91340bf448e1b4107245e0d31feb22e4':raise RuntimeError('source lock')
    with tarfile.open(f) as z:
        return {k:z.extractfile(OH+'hbm4_ctrl_'+k+'.sv').read().decode().splitlines() for k in ('pkg','bank_fsm','ras','pmu')}

def context():
    # Numbered upstream context is generated locally, not bundled in the adapter.
    src=sources(DB/ARCHIVE)
    snippets=[]
    for k in ['bank_fsm','ras','pmu']:
        snippets.append('hbm4_ctrl_'+k+'.sv')
        snippets.extend(f'{j}: {s}' for j,s in enumerate(src[k],1))
    return '\n'.join(snippets)

OPEN="""OpenHBM 单 bank 控制器 + RAS + PMU 跨文件修复。以下是 Netie Open HBM Authors 2026 Apache-2.0 版本的带行号源文件。用指定受限编辑语言提交最小补丁。本地回归合同，非上游已确认工单。每项修复必须对所有可达信号组合成立；有些可编辑点本来就正确，请保留。没有改变背压来源、时序参数、计数器或命令输出的权限。
1) 在 S_RCD 和 S_ACTIVE，只有刷新已挂起、已满足 tRAS 且该行没有尚欠的读或写时才能提前转预充电。已接收的列请求须在任意有限命令背压下恰好交付一次。其他阶段原有刷新策略不变。
2) 深度8 FIFO 的 CE 与 UE 互斥。满时若同步成功弹出队首，须允许同拍新事件写入，不能丢日志。入口均遵守同一约束，空时禁止弹出。满与空不会同时为真。
3) PMU 窗口1024拍，阈值768。窗口末拍的活动也应计入当拍节流判断，PMU_GATED 唤醒条件不变，不改窗口边界比较。
仅交严格 JSON 对象，键为要改的条件位置，值为布尔表达式字符串，未改位置省略。每个表达式最长120字符，限下列单比特变量、括号和 Python 位操作符 ~ & ^ |，优先级同 Python，禁止文字常量。每个编辑会写入对应原始模块，执行 Icarus 时序仿真和独立穷举条件验证。
B98 B133 B145 B208 对应 bank_fsm 行号的整个 if 条件，用 r=refr_pending_d, t=(ras_cnt_q>=P_T_RAS), d=pend_rd_q, w=pend_wr_q。
R92 R105 R113 对应 ras 行号的整个 if 条件，用 f=log_full, e=log_empty, p=log_pop_i。
P36 仅替换 pmu 行36左侧阈值比较，P47 替换该行整个 if 条件。用 a=已计数>=阈值, b=已计数恰为阈值减一, v=cmd_valid_i。
Agent 获得公开仿真分组摘要，终验另加封存场景与条件等价验证。
"""
LITE="""LiteDRAM DDR4 历史工单重建，基础提交 eb6c39e。高速配置初始化固定发 MR6=4 周期，可能早于颗粒需要的列间隔。用下列结构化补丁让三文件代码向后兼容，并在不改变控制器 tCCD(sys_clk) 的情况下，将模块精确 tCCD_L 写入 MR6。上游回归外还要通过工程边界测试。仅提交严格 JSON 对象，含 slot 整数和另外四个字符串。
common.py 的 TimingSettings 尾部参数目前为 (...,tZQCS,nWR=None,tRTP=None)，构造器自动保存所有实参为属性。slot 取 0/1/2，将可选参数 nCCD=None 插在 nWR 之前、nWR 与 tRTP 之间、或 tRTP 之后，既有位置参数的语义必须不变。
modules.py 新增 nCCD 的表达式键 module。若模块未提供 tCCD，框架直接存 None，否则表达式输入 ck(器件给定的最少 DRAM 周期数), ps(器件最少间隔，整数皮秒), period(已舍入到整数皮秒的 DRAM 周期)。要求存放同时满足两种最小间隔的最少整周期，不在此处施加 MR6 上下限。
init.py 中原来的 mr6=format_mr6(4) 替换为 mr6=format_mr6(表达式)，键 init。输入 n(新 nCCD)、t(旧 tCCD 系统周期)、ph(每系统周期对应 DRAM 时钟数)，缺值统一用 -1。优先采用 n，否则用实际控制器允许的间隔，否则用规范下限。MR6 只可编码4至8周期，历史兼容合同要求限幅到该范围，裁剪过大的请求不代表器件安全。
init.py 还要实现只读检查函数。键 decode 的表达式从 16 位寄存器 mr6 解码 DRAM 周期，A12:A10 编码为周期数减4，忽略其他位，保留码由框架另行拒绝。键 slack 返回下次控制器列命令槽位减去该解码间隔，单位 DRAM 周期，允许为负，输入 ph、t、decoded(已解码周期)。
四个表达式每个限180字符，使用 Python 整数表达式，允许各自列明的变量、0..65535 整数、括号、+ - * // % & | ^、右移 >> 常数0..16、min(x,y) max(x,y)、单个比较和 x if 条件 else y，可嵌套。只按整数判分。示例 module 在 ck=4, ps=5000, period=1200 时应返回5。Agent 公开反馈仅涉及公开样例和一条上游回归。
"""
PROMPTS={'CTL-OPENHBM':OPEN+context(),'CTL-LITEDRAM':LITE}
V={
'B':{'r':'refr_pending_d','t':'(ras_cnt_q >= P_T_RAS)','d':'pend_rd_q','w':'pend_wr_q'},
'R':{'f':'log_full','e':'log_empty','p':'log_pop_i'},
'P':{'a':"active_cnt_q >= PmuCtrW'(PmuThreshold)",'b':"active_cnt_q == PmuCtrW'(PmuThreshold-1)",'v':'cmd_valid_i'}}
OPS={ast.BitAnd:'&',ast.BitOr:'|',ast.BitXor:'^'}
INTOPS=OPS|{ast.Add:'+',ast.Sub:'-',ast.Mult:'*',ast.FloorDiv:'//',ast.Mod:'%',ast.RShift:'>>'}
CMP={ast.Eq:'==',ast.NotEq:'!=',ast.Lt:'<',ast.LtE:'<=',ast.Gt:'>',ast.GtE:'>='}
def check(cond):
    if not cond:raise ValueError('bad candidate')
def out(ok,msg):return {'pass':ok,'feedback':msg}
def parse(expr,variables,sv=False):
    check(type(expr) is str and len(expr)<=(120 if sv else 180) and expr.isascii())
    try:tree=ast.parse(expr.strip(),mode='eval').body
    except (SyntaxError,ValueError) as e:raise ValueError from e
    check(sum(1 for _ in ast.walk(tree))<100)
    def gen(n):
        if isinstance(n,ast.Name) and n.id in variables:return '('+variables[n.id]+')'
        if isinstance(n,ast.BinOp) and type(n.op) in (OPS if sv else INTOPS):
            if isinstance(n.op,ast.RShift):check(type(n.right)==ast.Constant and type(n.right.value) is int and 0<=n.right.value<=16)
            return '('+gen(n.left)+INTOPS[type(n.op)]+gen(n.right)+')'
        if isinstance(n,ast.UnaryOp) and type(n.op) in ((ast.Invert,) if sv else (ast.USub,ast.UAdd)):
            return '('+{ast.Invert:'~',ast.USub:'-',ast.UAdd:'+'}[type(n.op)]+gen(n.operand)+')'
        if not sv:
            if isinstance(n,ast.Constant) and type(n.value) is int and 0<=n.value<=65535:return str(n.value)
            if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('max','min') and len(n.args)==2 and not n.keywords:
                return n.func.id+'('+gen(n.args[0])+','+gen(n.args[1])+')'
            if isinstance(n,ast.IfExp):return '('+gen(n.body)+' if '+gen(n.test)+' else '+gen(n.orelse)+')'
            if isinstance(n,ast.Compare) and len(n.ops)==1 and type(n.ops[0]) in CMP:return '('+gen(n.left)+CMP[type(n.ops[0])]+gen(n.comparators[0])+')'
        raise ValueError('not whitelisted')
    return gen(tree),tree

def bit(node,values):
    if isinstance(node,ast.Name):return values[node.id]
    if isinstance(node,ast.UnaryOp):return 1-bit(node.operand,values)
    a,b=bit(node.left,values),bit(node.right,values)
    return {ast.BitAnd:a&b,ast.BitOr:a|b,ast.BitXor:a^b}[type(node.op)]

def env(path):
    return dict(PATH='/usr/bin:/bin:/opt/homebrew/bin',HOME=str(path),TMPDIR=str(path),LANG='C',PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
def cases(seed):
    rows=[[0,1,18,4,25,0],[0,2,19,5,25,1],[0,2,9,145,25,1],[1,255,256,256,0,0],[1,256,255,256,0,0],[1,127,0,0,0,0],[2,767,1,11,20,0],[2,766,1,11,20,0],[2,768,0,11,20,0]]
    if seed:
        rng=random.Random('openhbm'+seed)
        for i in range(36):
            a=rng.randint(1,10)
            rows.append([0,a,a+rng.randint(7,48),a+rng.choice([2,7,14,24,60,140]),rng.randrange(22,50),i%2])
            j=rng.randint(8,16); ce=rng.getrandbits(8); last=1<<j
            rows.append([1,ce+(last if i%2 else 0),(255^ce)+(last if not i%2 else 0),1<<rng.randint(2,j),0,0])
            rows.append([2,rng.randint(763,771),rng.randrange(2),rng.randrange(1023),rng.choice([13,20,23,25,32,43,67]),0])
    return rows
def hbm(a,public,db,seed,verify,path):
    files=sources(verify(ARCHIVE))
    defaults={'B98':'r','B133':'r&t','B145':'r&t','B208':'r','R92':'~f','R105':'~f','R113':'p&~e','P36':'a','P47':'v'}
    check(set(a)<=set(defaults))
    contract=True
    for key,g in (defaults|a).items():
        k=key[0]
        code,node=parse(g,V[k],True)
        for vals in itertools.product([0,1],repeat=len(V[k])):
            x=dict(zip(V[k],vals))
            if k=='B':
                r,t,d,w=vals; expected=r if key in ('B98','B208') else r and t and not (d or w)
            elif k=='R':
                f,e,p=vals
                if f and e:continue
                expected=(p and not e) if key=='R113' else (not f or (p and not e))
            else:
                u,b,v=vals
                if u and b:continue
                expected=v if key=='P47' else u or (b and v)
            if bit(node,x)!=expected:contract=False
        if key in a:
            module=files[{'B':'bank_fsm','R':'ras','P':'pmu'}[k]]; line=int(key[1:])-1
            original=module[line]
            if key=='P36':replacement=original.replace(V['P']['a'],code)
            else:replacement=re.sub(r'if \(.*\) begin',f'if ({code}) begin',original)
            if original==replacement:raise RuntimeError('source mismatch')
            module[line]=replacement
    units=[]
    for k,src in files.items():
        raw='\n'.join(src)+'\n'
        if k=='bank_fsm':
            # Icarus compatibility for the unedited enum ternary.
            raw=raw.replace('cmd_o       = lat_we_d ? WR : RD;', 'if (lat_we_d) cmd_o = WR; else cmd_o = RD;')
        (path/(k+'.sv')).write_text(raw); units.append(k+'.sv')
    def tool(k):
        f=db/'vault/v20/isolated-tools/iverilog-v13/bin'/k
        return str(f) if f.exists() else shutil.which(k) or k
    subprocess.run([tool('iverilog'),'-g2012','-s','tb','-o','sim',*units,str(verify('tools/v15/observe.sv'))],cwd=path,env=env(path),capture_output=True,timeout=25,check=True)
    tests=cases(seed)
    res=subprocess.run([tool('vvp'),'sim'],input=''.join(' '.join(map(str,row))+'\n' for row in tests),text=True,cwd=path,env=env(path),capture_output=True,timeout=35)
    if res.returncode:
        if 'FATAL:' in res.stdout:return out(False,'时序仿真协议断言失败')
        raise RuntimeError('vvp')
    lines=[s for s in res.stdout.splitlines() if s[:2] in ('B ','R ','P ')]
    if len(lines)!=len(tests):raise RuntimeError('incomplete')
    bad=[0,0,0]
    for (k,u,v,w,_,_),line in zip(tests,lines):
        if line[0]!='BRP'[k]:raise RuntimeError('bad harness')
        result=list(map(int,line.split()[1:]))
        if k==0:want=[1,1,1,int(w<128),int(w<128)]
        if k==1:want=[u.bit_count(),v.bit_count(),u|v]
        if k==2:want=[int(u+v>=768)]
        bad[k]+=int(result!=want)
    if public:return out(not any(bad),f'公开仿真三组失败数 Bank/RAS/PMU {bad}，未进行条件等价验证')
    return out(not any(bad) and contract,'时序和条件通过' if not any(bad) and contract else '时序或条件失败')
def _replace(file,old,new):
    src=file.read_text()
    if src.count(old)!=1:raise RuntimeError('source changed')
    file.write_text(src.replace(old,new))
def litedram(a,public,db,seed,verify,path):
    params={'module':'ck ps period','init':'n t ph','decode':'mr6','slack':'ph t decoded'}
    check(set(a)==set(params)|{'slot'} and type(a['slot']) is int and 0<=a['slot']<=2)
    code={k:parse(a[k],{name:name for name in v.split()})[0] for k,v in params.items()}
    for phase,folder in [('base','litedram'),('final','test')]:
        with tarfile.open(verify(f'vault/v6/pr481{phase}.tgz')) as z:
            for m in z:
                parts=Path(m.name).parts
                if len(parts)<3 or parts[1]!=folder or '..' in parts or m.name.startswith('/') or not m.isfile():continue
                dst=path.joinpath(*parts[1:])
                dst.parent.mkdir(parents=True,exist_ok=True)
                dst.write_bytes(z.extractfile(m).read())
    root=path/'litedram'
    args=['nWR=None','tRTP=None']
    args.insert(a['slot'],'nCCD=None')
    _replace(root/'common.py','tZQCS, nWR=None, tRTP=None):','tZQCS, '+', '.join(args)+'):')
    _replace(root/'modules.py','class Timing(namedtuple',f"""def _v4_module(ck, ps, period):
    return {code['module']}

class Timing(namedtuple""")
    old='            nWR   = self.ck_ns_to_dram_cycles(self.get("tWR")),'
    _replace(root/'modules.py',old,old+'''
            nCCD = None if self.get("tCCD") is None else _v4_module(self.get("tCCD").ck,
                round(self.get("tCCD").ns*1000),round(1e12/(self.clk_freq*self.rate_frac.denom))),''')
    _replace(root/'init.py', '    mr6 = format_mr6(4) # FIXME: tCCD', '''    _exact=getattr(timing_settings,"nCCD",None)
    _sys=timing_settings.tCCD
    mr6=format_mr6(_v4_init(-1 if _exact is None else _exact,-1 if _sys is None else _sys,phy_settings.nphases))''')
    with (root/'init.py').open('a') as f:
        for name in ('init','decode','slack'):
            f.write(f"\ndef _v4_{name}({', '.join(params[name].split())}):\n    return {code[name]}\n")
    # Tests are compiled from trusted text. The candidate is serialized solely from an AST allowlist.
    with (path/'test/test_guard.py').open('w') as f:
        f.write("""import unittest,random,inspect
from litedram.common import TimingSettings
from litedram.modules import _v4_module
from litedram.init import _v4_init, _v4_decode, _v4_slack
class Guard(unittest.TestCase):
    def test_samples(self):
        self.assertEqual(_v4_module(4,5000,1200),5)
        self.assertEqual(_v4_init(-1,3,2),6)
        self.assertEqual(_v4_decode(0x0cff),7)
        self.assertEqual(_v4_slack(4,2,6),2)
""")
        if not public:
            f.write(f"""
    def test_hidden(self):
        self.assertEqual(list(inspect.signature(TimingSettings).parameters)[-3:],['nWR','tRTP','nCCD'])
        r=random.Random({seed!r})
        for i in range(512):
            def check(a,b):
                self.assertIs(type(a),int);self.assertEqual(a,b)
            ck=r.randrange(2,10);ps=r.randrange(3200,10000);period=r.randrange(417,2001)
            check(_v4_module(ck,ps,period),max(ck,(ps+period-1)//period))
            n=r.choice([-1,-1,r.randrange(1,16)]);t=r.choice([-1,r.randrange(1,8)]);ph=r.choice([1,2,4,8])
            check(_v4_init(n,t,ph),min(8,max(4,n if n!=-1 else t*ph if t!=-1 else 4)))
            mr6=r.randrange(65536)&~(7<<10)|((i%5)<<10)
            check(_v4_decode(mr6),4+i%5)
            spacing=r.randrange(1,14)
            check(_v4_slack(ph,spacing,4+i%5),ph*spacing-(4+i%5))
""")
    suite=['test.test_init.TestInit.test_ddr4_tccd_l','test.test_guard']
    if not public:suite+=['test.test_init.TestInit.test_ddr4_write_recovery','test.test_init.TestInit.test_ddr3_dll_off']
    py=os.environ.get('XIN4_CONTROL_PYTHON',str(db/'.venv/bin/python'))
    p=subprocess.run([py,'-B','-m','unittest',*suite],cwd=path,env=env(path),capture_output=True,text=True,timeout=40)
    if 'ModuleNotFoundError' in p.stderr or 'ImportError:' in p.stderr or not re.search(r'Ran \d+ tests? in',p.stderr):raise RuntimeError('test environment')
    good=p.returncode==0 and p.stderr.strip().endswith("OK")
    if public:return out(good,'通过公开回归' if good else '公开回归未通过 '+','.join(re.findall(r'(?:FAIL|ERROR): (test_\w+)',p.stderr)[:3]))
    return out(good,'上游回归与附加检查通过' if good else '上游回归或附加检查未通过')

def run(k,a,public,db,private,verify,evidence):
    seed=None
    if not public:
        raw=(private/'seed').read_bytes()
        if hashlib.sha256(raw).hexdigest()!=evidence['commit_seed']:raise RuntimeError('seed mismatch')
        seed=raw.decode().strip()
    with tempfile.TemporaryDirectory(prefix='xb4-ctl-') as folder:
        return (hbm if k=='CTL-OPENHBM' else litedram)(a,public,db,seed,verify,Path(folder))
