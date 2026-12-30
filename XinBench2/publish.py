"""Generate all user-facing totals from sealed material. Does not run the model or EDA."""
from registry import *
import lab.score as lab
from compare import analyze
from audit_source import sources
from datetime import datetime,timezone,timedelta
from html import escape
import csv,statistics,sys,collections
import recount
from sensitivity import curve
from archive.recovery import timeline
def cn(ts):return datetime.fromisoformat(ts).astimezone(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')
pct=lambda a,b:f'{a/b*100:.2f}%' if b else '—'
short=lambda x:json.dumps(x,ensure_ascii=False,separators=(',',':'))
def line(x):
    return str(x).replace('|','/').replace(';','，').replace('\n',' ')[:215]
def stat(rows):
    n=len(rows);p=sum(v['passed']is True for v in rows);u=sum(v['passed']is None for v in rows)
    return dict(n=n,passed=p,failed=n-p-u,unknown=u,strict=sum(v['strict']is True for v in rows),pass_at_1=p/n if u==0 else None)
def compile_runs():
    core=read('results/verdicts.json');ext=read('lab/results/verdicts.json')
    for x in core:x.update(strict=x['exact_or_optimal'],suite='core')
    for x in ext:x.update(suite='lab')
    rows=core+ext
    require(len(rows)==36 and len({q['id']for q in rows})==36)
    require(all(x['status'] in ['complete','deadline','over_budget']for x in rows),'incomplete model attempt')
    require(len({x['ticket_sha256']for x in rows})==36)
    comps=analyze(core)
    for x in ext:
        if 'baseline' in x:
            b=x['baseline']['result'];delta=x['utility']-b['utility']
            comps.append(dict(id=x['id'],kind='blind',n=x['n'],optimal=x['best'],baseline='visible-low-voltage',baseline_choice=x['baseline']['choice'],baseline_pass=b['passed'],
                  baseline_utility=b['utility'],model_utility=x['utility'],model_regret=x['regret'],rank_min=x['strictly_better']+1,rank_max=x['strictly_better']+x['tied'],
                  random_pass=x['random_pass'],vs_baseline='win' if delta>0 else 'tie'if not delta else 'loss'))
    sheets=list(csv.DictReader((ROOT/'results/all98.csv').read_text(encoding='utf-8-sig').splitlines()))
    for v in sheets:v['version']=int(v['version'])
    sheets.extend(dict(version=2,id=r['id'],track=r['family'],source=r['source'],type=r['kind'],status=r['status'],passed=r['passed'],reason=r['reason'],answer_sha256=r.get('answer_sha256'),receipt_sha256=r['receipt_sha256'])for r in ext)
    require(len(sheets)==len({s['id']for s in sheets})==108)
    require(len({r['prompt_sha256'] for r in rows}|{z['prompt'] for z in read('archive/exclusions.json').values()})==108)
    by={i:stat([x for x in rows if x['family']==i])for i in sorted(set(x['family']for x in rows))}
    vs=collections.Counter(x['vs_baseline']for x in comps if x['kind']=='blind')
    info=read('results/summary.json')
    info.update(new36=stat(rows),lab=stat(ext),by_material_family=by,baseline=dict(vs),first_request=min(r['start']for r in rows),
          last_receipt=max(r['end']for r in rows),requests=len(rows),distinct_tickets=len({r['ticket_sha256']for r in rows}),
          complete36=sum(r['status']=='complete'for r in rows),all_actions=sum(q['n']for q in comps),
          usage36={k:sum(r.get('usage',{}).get(k,0)for r in rows)for k in info['usage']})
    info['core26']=info.pop('new')
    keys={k['id']:k for data in (registry(),lab.labs()) for _,qs in data.values()for k in qs}
    info['sensitivity11']=curve(comps,keys)
    info['replay_by_protocol']={kind:dict(n=len(group),passed=sum(r.get('adjudication')is True for r in group),
              failed=sum(r.get('adjudication')is False for r in group),unknown=sum(r.get('adjudication')is None for r in group))
           for kind in sorted(info['old_13']) for group in [[r for r in read('results/replay.json') if r['protocol']==kind]]}
    for k,v in info['replay_by_protocol'].items():require(v['n']==info['old_13'][k])
    for a in ('submitted','receipts','complete','usage','family','kind','start','end','portfolio_actions','positive','negative'):info['core_'+a]=info.pop(a)
    return rows,comps,sheets,info
PROT={'independent':'开源工具独立复核','extended':'仅扩时判分','original':'原样判分','contract':'交付契约','pending':'原流程未决'}
COMM={'0001':'原夹具 24 位地址写入时，答卷的 22 位地址端口越界。原 DUT 4 项全过。另有 9 个未定义参数','0004':'完成 2,314,582 周期，Verilator 行点 65/71，分支点 32/36。缺 IMC 总覆盖判定','0024':'独立监视 9,030 周期，16 种使能组合，同址双写 0 次','0026':'正常 128 周期通过，检出 4/4 个原始故障注入','0028':'505 周期无误，9 个独立故障对照均触发断言'}
LABEL={'3D NAND':'3D NAND · 辐照','BRAM':'FPGA SRAM · 实测','SEM pixels':'SEM · 直接读图','SEM':'SEM · 派生表','SRAM':'SRAM · 仿真','HBM':'HBM · 芯片电流','GAA':'GAA · 文献曲线'}
def replay_text(x):
    if x['protocol']=='independent':return COMM[x['id'][-4:]]
    if x['protocol']=='contract':return '按顺序应用编辑，第 2 处指定旧文本匹配 0 次，要求恰为 1 次。'
    if x['outcome']=='graded':
        if x.get('adjudication'):return '参考与答卷均通过种子 101、202。'
        if x['id']=='case_9014':
            r=read('silicon/records/case_9014/extended.linux.submission.json')
            require('GRT-0116' in r['physical_calls'][0]['errors'])
            return '种子 101 的 OpenROAD 报 GRT-0116。原判据在 physical 阶段拒绝。' 
        return line(x.get('details')or x.get('stage')or '明确拒绝')
    return line(x.get('details') or x['outcome'])
def oldgroup(x):
    if x['protocol']=='independent':return '原分缺测'
    a=x.get('adjudication');return '通过'if a is True else '拒绝'if a is False else '待判'
def report(rows,cs,info,old):
    x=info['new36'];b=info['baseline'];o=info['original_19'];n=info['old_13']
    p=n.get('original',0);e=n.get('extended',0);u=n.get('pending',0)
    c=info['core26'];s=info['lab'];z=info['by_material_family'];ps=read('lab/results/summary.json')['pixels'];sil=read('silicon/summary.json')
    def outcome(k):
        v=info['replay_by_protocol'].get(k,dict(passed=0,failed=0))
        return f"（{v['passed']} 通过、{v['failed']} 拒绝）"
    pending=f'仍有 {u} 道 SiliconBench 暂无可采纳的判决。' if u else '8 道 SiliconBench 已全部形成结论。'
    r=info['recovery']
    ids='、'.join(i.split('_')[1] for i in r['acquired_original']) or '无'
    ntries=len(r['attempted'])
    prompts=registry()
    head=f"""# XinBench 2.0　存储研发、制造与可靠性评测

**本地评测报告**　原题复核截至 {cn(sil['as_of'])}，新增模型请求 {cn(info['first_request'])} 至 {cn(info['last_receipt'])}，北京时间。

[交互式逐题结果](index.html) · [完整 108 题台账](results/all108.csv) · [本轮 36 题回执索引](results/new36.csv) · [13 题旧卷审计](results/replay.csv) · [复算说明](README.md)

## 一　核心结论

**【已证实事实】旧卷复用 13/13，旧题新增请求 0。** 其中 {p} 道按原样判分{outcome("original")}，{e} 道取得扩时判定{outcome("extended")}，1 道因答卷无法按提交格式应用而单列拒绝，5 道商业题均有独立证据但缺 Xcelium / IMC 原分。{pending}叠加 1.0 已严格判定的 3 道，原始 19 题中严格原判 {o['official_pass']+o['official_fail']}/19，{o['official_pass']} 通过、{o['official_fail']} 拒绝、{o['ungraded']} 缺严格原判。其中 {e} 道仅扩时可判、1 道交付契约、5 道商业与 3 道本地版图验收。全量原题 Pass@1 空缺。

**【已证实事实】gpt-6.3-astra，max 强度。** 新增 {info['complete36']}/36 份完整回执，逐题仅首次作答。核心卷 {c['passed']}/26，实测专项 {s['passed']}/10，按题等权合计 **{x['passed']}/36（{pct(x['passed'],36)}）**。保留原通过线。将决策题另外要求达到全局最优、读图要求所有字段在预设范围内，合计 **{x['strict']}/36（{pct(x['strict'],36)}）**。第二个数是诊断指标。

**【测评判断】** 26 题核心卷按原门槛已经饱和。9 道核心隐藏决策全部过线，3 道达到隐藏全局最优。直接读图暴露了两类误差，分别是从灰度分区估计孔径、定位最小孔。新卷能把“达到可用门槛”和“选到最优方案”分开。只有一种模型的一次运行，无法证实对不同模型有统计区分力，亦不能推出量产可用性。

## 二　13 份旧答卷如何判定

| 既有答卷 | 审核口径 | 判定 | 证据摘要 |
|---|---|---|---|
"""
    for a in old:head+=f"| {a['id']} | {PROT[a['protocol']]} | {oldgroup(a)} | {replay_text(a)} |\n"
    head+=f"""
严格原判的必要条件为有效的初始工程负对照与金标正对照。确定失败允许按原脚本在首错退出，判通过要求完成两个种子。扩时结果不得倒填原时限。23010 首次原始物理步骤 600 秒超时，扩时实测总布线长度和建立时间都不达标。商业五题对应的独立检查未声称与 Xcelium 或 IMC 等价。[SiliconBench 逐次运行、输入和种子](silicon/README.md) · [CVDP 原测试和故障注入](commercial/README.md)。

[首轮离线复核存档](silicon/before-recovery-summary.json) 截至 {cn(r["initial_as_of"])}。首轮 8 题中原时限 0/1、仅扩时 1/6，另有 1 道交付契约拒绝，原 19 题严格判分覆盖 4/19。在两项 Linux 物理任务退出后，对 {ntries} 道原时限受阻题按原限制串行复核。原时限新增判定的题号为 {ids}。按题采用通过对照的原时限结论，其余保留首轮独立口径。每个受阻环节最多补做一次。对照复用不增加题数，扩时记录全部保留。[按运行时间排列的对照与答卷证据](results/silicon_runs.csv) 每个实际执行记录只列一次，used_by 标明被哪些判定组合复用。

归档 1.0 的 2 道问答通过，1 道 RTL 拒绝，另 3 道版图本地验收平均 77.85/100，均沿用原记录。工程分析原有 46/47 可判且均对，CORE-TIM-04 因客户端协议异常继续空缺，另 6 道挑战题全对。未重发任何旧题，未将旧得分合入新增卷。

## 三　新增题和实测结果

| 数据层级 | 题数 | 一次通过 | 精确、容差内或全局最优 | 通过率 |
|---|---:|---:|---:|---:|
"""
    for key in LABEL:
        q=z[key];head+=f"| {LABEL[key]} | {q['n']} | {q['passed']} | {q['strict']} | {pct(q['passed'],q['n'])} |\n"
    head+=f"""
| 模型交付 | 数值 |
|---|---:|
| 题位 / 独立 ticket / 完整回执 | 36 / {info['distinct_tickets']} / {info['complete36']} |
| 记录的输入 / 输出 token | {info['usage36']['input_tokens']:,} / {info['usage36']['output_tokens']:,} |
| 单题墙钟中位数 / 最大值 | {statistics.median(r['seconds']for r in rows):.1f} 秒 / {max(r['seconds']for r in rows):.1f} 秒 |
| 可行方案穷举总数 | {info['all_actions']:,} |
| 直接读图单字段命中 | {ps['hits']}/{ps['fields']} |

CLI 0.171.0，客户端逐次指定模型和推理强度，每题上限 1,800 秒，闭卷禁工具。总 token 和输出上限逐题事后核查。记录的输入含协议上下文和缓存输入，不计作纯题面长度，也未据此估算金额。输出记录用量含模型内部推理量，包内只存最终答案和事件摘要。[原始规则和公平性边界](PROTOCOL.md)。

### 直接读图

| ID | 答卷 | 参考 | 逐项绝对容差 | 通过 |
|---|---|---|---|---|
"""
    for v in rows:
        if v['kind']=='image':head+=f"| {v['id']} | {v['answer']} | {short(v['reference'])} | {short(v['tolerances'])} | {'是' if v['passed']else '否'} |\n"
    head+="""
- PIXEL-05 数出 13 个暗孔。中位直径报 384 nm，参考 305 nm，允许 ±45 nm。最大直径报 430 nm，参考 352 nm，允许 ±55 nm。两项分别高估 79、78 nm。
- PIXEL-06 总数也为 13。模型把最小孔放在第一排、x=157，独立连通域复算为第二排、x≈203，超出 16 像素容差。
- PIXEL-04 的两段测量容差均跨 620 nm，离散判断单独按标称深度核对。模型给出的两个深度和判定在本次一致。后续版本应在门槛附近提供灰区选项。两个失分题都要求从光栅图估计按固定阈值计算的量，图像缩放、无工具限制会放大误差。这里评估端到端读图，不能将误差单独归因于工艺知识。

## 四　判别能力和基线

每一行是同题的实际效用，越大越好。名次范围含并列，差距为最优值减模型值。基线只取校准区，SRAM 用 5 近邻，其余按校准目标直接迁移。核心基线是事后解释性对照，BRAM 基线随命题冻结。基线和模型共享可见信息。详见 [方案级统计](results/decision.csv)。

| 决策题 | 可行数 | 模型 | 最优 | 差距 | 名次区间 | 基线 | 均匀随机过线率 |
|---|---:|---:|---:|---:|---:|---:|---:|
"""
    for q in cs:
        head+=f"| {q['id']} | {q['n']:,} | {q.get('model_utility','—')} | {q['optimal']} | {q.get('model_regret','—')} | {q.get('rank_min','—')}–{q.get('rank_max','—')} | {q.get('baseline_utility','—')} | {100*q['random_pass']:.2f}% |\n"
    head+=f"""
11 道隐藏决策与校准基线相比，模型 {b.get('win',0)} 胜、{b.get('tie',0)} 平、{b.get('loss',0)} 负。核心 9 道为 3 胜 6 平。在使用公开历史数据、相似样本对应、相邻层相关、重复读回条件时，简单迁移可能已很强。达到前 10% 不等于超过校准基线。6t-LIB 在过线值有 389 组并列，随机通过率 27.47%。MONITOR 所有 36 颗芯片的上界都被同一测试列捕捉，21 组零损失，保留为低难控制。各题效用单位不同，不取原始差距之和。

### 把门槛收紧会发生什么

以下仅看 11 道目标隐藏的决策题，与原始门槛使用同一并列规则。随机列为在每道可行集合中均匀抽取一项的期望命中数，已计入平局。此表为事后敏感性分析，未重新调用模型，也不改变首轮分数。[逐档差异题号](results/sensitivity.csv)

| 门槛 | 模型命中 | 校准法命中 | 随机期望题数 |
|---|---:|---:|---:|
"""
    for item in info['sensitivity11']:
        head+=f"| {item['gate']} | {item['model']}/11 | {item['baseline']}/11 | {item['expected_uniform']:.4f} |\n"
    head+="""
原门槛下，模型和校准法均为 11/11。收紧至前 0.5% 时模型多命中 3 题，分别是 6T 盲选、GAA 温度与 BRAM 第二题。若要求最优，只有 6T 盲选出现模型独有命中。不能事后选择分差最大的档位报告主成绩。只有 1 个参评模型，这些结果揭示的是相对简单规则的增量，尚不足以证明跨模型区分度。后续应在未见的新工况上预注册效用和误判成本，保留连续损失，并用多种能力水平的独立模型验证排序稳定性。

## 五　原始数据和覆盖缺口

| 指定对象 | 官方目录与访客访问 | 本次实际送测 |
|---|---|---|
| [长鑫 DRAM SEM](https://nbsdc.cn/general/dataDetail?id=687cedcd195d26269b0d2630&type=1) | 1,150 张 JPG 与 label.csv，抽取标签文件要求登录 | [Carinthia-S 逐图派生记录](sources/README.md) 5 题。[Bath 研究档案](semraw/README.md) 94 份 TIFF 中从 00726 实际选 10 张图，6 题直接读图 |
| [8 英寸 GAA SRAM](https://nbsdc.cn/general/dataDetail?id=6a15c38ef175604afc64c641&type=1) | 17、33、35 号 die 各读、写、保持，9 CSV，抽取 17 号保持表要求登录 | ESDED GAA 文献转录 4 题、OpenYield 仿真 5 题、[两块 28 nm FPGA 片内 BRAM](sramraw/README.md) 的 14 份实测读回 4 题 |
| [新结构 3D NAND](https://nbsdc.cn/general/dataDetail?id=694c0e15195d261fbbe14dd0&type=1) | ERS/PGM 配对的 3 类电学量，6 CSV，抽取 125 度保持文件要求登录 | [严强，ScienceDB 128 层 YMTC NAND](https://doi.org/10.57760/sciencedb.space.02792) 11/11 FIG、56,532,989 字节，11 题。测的是辐照响应 |
| HBM | [HBM-Power 的测试表](sources/hardware.json) | 36 颗芯片 bank group 电流记录，1 题 |

**三组指定原件均无文件成功下载，计 0 题。** [目录和访客回执](dataset/status.json) 与 [离线导入检查](dataset/inspect_local.py) 分开保存。文件树包含元数据，不提供实验值。94 个 TIFF 为作者归档图版，不能全部认定为独立 SEM 样本。实测读回原包逐文件和工作表交叉核验，因上游无明确再分发许可仅本地另存，包内有逐窗口观测、校验与获取脚本。企业 CP、FT、失效分析和真实工单未纳入本次新增卷。

## 六　使用建议和局限

1. 固定比较时保留核心 26 与专项 10 两个面板，同时看一次通过、全局最优命中和对校准法净提升。当前模型在离散和数字题上仍有天花板，6 道视觉题也不足以外推至 100 多类长鑫缺陷识别。
2. 同源图、同芯片跨电压、同板重复读回和同一分割器的不同任务不是独立观测。题目按批构建，其中部分题在看到前批表现后加入。未改动已送测试题、容差或评分器。多模型验证时应一次冻结全卷，另备保密企业留出。
3. 保留原始输入哈希。若获得授权的 Xcelium、IMC 和三套指定原件，先复用 5 份商业答卷，再审核新文件的单位、来源和分组。任何新增数据题使用新批次，不向原轮补写分数。

[全部证据和命令](README.md) · [NAND 图数组复算](nand/README.md) · [SEM 图像真值](semraw/BATH-00726/source_labels.json) · [本轮总账](results/overall.json)
"""
    return head
def dashboard(rows,cs,info,old):
    e=lambda v:escape(str(v),quote=True)
    t=(ROOT/'dashboard.tpl').read_text()
    q=info['new36'];o=info['original_19'];p=info['old_13'].get('original',0)
    cards=[('新增一次通过',f"{q['passed']}/36",pct(q['passed'],36)),('精确、容差内或最优',f"{q['strict']}/36",'附加诊断指标'),('19 题严格原判',f"{19-o['ungraded']}/19",f"{o['official_pass']} 通过，{o['official_fail']} 拒绝"),('旧题新增模型请求','0','13/13 核对答卷摘要')]
    insert=dict(CARDS=''.join(f'<div class=card><span>{title}</span><b>{number}</b><span>{note}</span></div>'for title,number,note in cards),
       DATE=cn(read('silicon/summary.json')['as_of']),BARS='',OPTIONS='',DETAILS='',DECISIONS='',OLD='')
    insert['CURVE']=''.join(f'<option value="{i}">{v["gate"]}</option>'for i,v in enumerate(info['sensitivity11']))
    insert['SENS']=short(info['sensitivity11']).replace('<',r'\u003c')
    for family,label in LABEL.items():
        a=info['by_material_family'][family];n=a['n']
        insert['BARS']+=f"""<div class=bar><span>{e(label)}</span><span class=rail><i style="width:{100*a['strict']/n}%"></i><em style="width:{100*(a['passed']-a['strict'])/n}%"></em></span><b>{a['passed']}/{n}</b></div>"""
        insert['OPTIONS']+=f'<option value="{e(family)}">{e(label)}</option>'
    keys={k['id']:k for data in (registry(),lab.labs()) for _,qs in data.values()for k in qs}
    for a in rows:
        i=a['id'];k=keys[i];family=a['family'];state='miss' if not a['passed']else 'pass' if a['strict']else 'partial'
        shade={'miss':'bad','pass':'good','partial':'warn'}[state]
        label={'miss':'未通过','pass':('命中最优'if 'utility'in a else '通过'),'partial':'过线未最优'}[state]
        path=('lab/' if a['suite']=='lab'else '')+'results/'+a['stage']+'/'+i+'/'
        photos=''.join(f"""<img loading="lazy" src="{e(im['file'])}" alt="原题 SEM 图 {idx+1}">"""for idx,im in enumerate(k.get('assets',[])))
        details='完整数值逐项核对'
        if 'regret'in a:details=f"""效用 {a['utility']}，最优 {a['best']}，差距 {a['regret']}。可行方案 {a['n']:,}，严格更优 {a['strictly_better']}，同分 {a['tied']}。"""
        if 'fields'in a:details=f"""容差 {short(k['tolerances'])}。逐项绝对误差 {short(a.get('absolute_error'))}，{sum(a['fields'])}/{len(a['fields'])} 项合格。"""
        insert['DETAILS']+=f"""<details data-f="{e(family)}" data-s="{state}"><summary><b class=mono>{e(i)}</b><span>{e(LABEL[family])}</span><span class={shade}>{label}</span><span class=note>{a['seconds']:.1f} 秒</span><span class=note>详情 ↕</span></summary><div class=body><div class=pics>{photos}</div><pre>{e(k['prompt'])}</pre><div class=flex><div><b>实际答案</b><pre>{e(a.get('answer'))}</pre></div><div><b>参考答案</b><pre>{e(short(a['reference']))}</pre></div></div><p>{e(details)}</p><p class=hash>{e(k['provenance'])}</p><p class=hash>SHA-256　{a.get('answer_sha256')}</p><a href="{path}ticket.json">请求记录</a>　<a href="{path}receipt.json">回执与用量</a></div></details>"""
    for a in cs:
        insert['DECISIONS']+='<tr>'+''.join(f'<td>{e(v)}</td>'for v in [a['id'],a['n'],a['model_utility'],a['optimal'],a['model_regret'],a['rank_min'],a.get('baseline_utility','—'),f"{100*a['random_pass']:.2f}%"])+'</tr>'
    for a in old:
        url='commercial'if a['protocol']=='independent'else 'silicon'
        links='　'.join(f'<a href="{url}/{e(f)}">{e(Path(f).name)}</a>'for f in a['evidence'])
        insert['OLD']+=f"""<details><summary><b class=mono>{e(a['id'])}</b><span>{PROT[a['protocol']]}</span><span>{oldgroup(a)}</span><span class=note>{e(a.get('stage')or '—')}</span><span>证据 ↕</span></summary><div class=body>{e(replay_text(a))}<p class=hash>旧卷答案 SHA-256　{a['answer_sha256']}</p>{links}</div></details>"""
    for k,v in insert.items():t=t.replace('{{'+k+'}}',v)
    return t
def generate(check=False):
    os.chdir(ROOT)
    recount.main(check);lab.report(check)
    rows,cs,sheets,info=compile_runs();old=read('results/replay.json')
    info['recovery'],each=timeline()
    require(info['recovery']['final_original_19']==19-info['original_19']['ungraded'])
    for p,v in [('results/overall.json',info),('results/decision.json',cs)]:
        if check:require(read(p)==v,p)
        else:write(p,v)
    outputs={'results/silicon_runs.csv':recount.csvdata(each),'results/sensitivity.csv':recount.csvdata(info['sensitivity11']),'results/new36.csv':recount.csvdata(rows),'results/all108.csv':recount.csvdata(sheets),'results/decision.csv':recount.csvdata(cs),
        '报告.md':report(rows,cs,info,old).encode(),'index.html':dashboard(rows,cs,info,old).encode()}
    for f,b in outputs.items():
        if check:require(Path(f).read_bytes()==b,f)
        else:Path(f).write_bytes(b)
    print(info['new36'],info['baseline'])
if __name__=='__main__':generate('--check'in sys.argv)
