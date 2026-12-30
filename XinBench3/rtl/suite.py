"""XinBench3 RTL. Every valid answer is compiled into a fixed datapath."""
from __future__ import annotations
import hashlib, json, os, random, re, shutil, subprocess, tempfile
from pathlib import Path
from itertools import combinations

ROOT=Path(__file__).resolve().parent
T=ROOT.parents[1]/"dram-bench/vault/v20/isolated-tools"
K={"XB3-RTL-"+k.upper():k for k in ("dram","fifo","ecc","nand")}
# input/output widths, expression budget, generic primitive budget
LIMITS={"dram":(10,8,68,210),"fifo":(19,20,40,350),"ecc":(27,26,48,332),"nand":(6,15,50,100)}
NAMES={"dram":"v0 w0 u0 free0 hit0 same0 v1 w1 u1 free1 hit1 same1 ge2 ge3 ge4 ge5 turn rr",
       "fifo":"v0 v1 pop empty full last oddcount rr",
       "ecc":"rd protect nz high odd full anyw",
       "nand":"req wp rb sv sf cancel idle lowwait highwait statuswait lasttry limit hi1"}
FIELDS={"dram":"safe0 safe1 pick1 service","fifo":"room1 room2 lead1 a0 a1 take bypass",
        "ecc":"fix badword commit scrub poison p1 p2 p4 p8",
        "nand":"launch denied qualified ack expire retry fail"}
TITLES={"dram":"双银行刷新与方向切换仲裁","fifo":"双入单出交错 SRAM FIFO",
        "ecc":"掩码写与 SECDED 擦洗","nand":"NAND 编程握手与限次恢复"}
SOURCES={"dram":"https://github.com/CMU-SAFARI/ramulator2",
         "fifo":"https://github.com/lowRISC/opentitan/blob/master/hw/ip/prim/rtl/prim_fifo_sync.sv",
         "ecc":"https://opentitan.org/book/hw/ip/sram_ctrl/doc/theory_of_operation.html",
         "nand":"https://docs.kernel.org/driver-api/mtdnand.html"}

def gold(id):
    k=K[id]
    if k=="dram":
        def safe(i):
            return f"v{i}&free{i}&(!turn|same{i})&((hit{i}&ge2&(!w{i}|ge3))|(ge4&(!w{i}|ge5)))"
        return dict(safe0=safe(0),safe1=safe(1),
                    pick1="(u1&!u0)|(!(u1^u0)&((hit1&!hit0)|(!(hit1^hit0)&((same1&!same0)|(!(same1^same0)&rr)))))",
                    service="!ge5&free0&free1&!safe0&!safe1")
    if k=="fifo":
        return dict(room1="empty|(!full&(!pop|oddcount))",room2="!last&!full&(!pop|empty)",
                    lead1="v1&(!v0|rr)",a0="v0&room1&(!lead1|room2)",
                    a1="v1&room1&(lead1|room2)",take="pop&(!empty|a0|a1)",bypass="take&empty")
    if k=="ecc":
        return dict(fix="odd&!high",badword="(nz&!odd)|high",
                    commit="anyw&!protect&(full|!badword)",scrub="rd&fix&!protect&!commit",
                    poison="rd&badword&!commit",p1="d0^d1^d3^d4^d6",p2="d0^d2^d3^d5^d6",
                    p4="d1^d2^d3^d7",p8="d4^d5^d6^d7")
    return dict(launch="idle&req&!wp&!cancel",denied="idle&req&wp&!cancel",
                qualified="rb&(statuswait|(highwait&hi1))",
                ack="qualified&sv&!sf&!cancel",expire="limit&!idle&!(qualified&sv)&!cancel",
                retry="!cancel&!lasttry&!wp&(expire|(qualified&sv&sf))",
                fail="(!idle&cancel)|(!retry&(expire|(qualified&sv&sf)))")

