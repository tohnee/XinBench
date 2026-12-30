"""Create prompts from public specifications only."""

import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stress as s


def fifo():
    _, pp = s.engine()
    profiles = {pp[i]["family"]: pp[i] for i in (3, 8)}
    cases = [[pp[i]["family"], t, stall] for i, t, stall in s.CAL]
    return (
        """设计一个跨 DDR5 和 HBM4 两种器件、各自两份背压日历的鲁棒调度器。本题只需给一次离线排程。所有四个场景使用完全相同的请求编号排列，禁止按场景重排。采用 Ramulator 2 已锁定参数和 D24.1 单域 FIFO。输出一个严格 JSON 对象 {"order":[10个编号],"cert":[[刷新发令tick,最大等待,等待总和],...]}。四行证书按场景0、1、2、3排列，全部用十进制非负整数。不得加其他字段、代码块或说明。
请求表每行 [释放tick,操作,bank,行号]，下标0..9就是请求编号。依赖 [i,j] 表示 i 在 j 之前。全域刷新请求9必须恰有4至7个请求排在它之前，各场景 REFab 的首次发令 tick 不得超过该场景给出的截止值。释放时间随原编号固定，每个场景从头开始。
对每个普通请求，等待=它最终 RD 或 WR 命令的发令tick−它自己的释放tick。不得把 ACT、PRE、总线完成时间或刷新等待计入。先最小化四个场景最大等待的最大值，再最小化四个等待总和之和，再最小化四个 REFab 发令tick之和，最后取 order 的字典序最小。比较的是题设原始 tick，跨场景不换算为 CK。
每场景初始全部 bank 关闭，游标0。A/B 同组，G/H 同组。按 order 顺序严格执行各请求，禁止提前发下一个请求的命令。目标行命中则只发列命令；行关闭先 ACT 再发列命令；行冲突先 PREpb 关本 bank，再 ACT 开目标行，再发列命令。刷新请求若任一行已开，先 PREab 清空所有行，再 REFab；否则只发 REFab。
每条命令必须选择不小于当前游标、当前请求释放和所有历史距离约束的最小整数 tick。只要发令tick落在任一 blocked 闭区间内，推进到该区间右端加1，重复至不再阻塞。命令可跨越阻塞区间。发出后游标设为发令tick加该命令长度。令 m=ticks_per_ck。ACT 长 m+1，RD/WR 长2，其他长1。
所有历史命令 X 对待发 Y 的相应距离约束为 tY≥tX+m*距离CK+len(X)−len(Y)。历史不会因预充或刷新丢弃。参数名省略前缀 n。L=同组（含同 bank），S=异组。覆盖某 bank 的 PRE 指该 bank 的 PREpb 或 PREab。以下为全部约束：
ACT→ACT 为 RRDL/S，同 bank 另需 RC，第5个 ACT 起还需距此前倒数第4个 ACT 至少 FAW。ACT→同 bank 读或写分别 RCDRD 或 RCDWR，DDR5 均为 RCD。ACT→覆盖它的 PRE 为 RAS，ACT→REFab 为 RC。
PRE→所覆盖 bank 的 ACT 和任何 PRE→REFab 为 RP。所有 PRE→PRE 为 PPD。REFab→任何 ACT、PRE 或 REFab 为 RFC。RD→覆盖其 bank 的 PRE 为 RTP，WR→覆盖其 bank 的 PRE 为 CWL+BL+WR。
同方向的两条列命令同时满足 BL 和 CCDL/S，DDR5 同组双写用 CCDL_WR 代替 CCDL。RD→WR 为 RTW，WR→RD 为 CWL+BL+WTRL/S。
公开检查只检查格式、依赖、刷新位置及场景0和2的截止值与证书。终验检查四个场景与全局最优性。所有日历已给出。
请求="""
        + s.dump(s.IO)
        + "\n依赖="
        + s.dump(s.PREC)
        + "\n场景[器件,刷新截止tick,blocked]="
        + s.dump(cases)
        + "\n器件="
        + s.dump(profiles)
    )


def stack():
    items = [[i, *s.table()[i]] for i in s.SKUS]
    return (
        """基于 DreamRAM HBM3 模型的离散输出，联合优化四栈选型和物理槽位。三个订单相互独立，每个订单使用相同候选表。每单挑四个不同编号，依次放入环形槽位0,1,2,3。槽位有方向和链路差异，方案有序。设计行 [编号,GB,裸片数,MB/s,mW,ps] 为精确整数，编号不连续。
订单行 [C,D,P,T,H,U,V]。所有栈裸片数之和≤D、总功率≤P、每栈时延≤T。完好状态下槽位 i 的热负载 h_i=4*自身功率+左右两个相邻槽功率之和，按模4取邻居，全部 h_i≤H。热指标为题设代理值。容量和供电约束独立。
故障评估有七种存活槽集合：完好、四种单槽失效、仅剩{0,2}、仅剩{1,3}。每个集合的存活总容量都须≥C。失效槽贡献0，其余槽固定位置且不迁移。各槽位实际带宽先按槽位校正：槽 i 取 floor(设计带宽×系数[i]/100)，先对各槽单独取整。存活集合总带宽等于 min(U,存活槽0和1的校正带宽之和)+min(V,存活槽2和3的校正带宽之和)。两个上限按槽位分组，禁止跨组借用。
三种带宽证书依次是 B2=两种双失效状态下的最小带宽，B1=四种单失效状态下的最小带宽，B0=完好带宽。每单在全部约束下严格按以下优先级选唯一方案。先最大化 B2，再最大化 B1，再最大化 B0，再最小化 max(h_i)，再最小化完好总功率，最后按槽位顺序取编号四元组字典序最小。三个订单均有可行解。
仅交严格 JSON 对象 {"plans":[[编号0,编号1,编号2,编号3,B2,B1,B0,最大热负载,总功率],...]}，三个订单各一行，按给定顺序，所有数为十进制非负整数。不得加其他字段、代码块或说明。公开检查只验可行性与证书。终验还要求三单都达到全局最优及全部决胜条件。
系数="""
        + s.dump(s.COEF)
        + "\n订单="
        + s.dump(s.ORDERS)
        + "\n设计表="
        + s.dump(items)
    )


if __name__ == "__main__":
    tasks = [
        dict(id="ST-FIFO", lane="posthoc-controller", prompt=fifo()),
        dict(id="ST-STACK", lane="posthoc-design", prompt=stack()),
    ]
    path = s.DATA / "tasks.json"
    if path.exists() and json.loads(path.read_bytes()) != tasks:
        raise ValueError("frozen prompt drift")
    if not path.exists():
        path.write_text(json.dumps(tasks, ensure_ascii=False, indent=2) + "\n")
