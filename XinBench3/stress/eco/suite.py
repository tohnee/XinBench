"""Independent ECO stress tasks. No HDL from candidates and no model dependencies."""
from __future__ import annotations
import collections, hashlib, itertools, json, os, random, shutil, subprocess, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
TOOLS=ROOT.parents[2]/"dram-bench/vault/v20/isolated-tools"
X="XB3-ECO-FOLD"
R="XB3-ECO-REPAIR"
IDS=(X,R)
LIMITS={X:dict(area=34,arrival=4,fanout=2,toggles=3450),
        R:dict(area=150,arrival=8,fanout=6)}
SW=256
# Output bits in little-endian order. Independent of the reference construction.
SUPPORTS=((0,3,4,7,8,9,13,14),(1,2,4,7,8,12,13,15),(1,2,5,6,10,11,12,15),(0,3,5,6,9,10,11,14),
          (2,3,6,7,10,13,14,15),(0,1,6,7,9,10,12,13),(0,1,4,5,8,9,11,12),(2,3,4,5,8,11,14,15))
WEIGHT={"XOR":1,"AND":2,"OR":2,"NOT":1,"MUX":4}
def gold(id):
    if id==X:
        gates=[[i,t] for i,t in enumerate([9,12,15,14,8,11,10,13])]
        gates.extend([[24+i,28+j] for i,j in enumerate([0,1,2,3])])
        gates.extend([[24+i,28+j] for i,j in enumerate([2,3,0,1])])
        gates.extend([[32+i,32+4*(i//4)+(i+1)%4] for i in range(8)])
        gates.extend([[40+r,16+i] for i,r in enumerate([3,5,1,7,2,4,0,6])])
        return dict(gates=gates,out=list(range(48,56)))
    if id==R:
        return dict(decode=[["N",1],["N",0],["O",1,2],["O",6,0],["A",1,5],
                            ["O",8,2],["A",2,4],["O",0,4],["A",2,11],["A",10,5]],
                    t=[7,6,9,2,12,10,13,3],mux=[["a",0,1],["c",2,3],["b",4,5]],out=6)
    raise ValueError(id)
def bad(id):
    """Correct functions. Independent parity trees waste area; a serial repair cascade misses timing."""
    if id==X:
        g=[];out=[]
        for i,cols in enumerate(SUPPORTS):
            row=list(cols)
            while len(row)>1:
                stage=[]
                for a,b in zip(row[::2],row[1::2]):
                    stage.append(24+len(g));g.append([a,b])
                row=stage
            out.append(24+len(g));g.append([row[0],16+i])
        return dict(gates=g,out=out)
    a=gold(id)
    a["mux"]=[["a",0,1],["b",4,2],["c",5,3]]
    return a
def visible_only(id):
    a=gold(id)
    if id==X:a["gates"][-1][1]=22
    else:a["t"][-1]=-1
    return a

def alternative(id):
    """Other exact-function designs. Different parity sharing, or decode Gray to binary first."""
    if id==X:
        g=gold(id)["gates"][:8]
        pairs=[(0,7),(3,4),(1,4),(2,7),(1,6),(2,5),(0,5),(3,6)]
        g.extend([[24+a,24+b] for a,b in pairs])
        for cols in SUPPORTS:
            g.append([32+j for j,(a,b) in enumerate(pairs) if a in cols and b in cols])
        g.extend([[40+i,16+i] for i in range(8)])
        return dict(gates=g,out=list(range(48,56)))
    a=gold(id)
    a.update(decode=[["X",3,2],["X",4,1],["X",5,0],["O",3,4],["O",7,5],["O",8,6],
                     ["A",5,6],["O",7,10],["O",5,6],["A",4,12],["O",3,13],["A",4,5],
                     ["O",3,15],["A",15,6],["O",3,17]],t=[9,8,11,7,14,16,18,3])
    return a

class Invalid(ValueError):pass
def need(flag,msg):
    if not flag:raise Invalid(msg)
def sized(a,lower,upper,name):
    need(type(a)==list and lower<=len(a)<=upper,name+" 数组长度不合要求")
def index(v,bound,name,low=0):
    need(type(v)==int and low<=v<bound,name+" 引用了非法编号或后续节点")
    return v
def net_x(a):
    need(type(a)==dict and set(a)=={"gates","out"},"需要 gates 和 out")
    g=a["gates"];o=a["out"];sized(g,1,80,"gates");sized(o,8,8,"out")
    body=[f"module dut(input [{23}:0] x,output [7:0] y", "\x60ifdef TRACE",
          f",output [{len(g)-1}:0] taps","\x60endif",");"]
    nets=[f"x[{j}]" for j in range(24)]
    for i,v in enumerate(g):
        sized(v,2,2,"XOR")
        p,q=[nets[index(z,len(nets),f"gates[{i}]")] for z in v]
        body.append(f"wire w{i}={p}^{q};")
        nets.append(f"w{i}")
    for i,n in enumerate(o):body.append(f"assign y[{i}]={nets[index(n,len(nets),'out')]};")
    body.append("\x60ifdef TRACE")
    for i in range(len(g)):body.append(f"assign taps[{i}]=w{i};")
    body.extend(["\x60endif","endmodule"])
    return "\n".join(body)+"\n",len(g)
def net_r(a):
    need(type(a)==dict and set(a)=={"decode","t","mux","out"},"需要 decode、t、mux 和 out")
    g=a["decode"];t=a["t"];mux=a["mux"]
    sized(g,1,32,"decode");sized(t,8,8,"t");sized(mux,1,8,"mux")
    body=["module dut(input [22:0] x,output [31:0] y);"]
    for lane,prefix in enumerate("abc"):
        nets=[f"x[{11+4*lane+j}]" for j in range(4)]
        def get(q):
            index(q,len(nets),"decode/t",-1)
            return "1'b0" if q==-1 else nets[q]
        for i,v in enumerate(g):
            sized(v,2,3,"decode")
            op=v[0]
            need(type(op)==str and op in {"A","O","N","X"},"未知逻辑原语")
            need(len(v)==(2 if op=="N" else 3),"运算元数量不符")
            e=("~"+get(v[1]) if op=="N" else get(v[1])+{"A":"&","O":"|","X":"^"}[op]+get(v[2]))
            body.append(f"wire {prefix}{i}={e};")
            nets.append(f"{prefix}{i}")
        for i,n in enumerate(t):body.append(f"assign y[{8+lane*8+i}]={get(n)};")
    for i in range(8):
        nets=[f"x[{i+j}]" for j in range(4)]
        for j,v in enumerate(mux):
            sized(v,3,3,"mux");sel,u,w=v
            need(type(sel)==str and sel in ("a","b","c"),"选择信号须为 a、b、c")
            p,q=[nets[index(z,len(nets),"mux")] for z in (u,w)]
            body.append(f"wire f{i}_{j}=y[{8+8*'abc'.index(sel)+i}]?{p}:{q};")
            nets.append(f"f{i}_{j}")
        body.append(f"assign y[{i}]={nets[index(a['out'],len(nets),'out')]};")
    body.append("endmodule")
    return "\n".join(body)+"\n",0

def workload():
    for j in range(SW):
        p=17*(j%16)|((j//16)*13<<8)
        q=((j*19)^(j>>1))&127
        yield p|(q<<16)|((q>>6)<<23)
def xy(x):
    return sum((sum((x>>b)&1 for b in (*cols,16+i))%2)<<i for i,cols in enumerate(SUPPORTS))
def gray(v):return v^(v>>1)
def repair(cuts,data):
    """Delete bad physical positions, rather than decoding Boolean thresholds."""
    dropped={c+j for j,c in enumerate(cuts)}
    keep=[j for j in range(11) if j not in dropped]
    y=sum(((data>>j)&1)<<i for i,j in enumerate(keep))
    x=data
    for j,n in enumerate(cuts):
        x|=gray(n)<<(11+j*4)
        y|=((1<<n)-1)<<(8+j*8)
    return x,y
def vectors(id,hidden):
    if id==X:
        row=[(x,xy(x)) for x in workload()]
        if hidden:
            rng=random.Random(98237)
            extra=[0,0xffffff]+[1<<i for i in range(24)]+[rng.randrange(1<<24) for _ in range(640)]
            row.extend((x,xy(x)) for x in extra)
        return row
    row=[]
    for c in itertools.combinations_with_replacement(range(8),3):
        for d in (0x555,0x39c):row.append(repair(c,d))
    if hidden:
        rng=random.Random(166301)
        for c in itertools.combinations_with_replacement(range(9),3):
            for d in [0,2047]+[1<<i for i in range(11)]+[rng.randrange(2048) for _ in range(4)]:
                row.append(repair(c,d))
    return row

def tool(name):
    sub="oss-cad-suite" if name=="yosys" else "iverilog-v13"
    p=TOOLS/sub/"bin"/name
    if not p.is_file():p=shutil.which(name)
    if not p or not os.access(p,os.X_OK):raise RuntimeError("missing "+name)
    return str(Path(p).absolute())

def call(work,name,*args):
    p=subprocess.run([tool(name),*args],cwd=work,env=dict(HOME=str(work),TMPDIR=str(work),PATH="/usr/bin:/bin:/usr/sbin:/sbin",LC_ALL="C",OMP_NUM_THREADS="1"),
                     stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=45)
    if p.returncode:raise RuntimeError(name+" tool failure "+p.stdout[-480:])
    return p.stdout

def simulate(work,id,ntaps,hidden):
    ni,no=(24,8) if id==X else (23,32)
    seq=vectors(id,hidden)
    inputs="".join(f"{(x<<no)|y:x}\n" for x,y in seq)
    (work/"stim.hex").write_text(inputs)
    tapdecl=(f"wire [{ntaps-1}:0] taps; reg [{ntaps-1}:0] prev;" if ntaps else "")
    tapmeasure=(f"if(j>0 && j<{SW}) for(k=0;k<{ntaps};k=k+1) edges=edges+(prev[k]^taps[k]); prev=taps;" if ntaps else "")
    tb=f"""module tb;
 reg [{ni-1}:0] x;
 wire [{no-1}:0] y;
 reg [{no-1}:0] answer;
 reg [{ni+no-1}:0] vec [0:{len(seq)-1}];
 integer wrong,j,k,edges,first;
 reg [{no-1}:0] got;
 {tapdecl}
 dut design_u(x,y{",taps" if ntaps else ""});
 initial begin
  $readmemh("stim.hex",vec);
  wrong=0;edges=0;first=-1;got=0;
  for(j=0;j<{len(seq)};j=j+1)begin
    {{x,answer}}=vec[j];#1;
    if(y!==answer)begin
      wrong=wrong+1;
      if(first<0)begin first=j;got=y;end
    end
    {tapmeasure}
  end
  $display("GATE %d %d %d %h",wrong,edges,first,got);
  $finish;
 end
endmodule"""
    (work/"tb.sv").write_text(tb)
    call(work,"iverilog","-g2012","-DTRACE","-s","tb","-o","sim","dut.sv","tb.sv")
    lines=[l for l in call(work,"vvp","sim").splitlines() if l.startswith("GATE ")]
    if len(lines)!=1:raise RuntimeError("ambiguous simulation")
    _,bad,tog,pos,got=lines[0].split()
    wrong=int(bad);where=int(pos)
    if not 0<=wrong<=len(seq) or (wrong>0)!=(where>=0):raise RuntimeError("missing observation")
    m=dict(vectors=len(seq),wrong=wrong,stimulus_sha256=hashlib.sha256(inputs.encode()).hexdigest())
    if id==X:m["toggles"]=int(tog)
    feedback=""
    if wrong:
        feedback="隐藏与公开联合验收出现功能不一致。"
        if not hidden:
            x,y=seq[where]
            feedback=f"首个不一致样本 #{where}，x=0x{x:x}，应为 0x{y:x}，实际 0x{got}。"
    return m,feedback

def synth(work,id):
    call(work,"yosys","-q","-p","read_verilog -sv dut.sv; hierarchy -check -top dut; proc; opt_clean; techmap; opt_clean; check -assert; write_json net.json")
    dut=json.loads((work/"net.json").read_bytes())["modules"]["dut"]
    kind=collections.Counter()
    arrivals={"0":0,"1":0}
    fanout=collections.Counter()
    ports=dut["ports"]
    for j,b in enumerate(ports["x"]["bits"]):
        arrivals[b]=(int(j>=16)*3 if id==X else int(j<11)*4)
    for b in ports["y"]["bits"]:
        if type(b)==int:fanout[b]+=1
    todo=list(dut["cells"].values())
    while todo:
        waiting=[]
        for c in todo:
            op=c["type"].removeprefix("$_").removesuffix("_")
            if op not in WEIGHT:raise RuntimeError("unsupported post-map cell "+op)
            pins={k:v[0] for k,v in c["connections"].items()}
            out=pins.pop("Y")
            if not all(v in arrivals for v in pins.values()):
                waiting.append(c);continue
            kind[op]+=1
            for b in pins.values():
                if type(b)==int:fanout[b]+=1
            arrivals[out]=max(arrivals[b]+(3 if pin=="S" else 2 if op=="MUX" else 1) for pin,b in pins.items())
        if len(waiting)==len(todo):raise RuntimeError("cyclic or unknown net")
        todo=waiting
    times=[arrivals[p] for p in ports["y"]["bits"]]
    return dict(cells=dict(kind),area=sum((3 if id==R and k=="XOR" else WEIGHT[k])*n for k,n in kind.items()),
                fanout=max(fanout.values(),default=0),arrival=max(times),output_arrival=times)

def evaluate(id,answer,hidden):
    if id not in IDS or type(hidden)!=bool:raise ValueError("unexpected test selection")
    try:
        design,count=(net_x if id==X else net_r)(answer)
        with tempfile.TemporaryDirectory(prefix=".eco-",dir=ROOT) as td:
            w=Path(td)
            (w/"dut.sv").write_text(design)
            m,feedback=simulate(w,id,count,hidden)
            m.update(synth(w,id))
        m["rtl_sha256"]=hashlib.sha256(design.encode()).hexdigest()
        m["limits"]=dict(LIMITS[id])
        over={k:m[k]-v for k,v in LIMITS[id].items() if m[k]>v}
        m["over"]=over
        cost="，".join(f"{k}={m[k]}/{b}" for k,b in LIMITS[id].items())
        ok=not m["wrong"] and not over
        score=(60*(1-m["wrong"]/m["vectors"]) if m["wrong"] else
               60+40*sum(m[k]<=b for k,b in LIMITS[id].items())/len(LIMITS[id]))
        return dict(passed=ok,score=round(score,4),feedback=(feedback or "本组功能通过。")+cost,metrics=m)
    except Invalid as exc:
        return dict(passed=False,score=0,feedback=str(exc),metrics=dict(invalid=True))
    except (OSError,subprocess.SubprocessError,KeyError,IndexError,ValueError) as exc:
        raise RuntimeError("ECO infrastructure fault: "+str(exc)) from exc

COMMON="""
提交一个 JSON 对象，只含规定字段。不交 HDL、解释或代码围栏，所有节点编号都须为 JSON 整数，编号从 0 起。每个门只能引用原始输入和此前定义的节点，不允许前向引用。按位计算，最低位为第 0 位。
判分先用 Icarus Verilog 逐向量核对全部输出，再用 Yosys 0.70+286 执行 read_verilog -sv、hierarchy -check -top dut、proc、opt_clean、techmap、opt_clean、check -assert 和 write_json，按综合后通用单元及引脚连接计量。不得依赖工具自动重排或共享表达式。每个网的扇出按其负载输入引脚数加连接的输出端口位数计算，原始输入网也计，常量网不计。到达时间为各输入到达时间加相应弧延时后取最大值，直接接线无延时，检查所有输出位的最大值。
公开反馈可用于调试，最终验收包含公开样本和独立功能检查。必须功能全对、所有资源约束同时通过。非法提交记 0，出现功能错时为 60 乘正确向量比例。功能全对获得 60 分，另外 40 分在本题各项预算间等分。得分保留四位小数，只有全部通过才算成功。"""

def cases():
    tap_table="\n".join(f"y[{j}]  {j+16}  "+" ".join(map(str,cols)) for j,cols in enumerate(SUPPORTS))
    fold=f"""多银行存储控制器 ECO：修复地址折叠网络。输入是一条 24 位行地址。保留低 16 位不变，另外生成 8 位银行索引 y。本题只要求生成 y。每一行左边是输出位，后面列出了使该输出取异或的全部输入位编号。
{tap_table}
所有 24 位地址均须满足该映射。现有设计逐位独立搭树，无法满足面积。需设计一个共享信号的无寄存器二输入 XOR 网络。输入 0 至 15 到达时间为 0，输入 16 至 23 到达时间为 3，每个 XOR 面积为 1、两输入延时均为 1。
提交字段 gates 是 1 至 80 行的数组。第 j 行为 [u,v]，表示将节点 u 与 v 异或后产生编号 24+j。字段 out 是长度为 8 的编号数组，依次给 y[0] 至 y[7]。输入与中间结果都可引用。格式示意为 {{"gates":[[0,1],[2,24]],"out":[25,24,2,3,4,5,6,7]}}，仅说明编号。
四项硬预算为面积至多 {LIMITS[X]['area']}、最迟到达 {LIMITS[X]['arrival']}、最大扇出 {LIMITS[X]['fanout']}、测量窗口总翻转至多 {LIMITS[X]['toggles']}。
翻转代理用同一个公开带状地址流。对 j=0 至 255，依次令 p=17*(j%16)+256*13*floor(j/16)，q=((19*j)^(j>>1))&127，地址 x=p+(q<<16)+((q>>6)<<23)，其中 ^ 为按位异或，& 为按位与，左右移均是逻辑移位。比较每对相邻地址下已经稳定的各个已声明 XOR 节点值，每个翻转计 1，第一拍不计，无毛刺计费。直接导线、输入、输出复制不另计。这里按提交的 gates 计全部节点，含未使用节点。只在仿真观测节点，综合时移除这些观测线。两种测试的翻转预算都仅测这 256 拍。公开功能只用这个流，最终功能也验证所有输入位的独立作用与混合地址。"""
    repair=f"""SRAM 良率修复 ECO：将 11 条物理列读出重排为 8 条逻辑列，丢弃 3 条坏列。工厂为每个子阵列写入三个有序切点 0≤a≤b≤c≤8，分别表示每条坏列之前有多少条好列。因此丢弃物理编号 a、b+1、c+2，其余按原顺序输出。切点可相同，表示相邻坏列。三个切点分别以四位反射格雷码 g=n^(n>>1) 输入，^ 是按位异或。只考虑合法切点，其余格雷码是无关项。
11 位读出数据为 D，低位 D[0] 对应物理第 0 列。每个切点 n 还要输出一个 8 位诊断字 T，T[i] 当且仅当 n>i 时为 1，不能只保证数据重排正确。仿真输入 x 的高至低拼接顺序为 g(c)、g(b)、g(a)、D；输出 y 的高至低拼接顺序为 T(c)、T(b)、T(a)、逻辑数据字节。
提交四个字段。逻辑模板按下述规则在物理上复制，各副本分别计费。
1. decode 为 1 至 32 行数组，是三个格雷码解码器共用的设计模板。原始编号 0 至 3 对应本切点格雷码的位 g[0] 至 g[3]。每行是 ["N",u] 取反、["A",u,v] 与、["O",u,v] 或、["X",u,v] 异或中的一种。第 j 行生成编号 4+j。解码器允许用编号 -1 表示常量 0。
2. t 为 8 个解码器节点编号，依次接本切点的诊断位 T[0] 至 T[7]。可直连输入，也可用 -1。
3. mux 是 1 至 8 行数组，是八个逻辑列共用的选择网络模板。对于输出列 i，原始编号 0 至 3 分别代表 D[i]、D[i+1]、D[i+2]、D[i+3]。每行是 [s,u,v]，s 只能为字符串 "a"、"b" 或 "c"，选择对应切点的 T[i] 作为控制。控制为 1 选 u，为 0 选 v。第 j 行生成本模板局部编号 4+j。选择网络的数据端只能引用本模板的原始数据及前序选择器，不允许常量。
4. out 为一个选择网络局部编号，给出该列最终数据来源。例子 {{"decode":[["N",0]],"t":[4,4,4,4,4,4,4,4],"mux":[["a",0,1]],"out":4}} 仅说明格式。
格雷码输入及常量到达为 0，列读出数据到达为 4。N 面积 1，A、O 各 2，X 面积 3，这四类门延时都为 1。MUX 面积 4，数据输入弧延时 2，控制弧延时 3。三个硬预算为总面积至多 {LIMITS[R]['area']}、最迟到达 {LIMITS[R]['arrival']}、最大扇出 {LIMITS[R]['fanout']}。诊断字直连输出端口也消耗扇出。
公开测试枚举所有切点均在 0 至 7 的有序组合，读出数据用 0x555、0x39c。最终枚举完整的合法切点组合，包括 8，加入全零、全一、每个物理输入独立置位和随机读出。"""
    return [dict(id=i,title=title,prompt=spec+COMMON,source=url,
                 tier="独立压力组，原创数字 ECO，真实 RTL 仿真和综合后结构计量")
            for i,title,spec,url in [(X,"多银行地址折叠的共享网络",fold,"https://home.engineering.iastate.edu/~zzhang/publications/tr00-micro-interleave.pdf"),
                                      (R,"冗余列格雷码解码与读出重排",repair,"https://patents.google.com/patent/US20080112237A1/en")]]