def bad(id):
    a=gold(id)
    f,v={"dram":("service","!ge2&free0&free1&!safe0&!safe1"),
         "fifo":("room1","!full"),"ecc":("scrub","rd&fix&!commit"),
         "nand":("qualified","rb&(highwait|statuswait)")}[K[id]]
    a[f]=v
    return a

class Invalid(ValueError):pass

def parse(s,allowed):
    if type(s)!=str or not (1<=len(s)<=320):raise Invalid("每个表达式须为 1 至 320 个字符的字符串")
    tokens=re.findall(r"[a-z][a-z0-9]*|[01!&^|()]|[ \t]+|.",s,re.S)
    tokens=[t for t in tokens if t.strip(" \t")]
    if len(tokens)>160:raise Invalid("表达式超过 160 个记号")
    pos=cost=0
    def take():
        nonlocal pos
        if pos>=len(tokens):raise Invalid("表达式提前结束")
        pos+=1
        return tokens[pos-1]
    def expr(level=0):
        nonlocal cost
        token=take()
        if token=="!":
            cost+=1
            left="(~"+expr(4)+")"
        elif token=="(":
            left=expr()
            if take()!=")":raise Invalid("括号不匹配")
        elif token in ("0","1"):left="1'b"+token
        elif token in allowed:left=token
        else:raise Invalid("存在非法记号或未定义信号")
        while pos<len(tokens):
            rank={"|":1,"^":2,"&":3}.get(tokens[pos],-1)
            if rank<level:break
            op=take()
            cost+=1
            left="("+left+op+expr(rank+1)+")"
        return left
    val=expr()
    if pos!=len(tokens):raise Invalid("表达式含多余记号")
    return val,cost

def render(k,answer):
    names=FIELDS[k].split()
    if type(answer)!=dict or set(answer)!=set(names):raise Invalid("字段必须恰好为 "+FIELDS[k])
    allowed=set(NAMES[k].split())
    rows=[];parity=[];total=0
    for n in names:
        if k=="ecc" and n=="p1":allowed=set("d"+str(i) for i in range(8))
        try:body,c=parse(answer[n],allowed)
        except Invalid as exc:raise Invalid(n+" "+str(exc)) from None
        total+=c
        (parity if k=="ecc" and n[0]=="p" and n!="poison" else rows).append("wire "+n+"="+body+";")
        allowed.add(n)
    if total>LIMITS[k][2]:raise Invalid(f"运算符数 {total} 超过上限 {LIMITS[k][2]}")
    template=(ROOT/(k+".sv")).read_text()
    return template.replace("// PATCH","\n ".join(rows)).replace("// PARITY","\n ".join(parity)),total

def pack(*pairs):
    value=0
    for x,bits in pairs:
        if not 0<=x<1<<bits:raise RuntimeError("reference vector overflow")
        value=(value<<bits)+int(x)
    return value

def bits(*values):
    return pack(*[(x,1) for x in values])

def dram_ref(seq):
    rows=[None,None];locks=[0,0];last=turn=rr=0;due=12
    for x in seq:
        v=[(x>>9)&1,(x>>4)&1]
        w=[(x>>8)&1,(x>>3)&1]
        row=[(x>>6)&3,(x>>1)&3]
        u=[(x>>5)&1,x&1]
        hit=[row[i]==rows[i] for i in range(2)]
        cost=[1+w[i]+2*(not hit[i]) for i in range(2)]
        ready=[i for i in range(2) if v[i] and not locks[i] and cost[i]<due and (not turn or w[i]==last)]
        win=max(ready,key=lambda i:(u[i],hit[i],last==w[i],rr==i),default=-1)
        ref=win<0 and not any(locks) and due<=4
        signals=f"due={due},locks={locks},rows={rows},lastw={last},turn={turn},rr={rr}"
        yield x, (bits(ref,win==0,win==1,win>=0 and hit[win])<<4)|due, signals, int(win>=0)
        if ref:
            due=12;locks=[2,2];rows=[None,None];turn=0
        else:
            due-=1
            if due<0:raise RuntimeError("refresh invariant")
            locks=[max(0,b-1) for b in locks];turn=int(win>=0)
            if win>=0:
                locks[win]=cost[win];last=w[win];rows[win]=row[win];rr=1-win

