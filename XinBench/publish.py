"""Regenerate reader-facing output from immutable questions, receipts and diagnostics."""
from recount import *
from datetime import timedelta,timezone
import runpy
draw=runpy.run_path(str(ROOT/'site/layout_views.py'))['draw']
def pct(x):return '未定' if x is None else f'{100*x:.1f}%'
def zh_time(v):return ts(v).astimezone(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')
def pretty(x):return f"{x:,}"
def count_table(sets):
    text=['|题组|题量|收到完整答卷|通过|失败|未决|已判覆盖|整组 Pass@1|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for label,s in sets:
        text.append(f"|{label}|{s['n']}|{s['complete']}|{s['passed']}|{s['failed']}|{s['unknown']}|{pct(s['judged']/s['n'])}|{pct(s['pass_at_1'])}|")
    return '\n'.join(text)
def verdict_msg(d):
    if d['reason']=='protocol_error':return '客户端协议事件异常，未取得可复判答卷。未重发。'
    if d['reason']=='no_xcelium':return '语法检查为独立诊断，缺少 Xcelium 原版功能判决。'
    if d['reason']=='control_unavailable':return '原题对照未通过。仅显示可核验的分阶段诊断，保留未决。'
    if d['reason']=='lexical':return '按原始 BLEU-2 和 ROUGE-2 同时严格大于 0.40 判断。'
    if d['reason']=='local_layout_verified':return '本机几何、寄生提取与电气验收通过，按原函数单列质量分。'
    if d['reason']=='native':return '原验证器判决。'
    if d['reason'].startswith('geometry_'):return '几何转交版，原生物理检查单列，不折算为官方交互分。'
    if d['reason']=='correct':return '全部字段匹配，按本题精度整题通过。'
    return {'value':'数值或字符串不符','type':'元素类型错误','shape':'数组形状不符','format':'格式错误','over_budget':'超出 token 预算','deadline':'开始后达到单题 1,800 秒上限'}.get(d['reason'],d['reason'])
def local(p):return p.relative_to(ROOT).as_posix()
def table_details(d):
    i=d['id'];s=d['stage'];p=ROOT/'results'/s/i
    if d['family']=='commercial':return 'slang 语法解析通过，缺 Xcelium'+('。交卷仅给文件名，另有路径风险' if i.endswith('dram_controller_0001') else '')
    if d['family']=='qa':
        g=d['details'];return f"BLEU-2 {g['bleu2']:.5f}，ROUGE-2 {g['rouge2']:.5f}"
    if d['family']=='rtl':return '25 ns 的 CKE 为 0，原测试要求 1，未改答卷复现'
    if d['family']=='sil':
        c=ROOT/'original/controls'/(i+'.json')
        if not c.exists():return '未取得原版对照'
        ctrl=read(c)
        if ctrl['ok']:return '控制通过，'+verdict_msg(d)
        last=ctrl['controls'][-1]
        why='金标在物理阶段被拒' if last.get('stage')=='physical' else ('对照超时' if last['status']=='timeout' else '对照未通过')
        diag=ROOT/'original/diagnostics'/(i+'.json')
        if diag.exists():
            g=read(diag);label=g.get('diagnosis')
            if label=='functional_reject':why+='，模型前置功能被拒'
            elif label=='invalid_output':why+='，答卷格式诊断未通过'
            elif label=='seed101_pre_pnr_pass':why+='，模型种子 101 通过 PnR 前检查'
            elif g.get('stage')=='pnr_sta_signoff':why+='，模型到达 PnR/STA 后被拒'
            elif g.get('stage')=='physical':why+='，模型已到物理阶段'
            elif label=='insufficient_stage_control':why+='，前置控制亦不足'
            elif g['status']=='timeout':why+='，模型诊断超时'
        return why
    if d['family']=='layout':
        if d['reason']=='local_layout_verified':return f"本地 6 项通过，质量 {d['details']['score']:.2f}/100，单独计分"
        f=p/'physical/validation.json'
        if f.exists():
            a=read(f);z=a['outline'].get('details') or {}
            return ('GDS '+(f"{z['area_um2']:.6f} µm²" if 'area_um2' in z else a['transport'])+f"，DRC {a['drc']['status']}，LVS {a['lvs']['status']}")
    return verdict_msg(d)
def report():
    info,rs=compute();persist(info,rs)
    questions={k['id']:k for s,l,k in all_cases()};by={d['id']:d for d in rs}
    screen=[];orows=[];layout=[];challenges=[];elect=[];values=[]
    for d in rs:
        i=d['id'];s=d['stage'];p=ROOT/'results'/s/i;k=questions[i];files={}
        for file,title in [('ticket.json','请求票据'),('receipt.json','模型回执'),('native.json','判分回执'),('physical/validation.json','物理核验'),('physical/layout.gds','GDSII')]:
            if (p/file).is_file():files[local(p/file)]=title
        if d['family']=='sil':
            for folder,title in [('diagnostics','阶段诊断'),('controls','参考对照')]:
                f=ROOT/'original'/folder/(i+'.json')
                if f.exists():files[local(f)]=title
        row=dict(d,prompt=k['prompt'],ref=k.get('answer',k.get('grader')),provenance=k['provenance'],why=verdict_msg(d),files=files,response=read(p/'receipt.json').get('answer') if d['receipt'] else None)
        label='未决' if d['passed'] is None else '通过' if d['passed'] else '失败'
        if d['track']=='original':
            row['why']=table_details(d)
            orows.append(f"|[{i}]({local(p/'receipt.json')})|{label}|{row['why']}|")
            g=p/'physical'
            if (g/'validation.json').is_file():
                draw(g)
                post=ROOT/'layout/post'/i.split('.')[-1]/'summary.json'
                if post.exists():
                    row['files'][local(post)]='RC 与电气后仿'
                    v=read(post);z=v['score'];values.append(z['value'])
                    pick={'cell_6t':'read_delay_0_1','sense_amp':'decision_delay_fall','write_driver':'data_delay_bl'}[i.split('.')[-1]]
                    pre=v['frozen_baseline'];after=v['jobs']['nominal']['measurements']
                    elect.append(f"|[{i.split('.')[-1]}]({local(post)})|{z['value']:.4f}|{z['components']['E']:.4f}|{z['components']['Q']:.4f}|{pick}|{pre[pick]['value']*1e12:.3f} → {after[pick]['value']*1e12:.3f}|{pre['supply']['value']*1e6:.3f} → {after['supply']['value']*1e6:.3f}|")

                a=read(g/'validation.json')
                if (g/'view.svg').exists():
                    row['svg']=local(g/'view.svg');row['physical']=row['why']
                    details=a['drc'].get('details') or {}
                    layout.append(f"|[{a['top']}]({row['svg']})|{a['rects']} / {a['labels']}|{a['outline']['details'].get('area_um2',0):.6f}|{len(details.get('categories',[]))} / {details.get('violations','—')}|{a['lvs']['status']}|{a['geometry']['status']}|[原始记录]({local(g/'validation.json')})|")
        if d['track']=='challenge':
            v=read(ROOT/'challenge/proofs.json')[i];scope=f"{v['states']:,} 状态" if 'states'in v else f"{v['candidates']:,} 候选"
            challenges.append(f"|{i}|{d['source']}|{d['kind']}|{scope}|{label}|{d['seconds'] or 0:.1f}|")
        screen.append(row)
    groups=info['groups'];ac=info['accounting'];when=zh_time(info['at'])
    payload=pack(dict(rows=screen,info=info,time=when+' UTC+8')).decode().replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    (ROOT/'index.html').write_text((ROOT/'site/view.html').read_text().replace('__PAYLOAD__',payload))
    eng=groups['engineering'];orig=groups['original']['total'];ext=groups['challenge']['total']
    totals=count_table([(n,groups[g]['total']) for g,n in [('original','原题对照'),('engineering','工程分析'),('challenge','追加挑战')]])
    src=count_table(list(eng['tier'].items())+[(v+'来源',eng['kind'][v])for v in ('实测','仿真','历史','合成')])
    lines='\n'.join(orows);phys='\n'.join(layout);extra='\n'.join(challenges)
    thermal='\n'.join(elect);mean_score=sum(values)/len(values)
    t0=min(r['start'] for r in rs if r['start']);nf=sum(r['receipt'] for r in rs);done=sum(r['generation']=='complete' for r in rs)
    start=zh_time(t0);ln=ROOT/'original/diagnostics'
    confirmed=[f.stem for f in ln.glob('case_*.json') if f.stem in by and read(f).get('diagnosis')=='functional_reject']
    exp=ln/'case_23010.extended.oracle.json'
    facts='加时对照仅供诊断。'
    if exp.exists():facts+=' 23010 对原参考解的 OpenROAD 等待上限从 600 秒放宽到 1,800 秒后通过全部种子，见[参考解诊断](original/diagnostics/case_23010.extended.oracle.json)，原口径保持不变。'
    text=f"""# XinBench 1.0　存储工程基准与 6.3 Astra Max 实测

模型请求从北京时间 {start} 开始，最后回执时间为 {when}。本报告由本次冻结清单和答卷重新计数。[离线逐题查看](index.html) · [成绩表](results/scores.csv) · [验收口径](PROTOCOL.md)

## 一　核心结论

**【已证实事实】** 模型为 gpt-6.3-astra，推理强度 max，闭卷单次作答，无工具，每题时限 1,800 秒。模型和强度据客户端请求参数记录。本轮有 72 个题位，取得 {nf} 份运行回执，其中 {done} 份完整答卷。工程分析题中 46 道可判，全部答对。6 道追加挑战通过 {ext['passed']} 道。原题按严格原流程可判 {orig['judged']}/19。此外有 3 道版图题完成本机原评分函数验收，三份均可行，质量均分 {mean_score:.2f}/100。余下 5 道商业题和 8 道 SiliconBench 缺少可信终局判决。企业实测为 0 题。

{totals}

原题表的 16 个严格口径未决包含 3 份有独立本地质量分的版图。按实际获得的工程证据，19 道原题中 3 道有原流程二元判决，3 道有本地物理及电气评分，13 道仅有答卷或阶段诊断。三道版图没有重复增加题量。

**【分析判断】** 这次有证据支持模型能在给定小表、明确边界和固定输出下复算复杂工程结论。控制器复位时序错误、工具缺口及参考解失败说明，仅凭短题分数无法判断能否独立完成芯片设计、提升真实良率或胜任量产处置。各组数据来源和工具协议不同，本报告不计算混合总分。

工程主卷固定 47 道。已证实的通过比例下界为 46/47，若未决题也通过，最多为 47/47，范围 97.87%–100%。这是缺测边界。CORE-TIM-04 客户端在 turn 前发出错误事件，终端有完成标志，但初版采集器未保留其最终文本。原摘要不足以推导答案，未重复提交。仅有一台模型和一次作答，不足以估算重测波动或跨模型排名。

## 二　实测证据

### 原题对照

|题号与本轮回执|原判|现场证据|
|---|---|---|
{lines}

* 两道 CVDP 理解题的 BLEU-2、ROUGE-2 是词面一致性指标。独立包按同一原方法离线复核，与本轮回执一致。[复核记录](portable/full.json)
* SDRAM 控制器把 CKE 设为状态不等于 INIT。原测试在 deassert reset 后第一个上升沿就要求为高，25 ns 实测为低。[未改答卷复跑](checks/unmodified_replay.json) 被同一断言拒绝，另行改变 CKE、写数据保持和刷新时序的[诊断控制](checks/additional_control.json)通过，未计入模型分数，未将诊断版当作原始参考解。
* 商业题全部获得模型答卷。[六个 SV 文件的纯语法解析](portable/diagnostic.json)未报告语法错误。没有做 Xcelium 功能和覆盖率判分。DRAM 0001 的交付路径缺目录前缀，保留原文待官方流程处理。
* SiliconBench 8 份原始工程和参考解都经过控制尝试。2001 和 9014 物理检查同样拒绝金标与答卷。23013、23014 只有种子 101 的 PnR 前诊断通过。25010、25017 参考与初始工程都在编译阶段超时，未运行模型工程。25018 的顺序替换无法唯一应用，记入答卷异常。物理工具差异、主机争用、仿真编译和布局布线超时导致覆盖不完整。{facts}有充分对照的前置拒绝为 {', '.join(confirmed) or '暂无'}。诊断不改变正式分数。[对照](original/controls) · [诊断](original/diagnostics)

### 版图实物

|题目与图形|矩形 / 标签|面积 µm²|DRC 类别 / 违规|LVS|几何|证据|
|---|---:|---:|---:|---|---|---|
{phys}

表中图形来自模型首次输出，按整数 nm 矩形和端口标签转成平面 GDSII，逐图元回读检验。KLayout 使用原版本规则。面积只针对给定电路层的外框，版图通过几何门槛无法证明寄生参数、电气指标或制造签核通过。单轮几何交付改变了原赛交互条件，正式榜单列保留空值，计算本地质量分。详见 [物理流程](layout/README.md)。

![三份单次交付的 SRAM 版图](results/layouts.png)

**本机后仿结果**　在三份 GDS 上继续执行 Magic 8.3.701 寄生 RC 提取和 ngspice 47 标称角仿真。原评分函数给出的三项硬门槛 G 均为 1，等权平均质量分 **{mean_score:.4f}/100**。下表列出原电路到后仿的同名测量值，电路间的延时定义不同，不宜横向比较。

|题目与后仿证据|质量分|电气 E|面积 Q|延时字段|延时 ps|供电功率 µW|
|---|---:|---:|---:|---|---:|---:|
{thermal}

感放的面积分已达 1，判决下降延时由 31.013 ps 增至 61.751 ps，供电功率由 2.980 µW 增至 5.434 µW，电气分仅 0.5111。该例说明只看 DRC 和 LVS 会遗漏显著的电气性能差距。24 个原理图基准量测与固定值一致。Magic 有网格调整，6T 和写驱动存在 via1 提示。工具未据此判退，仍需保留该不确定性。使用本地进程替代容器调度，保留原题量测和评分函数，不宣称官方 MCP 榜单结果。

### 工程分析主卷的两种拆分

{src}

上下两种分组都各自合计 47 题。实测来源包括 HBM-Power、Calchas、阿里 SSD、SECOM、PHM 2016 和 2018 各两题。其余为不同类型的模型或数据改编。表中“实测”只修饰输入数据。PHM 2016 为第三方镜像，PHM 2018 仅读取官方压缩包前 4 MiB 并取 10,001 条时序，均未使用官方隐藏真值。[来源说明](phm/README.md)

|任务族|实际覆盖|不能据此推断|
|---|---|---|
|DRAMBench|用固定版 DRAMpyML 对 6 条 DDR3、DDR4、HBM2 序列的发射时刻和可用的前一 tick 交叉核验。原版 pytest 10/10，10 个构造器做深度 1 参考自比|未提供可授权使用的完整规范输入，未完成原赛从规范重建 Petri 网。参考自比不计模型得分|
|JWAC 2012|核对人类榜 8 组、四项共 32 格值和排序，周期与 EDP 的非支配方案为论文编号 5、2、6。两道历史数据题和两道抽象调度题|未将模型调度器投入当年完整 USIMM 与工作负载。公开榜不等于模型对战成绩|
|制造与物流|长鑫 SEM、GAA SRAM、3D NAND 及物流各两道合成情境|未取得四组指定原件，不能代表 SEM 视觉、晶体管电测或生产物流现场效果|
|功耗及故障分析|HBM 实测功率分配与漂移、Calchas 事件去重和删失、SSD 聚集与缺测界限|没有验证跨平台、跨批次的长期预测|
|设计与测试|OpenYield 既有仿真和原优化函数、OpenRAM Liberty 与单元级 ngspice、autoMBIST 修复及 March、MQSim 轨迹回放|没有让模型访问工具在线迭代。未做全宏编译、工艺签核、真实 SSD 写盘|
|晶圆厂运营|SECOM 样本，SMAT2022 设备和有向图，PHM 子集及规则题、合成运输|没有跑全厂离散事件仿真或历史工单决策回放|

原工具核验包括 OpenRAM 3 个工作角 × 7 档宽度、另验 9 个点，autoMBIST 对 784 个候选组合核解，MQSim 6 组配置 × 2 条轨迹。MQSim 在 macOS 写出完整 XML 后析构异常，单场景适配版报告与原版对照字节一致。该差异、校验脚本和补丁详见 [器件实验](device/README.md)。

### 追加挑战

|题号|内容|来源|求解规模|判决|秒|
|---|---|---|---:|---|---:|
{extra}

该组在看到基础工程题成绩后单设。先按约束计算最优解，再冻结后发题。[独立验证器](challenge/independent.py) 只解析题面表格，使用独立枚举、前向状态搜索或行收益排序重新求解，六个最优向量一致。候选数和状态数是制题器的计算量，不能据此推断模型内部使用的策略或等价搜索规模。

## 三　局限与反证

1. 评分透明、格式固定有助于复核。模板化样本小，缺少跨批与真正盲测，观察到满分只说明本题集出现天花板效应。对照组语法解析、单元仿真、GDS 合格各自覆盖工程链的一部分，真实设计题和产线任务仍有不确定性。
2. 原题对照存在工具选择偏差。可给出终局判决的题集中在非商业题，不能用其 2/3 估计商用环境下的表现。模型无法调用现场工具，原生交互型任务与公开排行榜不直接可比。可复核题面、参数和输出哈希，无法独立签证服务端实际硬件、模型快照或推理档。
3. 本地控制、判分器自测和模型答题分开。53 个正例、1,698 个负例检查的是判分器的接受与拒绝行为，不增加模型通过数。每道题先锁版本再提交，追加挑战与主卷发布时间不同。没有用历史答卷补缺。
4. 共享目录有两处运行器在本轮变化，差异落在 SiliconBench 失败处理、种子顺序和子进程超时检查。未观察到题面、原测试或评分阈值变化。两版校验信息见[变更核验](original/runtime-change.json)，SiliconBench 未给出正式模型成绩。
5. 计量数据覆盖 {ac['usage_records']} 份回执，输入 {pretty(ac['input_tokens'])}、输出 {pretty(ac['output_tokens'])} token，其中推理 {pretty(ac['reasoning_tokens'])} 已在输出中。包含 CLI 固有上下文，不等于用户可见文本长度或可结算费用。缺失用量不推算。

## 四　务实建议

**【下轮验证建议】** 保留本卷作为公开回归测试。以新增的晶圆、器件、工单或产品世代作盲测，先冻结批次和故障成本，再取数据。第一批优先补齐长鑫图像与 label.csv、三组 GAA 裸片的原始表、3D NAND 两状态电测和物流原表。使用 [本地导入校验](ingest/README.md) 排查错包。企业验证仅在内网使用 [P2 模块](enterprise/README.md) 关联 CP、FT、FA 与工单，分批次和时间留出，比较漏放、误拦、复核负荷和决策成本。真实数据尚未接入，不能计算业务收益。

[原题与版本锁](original/README.md) · [JWAC 原榜](https://users.cs.utah.edu/~rajeev/jwac12/results_table.html) · [DRAMBench 源版本](https://github.com/normal-computing-oss/DRAMBench/tree/4ab21b554022d7965ddd722cdcf8976499a81017) · [制造与运营来源](fab/README.md) · [逐题机器判决](results/verdicts.json)
"""
    (ROOT/'报告.md').write_text(text)
    print(when,nf,done,ac)
if __name__=='__main__':report()