def fifo_ref(seq):
    q=[];head=0;rr=0
    for x in seq:
        n=len(q);pop=x&1
        data=[(x>>10)&255,(x>>1)&255]
        req=[i for i in (rr,1-rr) if x&(1<<(18-9*i))]
        sig=f"count={n},head={head%8},rr={rr}"
        re=we=0
        taken=False;out=0;admitted=[]
        if pop and n:
            taken=True;out=q.pop(0);re=1<<(head%2);head+=1
        for port in req:
            if pop and not taken:
                out=data[port];taken=True
            else:
                bank=1<<((head+len(q))%2)
                if len(q)==8 or (we|re)&bank:break
                q.append(data[port]);we|=bank
            admitted.append(port)
        if len(req)==2 and len(admitted)==1:rr=1-admitted[0]
        y=pack((bits(0 in admitted,1 in admitted,taken),3),(out,8),(n,4),
               (we,2),(re,2),(bool(admitted) and admitted[0]==1,1))
        yield x,y,sig,len(admitted)

LOC=[3,5,6,7,9,10,11,12]
def encode(byte):
    y=sum(1<<(slot-1) for i,slot in enumerate(LOC) if byte&(1<<i))
    for p in [1,2,4,8]:
        if sum(bool(y&(1<<(i-1))) for i in LOC if i&p)%2:y|=1<<(p-1)
    return y|((y.bit_count()%2)<<12)

def ecc_ref(seq):
    mem=[0]*4
    for x in seq:
        a=x>>25;rd=x>>24&1;wm=x>>22&3;locked=x>>21&1;din=x>>13&255
        raw=mem[a]^(x&8191)
        syn=0
        for i in range(1,13):
            if raw&(1<<(i-1)):syn^=i
        odd=raw.bit_count()%2
        err=bool(syn or odd)
        fix=odd and syn<=12
        badword=err and not fix
        word=raw^(1<<((syn or 13)-1)) if fix else raw
        byte=sum((1<<i) for i,slot in enumerate(LOC) if word&(1<<(slot-1)))
        mask=(0,15,240,255)[wm]
        commit=not locked and wm!=0 and (not badword or mask==255)
        if commit:byte=(byte&~mask)|(din&mask)
        scrub=rd and fix and not locked and not commit
        poison=rd and badword and not commit
        mem[a]=encode(byte) if commit or scrub else raw
        y=pack((bits(fix,badword,commit,scrub,poison),5),(byte if rd and not poison else 0,8),(mem[a],13))
        yield x,y,f"raw={raw:04x},syndrome={syn},odd={odd}",int(commit)

def nand_ref(seq):
    attempt=age=state=hi=0
    for x in seq:
        req,wp,rb,sv,sf,cancel=[x>>i&1 for i in range(5,-1,-1)]
        qual=rb and (state==3 or (state==2 and hi))
        launch=deny=ack=fail=retry=expire=0
        if state==0:
            if req and not cancel:
                if wp:deny=1
                else:launch=1
        elif cancel:fail=1
        elif qual and sv:
            if not sf:ack=1
            elif wp or attempt==2:fail=1
            else:retry=1
        elif age==7:
            expire=1
            if wp or attempt==2:fail=1
            else:retry=1
        y=pack((bits(launch,deny,qual,ack,fail,retry,expire),7),(state,2),(attempt,2),(age,4))
        yield x,y,f"st={state},attempt={attempt},age={age},hi1={hi}",ack
        if launch or retry:
            state=1;attempt=attempt+1 if retry else 0;hi=age=0
        elif fail or ack or not state:attempt=age=state=hi=0
        else:
            age+=1
            if state==1:
                if not rb:state=2
            elif not rb:state=2;hi=0
            elif qual:state=3;hi=0
            else:hi=1

REF=dict(dram=dram_ref,fifo=fifo_ref,ecc=ecc_ref,nand=nand_ref)

def stimulus(k,private):
    """Independent episodes. Every episode starts with an explicit synchronous reset."""
    seed=(0x3043861 if private else 0x223429)+list(NAMES).index(k)*619
    r=random.Random(seed)
    if k=="dram":
        # Storm, empty maintenance windows, urgent misses, ping-pong and switch bubbles.
        if not private:
            yield [0]*14+[0b1000010000]*19+[0b1100010111,0b1000011101]*17
        else:
            for w in (0,1):
                for u in (0,1):
                    q=(1<<9)|(w<<8)|(u<<5)|(1<<4)|((1-w)<<3)|(1-u)
                    yield [q]*31+[q^0b0011000110]*18
            yield list(range(1024))
        for _ in range(11 if private else 1):
            seq=[]
            for j in range(119 if private else 75):
                high=r.randrange(2)
                word=r.randrange(1024)
                if high:word|=528
                if j%11 in (0,1):word&=~198
                seq.append(word)
            yield seq
    if k=="fifo":
        def op(c):
            return pack((c>>2,1),(r.randrange(256),8),(c>>1&1,1),(r.randrange(256),8),(c&1,1))
        if not private:yield list(map(op,[7,7,7,6,6,6,7,7,1,6,7,5,3,3,7]+[1]*9))
        else:
            for n in range(9):
                for c in range(8):
                    yield list(map(op,[4]*n+[c]+[1]*10))
        for _ in range(9 if private else 1):
            yield list(map(op,[r.choice([0,1,1,1,2,3,4,5,6,7,7,7]) for j in range(151 if private else 72)]+[1]*9))
    if k=="ecc":
        def op(a,read,mask,lock,d,flip):
            return pack((a,2),(read,1),(mask,2),(lock,1),(d,8),(flip,13))
        if not private:
            yield [op(0,0,3,0,0x9b,0),op(0,1,0,1,0,4),op(0,1,0,0,0,0),
                   op(0,1,1,0,0x55,5),op(0,1,3,0,0xae,0),op(0,1,2,0,0x90,1<<12)]
        else:
            # Force the encoder on all bytes. Isolate every single / double bit fault.
            yield [op(i%4,1,3,0,i,0) for i in range(256)]
            for n in (1,2):
                for idx in combinations(range(13),n):
                    mask=sum(1<<s for s in idx)
                    yield [op(0,0,3,0,r.randrange(256),0),op(0,1,0,1,0,mask),op(0,1,0,0,0,0),
                           op(0,1,1,0,0xba,0),op(0,1,3,0,0xcc,0)]
            yield [op(1,1,0,0,0,(1<<0)|(1<<3)|(1<<7))]
        for _ in range(9 if private else 1):
            yield [op(r.randrange(4),r.randrange(2),r.randrange(4),r.randrange(2),r.randrange(256),
                      r.choice([0,0,0,1<<r.randrange(13),r.randrange(8192)])) for j in range(140 if private else 84)]
    if k=="nand":
        if not private:
            yield [32,12,0,12,8,14,0,8,12,48,32]+[8]*24+[32,1]
        else:
            # Exhaustive final input sweep after distinct legal preambles.
            for prefix in ([],[32],[32,0],[32,0,8],[32,0,8,8],[32]+[8]*5+[0,8],
                           [32,0,8,14,0,8,14,0,8],[32]+[8]*23):
                for x in range(64):yield prefix+[x,0]
        for _ in range(11 if private else 1):
            yield [(r.randrange(2)<<5)|(int(r.random()<.08)<<4)|(r.randrange(8)<<1)|int(r.random()<.05)
                   for _ in range(100 if private else 78)]

def vectors(k,hidden):
    rows=[];episodes=0;public=0
    for private in ([False,True] if hidden else [False]):
        for seq in stimulus(k,private):
            episodes+=1
            rows.append((1,0,0,"",0))
            for x,y,sig,n in REF[k](seq):
                rows.append((0,x,y,sig,n))
                if not private:public+=1
    return rows,episodes,public

def testbench(ni,no,n):
    return f"""module tb;
reg clk=0;
reg rst;
reg [{ni-1}:0] x;
reg [{no-1}:0] expect_y;
wire [{no-1}:0] y;
reg [{ni+no}:0] tests[0:{n-1}];
integer i,wrong,first;
reg [{no-1}:0] got;
dut target(clk,rst,x,y);
initial begin
  $readmemh("tests.hex",tests);
  first=-1;wrong=0;got=0;
  for(i=0;i<{n};i=i+1)begin
    {{rst,x,expect_y}}=tests[i];
    #1;
    if(!rst && (y !== expect_y))begin
      wrong=wrong+1;
      if(first<0) begin first=i;got=y;end
    end
    clk=1;#1;clk=0;#1;
  end
  $display("CHECK %0d %0d %0h",wrong,first,got);
  $finish;
end
endmodule
"""

def tool(name):
    sub="iverilog-v13" if name in ("iverilog","vvp") else "oss-cad-suite"
    path=T/sub/"bin"/name
    if not path.is_file():path=shutil.which(name)
    if not path or not os.access(path,os.X_OK):raise RuntimeError("missing RTL tool "+name)
    return str(Path(path).absolute())

def call(work,name,*args):
    cmd=[tool(name),*args]
    env=dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin",HOME=str(work),TMPDIR=str(work),LC_ALL="C",
             PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1")
    p=subprocess.run(cmd,cwd=work,env=env,stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=45)
    if p.returncode:raise RuntimeError(name+" failed on bounded generated RTL: "+p.stdout[-620:])
    return p.stdout

def run(k,design,ops,hidden):
    ni,no,oplimit,limit=LIMITS[k]
    rows,episodes,public=vectors(k,hidden)
    samples=len(rows)-episodes
    text="".join(f"{(rst<<(ni+no))|(addr<<no)|y:x}\n" for rst,addr,y,sig,n in rows)
    with tempfile.TemporaryDirectory(prefix=".sim-",dir=ROOT) as td:
        work=Path(td)
        (work/"dut.sv").write_text(design)
        (work/"tb.sv").write_text(testbench(ni,no,len(rows)))
        (work/"tests.hex").write_text(text)
        call(work,"iverilog","-g2012","-s","tb","-o","sim","dut.sv","tb.sv")
        out=call(work,"vvp","sim")
        found=re.findall(r"(?m)^CHECK (\d+) (-?\d+) ([0-9a-fxz]+)$",out)
        if len(found)!=1:raise RuntimeError("missing or ambiguous simulation result")
        wrong,first,got=found[0];wrong=int(wrong);first=int(first)
        if not 0<=wrong<=samples or (wrong>0)!=(first>=0):raise RuntimeError("broken simulation accounting")
        m=dict(cycles=samples,public_cycles=public,episodes=episodes,wrong=wrong,operations=ops,
               operations_limit=oplimit,cycles_match=samples-wrong,synthesis_run=False,
               vector_sha256=hashlib.sha256(text.encode()).hexdigest(),rtl_sha256=hashlib.sha256(design.encode()).hexdigest())
        if wrong:
            feedback="最终轨迹不匹配，隐藏样本不披露。"
            if not hidden:
                _,x,y,sig,_=rows[first]
                feedback=f"首个错误样本 {first-1-sum(r[0] for r in rows[1:first])}（从 0 开始）。x=0x{x:x}，{sig}。y 期望 0x{y:x}，得到 0x{got}。"
            return dict(passed=False,score=round(80*(samples-wrong)/samples,4),feedback=feedback,metrics=m)
        # The functional gate must pass before invoking synthesis.
        call(work,"yosys","-q","-p","read_verilog -sv dut.sv; synth -top dut -noabc; check -assert; write_json cells.json")
        net=json.loads((work/"cells.json").read_text())["modules"]["dut"]
        ty=[v["type"] for v in net["cells"].values()]
        if not ty:raise RuntimeError("empty synthesized design")
        seq=sum("DFF" in t for t in ty)
        latch=sum("LATCH" in t for t in ty)
        ok=0<seq and not latch and len(ty)<=limit
        m.update(synthesis_run=True,generic_cells=len(ty),max_cells=limit,flip_flops=seq,
                 latches=latch,useful_events=sum(q[4] for q in rows))
        return dict(passed=bool(ok),score=100 if ok else 80,feedback=("全部向量与综合结构通过。" if ok else
                    f"功能通过，综合结构不合格。单元 {len(ty)}/{limit}，触发器 {seq}，锁存器 {latch}。"),metrics=m)

def evaluate(id,answer,hidden):
    if id not in K or type(hidden)!=bool:raise ValueError("unknown RTL task or split")
    k=K[id]
    try:
        rtl,ops=render(k,answer)
        return run(k,rtl,ops,hidden)
    except Invalid as e:
        return dict(passed=False,score=0,feedback=str(e),metrics={"invalid":True,"synthesis_run":False})
    except (OSError,subprocess.SubprocessError,KeyError,IndexError,ValueError) as exc:
        raise RuntimeError("RTL infrastructure failure: "+str(exc)) from exc

SPECS={
"dram":"""控制器一次至多发出一个事务或执行一次全局刷新。固定的数据通路把每个事务的行操作和列操作合并为一个不可拆的银行占用窗口。两个输入分别固定服务银行 0 和 1。
当前输入 x 从高位到低位为 {v0,w0,r0[1:0],u0,v1,w1,r1[1:0],u1}。vi 为请求有效，wi=1 表示写，ri 是行号，ui=1 表示紧急。每拍独立给出两个请求，未准入者由上游负责。
1. 补 safe0 和 safe1。它们各自表示该银行请求在本拍是否合法，互不排斥。请求须有效且银行空闲 freei=1。上一拍若发出过事务，turn=1，此拍不允许改变读写方向。samei 表示该请求和上次发出的事务方向相同，即使有空拍也保留上次方向。初始方向为读。hiti 表示请求行命中该银行尚开放的行。
2. 距最迟刷新尚有 due 拍，当前拍不含在接下来的占用拍数内。若当前拍准入，随后命中读、命中写、未命中读、未命中写分别占用该银行 1、2、3、4 个完整周期。到第 due 个后续周期开始时该银行必须已空闲。ge2、ge3、ge4、ge5 分别表示当前 due 至少为 2、3、4、5。不提供 due 本身。每个非刷新拍 due 减 1。
3. 补 pick1，只在两个 safe 都成立时决定是否选择银行 1。严格按以下先后顺序比较，先选紧急，再选命中，再选保持上次方向，仍相同则 rr=1 选银行 1，rr=0 选银行 0。只剩一个合法请求时固定硬件自动选中。事务获准后开放目标行并让 rr 偏向另一银行。
4. 补 service，表示当前拍执行刷新。当 due 不超过 4、两个银行都空闲且无合法请求时即刷新，其他情况均不得刷新。刷新优先于请求，关闭所有行，使两个银行在随后两拍均忙，due 重置为 12，不改变上次读写方向和 rr。复位后 due=12，两个银行空闲且无行开放，rr=0，turn=0。
输出 y 从高到低为 {service,准入0,准入1,本次准入且命中,due[3:0]}。""",
"fifo":"""修复深度 8、每项 8 位的同步 FIFO。两个入队源 v0、v1 和一个出队请求 pop 可同时有效，每拍必须在约束内接收尽可能多的请求，不允许重排绕开写端口冲突。
x 从高到低为 {v0,d0[7:0],v1,d1[7:0],pop}。d0、d1 是对应数据，不参与控制。empty、full、last、oddcount 分别指拍初队长为 0、8、7、奇数。队列按逻辑位置 0 至 7 环绕，偶数和奇数位置分别置于两个物理银行，每个银行一拍最多读一次或写一次，读写也不能同拍。头尾指针与队长初始为 0，尾指针总是指向下一可写位置。
1. 非空且 pop 时必须优先读取队头。只能从原尾指针起连续写，不能先跳过一格。每写一项推进尾指针一次。只在实际读 RAM 时推进头指针。保留空拍后队列顺序。
2. 空队列且 pop 时，若有新项则首个获准项直接旁路到输出，不读写 RAM，也不推进指针。另一项可正常写入。无新项则不出队。无 pop 时不得旁路。
3. 补 room1、room2 表示在当前状态与 pop 下，有足够多的请求时能接收至少一项、至少两项的能力。双请求优先次序由 rr 决定，复位为 0。rr=1 时源 1 优先，其他情况源 0 优先。只有两个都有请求且恰好一个获准才让 rr 偏向未获准者。补 lead1 表示首个获准的是源 1，未获准时不采样。a0、a1 分别为两个源的实际准入信号。take 表示本拍实际向下游交付，bypass 表示直接旁路。
y 从高到低为 {a0,a1,take,输出数据[7:0],拍初队长[3:0],写银行掩码[1:0],读银行掩码[1:0],有准入且lead1}。无交付时输出数据为零。""",
"ecc":"""四字节 SRAM，每拍访问一个地址，支持半字节掩码写、读写同拍、纠错与擦洗。每字节采用缩短的扩展 Hamming(13,8)，码字位置从最低位开始编号 1 至 13。位置 1、2、4、8 是偶校验位，其余 1 至 12 的位置按升序放数据，从 d0 到 d7。位置 13 的总偶校验由固定硬件补齐。复位时存储全零。
x 从高到低为 {地址[1:0],rd,写掩码[1:0],protect,输入字节[7:0],fault[12:0]}。读、写请求独立。先把故障掩码逐位 XOR 到该地址旧码字，即使没有访问也持久生效。固定译码器计算总奇校验指示 odd 和综合征 S，即所有为 1 的位置编号在 1 至 12 内的异或值。nz 表示 S 非零，high 表示 S 大于 12。anyw 表示写掩码非零，full 表示两半字节都写。
1. 补 fix 和 badword，它们按注错后的旧码字报告。仅总奇且 S 在 0 至 12 时执行单错修复，S=0 时翻转位置 13，否则翻转 S 所指位。其余有异常的组合报 badword，含越界综合征。总偶且 S=0 为正常。无论 rd 或写是否有效都要分类。多位错也按这个译码规则处理。
2. 补 commit。protect=1 阻止用户写入和后台擦洗。未受保护时，整字节写可覆盖任何旧值。部分写只能合并正常或可修复旧值。掩码低位选择低四位，高位选择高四位。补 scrub，只有读请求发现可修复错误、允许写回且本拍未提交用户写时，才主动修复存储。
3. 补 poison，当 rd 且坏字未被本拍用户写覆盖时给出毒化标志。读数据优先返回已提交写入后的字节，否则返回修复后的旧数据。毒化或无读时输出 0。
4. 每次用户写入或擦洗都必须重新编码。补 p1、p2、p4、p8，使每组编号含对应二进制位的位置异或为零。该组表达式只能引用固定硬件选择并合并好的 d0 至 d7 和本组以前的校验输出。不能引用其他阶段变量。
y 从高到低为 {fix,badword,commit,scrub,poison,读数据[7:0],该地址最终持久码字[12:0]}。""",
"nand":"""修复 NAND 页编程命令控制器。R/B 已在外部同步，rb=1 表示就绪。每次尝试必须观察到忙低电平并连续两个就绪高电平后才能接受返回状态。x 从高到低为 {req,wp,rb,sv,sf,cancel}，分别表示起编请求、写保护、就绪、状态有效、状态失败、取消。每个信号都可能在任何周期变化。
1. 四个状态 idle、lowwait、highwait、statuswait 互斥，编号 0 至 3。复位进入 idle。仅空闲时接收 req。未取消且有请求时，若写保护则只输出 denied，否则 launch 启动首次尝试。活动期间不接收新请求，完成拍也不同时重启。空闲取消时忽略请求。
2. 每次启动或重试，下一拍进入 lowwait，尝试年龄从 0 开始，每继续等待一拍加 1。lowwait 必须见到 rb=0 才进入 highwait。hi1 表示前一拍在 highwait 且 rb 为高。补 qualified，它只反映当前是否已经获得稳定就绪电平，独立于取消和 sv。在 highwait 的第二个连续高拍即可成立并立即采样状态。继续等待时进入 statuswait，高电平保持合格，一旦 rb 回落立即不合格并重新回到 highwait。落低后须重新连续两拍高。
3. 活动期间 cancel 最高优先级，直接 fail，无超时或重试。否则仅当 qualified 且 sv 时接收状态，sf=0 输出 ack，sf=1 是失败事件。limit 表示年龄等于 7。若本拍到限且未收到合格状态，输出 expire 并产生失败事件。合格状态与该拍到限重叠时采用状态，不报超时。
4. 未取消的失败事件遇到 wp 或 lasttry 时只终止为 fail，否则 retry。expire 可与 fail 或 retry 同拍。尝试编号从 0 开始，每次 retry 递增，lasttry 指尝试编号等于 2。成功或终止失败后回空闲并清零年龄和尝试编号。写保护不否决已经发出的尝试的成功状态。
y 从高到低为 {launch,denied,qualified,ack,fail,retry,expire,当前状态[1:0],当前尝试编号[1:0],当前年龄[3:0]}。"""
}

def cases():
    out=[]
    for i,k in K.items():
        _,_,op,cells=LIMITS[k]
        prompt=f"""请修复可综合时序电路中的组合控制逻辑。固定电路完成全部寄存器更新和数据选择，只需交布尔表达式。所有输入和寄存器在本拍采样，先核对组合输出，再在上升沿更新状态。以下是本题的完整时序约定。
{SPECS[k]}

只交一个 JSON 对象，无代码围栏或解释。必须精确包含以下字段，每项的值是表达式字符串，字段名及计算顺序为
{FIELDS[k]}
初始可用的单比特信号为
{NAMES[k]}
每式可引用本组更早的输出，计算顺序与 JSON 键排列无关。{"校验组从 p1 重新开始，只能用 d0 d1 d2 d3 d4 d5 d6 d7 及本组更早输出。" if k=="ecc" else ""}
只允许上列信号、常量 0 和 1、圆括号和布尔运算符。由高到低优先级为 ! 取反、& 与、^ 异或、| 或，二元运算同级左结合。可用空格或制表符。示例值为 "!(1 ^ 0) | 0"。每式最多 320 字符、160 个非空白记号，全题最多 {op} 次运算，每个运算符算一次，引用信号免费。
公开测试用于定位错误。最终还会使用独立边界和随机序列。通过要求每一拍的全部输出都正确，并通过 Yosys 0.70+286 的 synth -top dut -noabc 和 check -assert，包含触发器，无锁存器，完整电路通用单元数至多 {cells}。非法提交 0 分，功能未全过时按匹配周期比例乘 80，功能全对但超结构预算为 80，全部通过为 100。"""
        out.append(dict(id=i,title=TITLES[k],prompt=prompt,source=SOURCES[k],
                        tier="原创工程约束，真实 RTL 仿真与通用单元综合"))
    return out



