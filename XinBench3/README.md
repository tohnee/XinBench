# XinBench 3.0  ·  存储研发与制造工程评测

2026 年 12 月 30 日，上海时间。评测对象为 Codex CLI 报告的 `gpt-6.3-astra`，推理强度 `max`。本版以可执行的工程约束、实测数据派生决策和工具反馈为重点。

**先读 [实测报告](报告.md)，再打开 [主榜对照](index.html) 和 [独立压力组](stress/index.html)。** 两份 HTML 无外部依赖。点题名可逐题核对答案、公开试验记录和隐藏验收。评测方包内有解、判分器和留出数据，不能交给受测系统。独立试卷只提供题面和协议，Agent 试验必须由评测方代理执行。

## 设计与版本

| 题组 | 工程交付 | 终验 | 材料 |
|---|---|---|---|
| RTL · 4 | 修复 DRAM 刷新、交错 SRAM FIFO、SECDED 擦洗和 NAND 重试的控制网络 | Icarus Verilog 核对时序轨迹，功能通过后用 Yosys 检查结构与资源 | [规格、来源和控制](rtl/README.md) |
| ANA · 4 | 6T、8T、位线驱动、1T1C 离散尺寸与偏置 | ngspice 运行三组公开角和三组留出角，联合检查最坏值与成本 | [电路和 OpenRAM 模型](analog/README.md) |
| FAB · 6 | BRAM 备行列与交织、NAND 纠错与备份、HBM 工位与电流轨校准 | 在公开和留出测量上重算损失，分别与离线最优及容差比较 | [原始出处、派生规则和限制](fab/README.md) |
| DFM · 2 | 在现有写驱动和读放大器 GDS 上分配金属填充 | KLayout 写回重读、图形差分、间距、投影和两组密度窗 | [版图来源和几何验收](layout/README.md) |
| 独立压力组 · 6 | 电路跨场景校准、实测优化与逻辑 ECO 各两题 | 匹配主榜预算和两种模式，各题独立判定 | [范围登记](stress/plan.json) · [锁定题面](stress/questions.jsonl) |

主榜先封存，启动答题后看到首批四对均过，再决定增加六题压力组。压力组单独封存、单独统计，不合并推算一个事前定义的 22 题主分。压力组作者未获主榜答案。没有依据模型结果改主榜、挑掉题目或挑选最佳答案。各版同源材料有重叠，旧题与本轮的 ID 和完整提示词摘要无重合。历史题没有再次发送。

[2.0 公开归档](archive/XinBench-2.0-Public.zip) 内含 1.0 的公开归档，沿用 [v2.0.0](https://github.com/tohnee/XinBench/releases/tag/v2.0.0) 原始资产。历史 108 道和本次 22 道共 130 个题目编号。模式只重复测量同一题，不算额外题目。历史缺判项沿用原状，不能宣称全库完成原判。完整包仅保留有依据的题面、数据表、允许纳入的模型与研究证据，不打包商业工具、授权受限的原始数据或用户凭据。

## 同题配对

1. 每题固定同一 UTF-8 题面和验收函数。闭卷无工具。受限 Agent 仅有 `test_candidate`，每次接收一个方案的 JSON 字符串，最多六次，每次只返回公开反馈。它不能运行任意 Python、shell、联网检索或查看评分目录。两种模式的开发者指令明确了不同的作答协议。Agent 可看到更多观测且上下文包含工具消息。
2. 每个条件各一个全新临时线程和一次 `turn/start`，无模型降级和实验层重投。两个条件同为 1,800 秒，外加独立的启动检查。总 token 上限 196,608，输出上限 65,536，根据 CLI 上报的累计量事后检查，工具往返会重复计入上下文。总量、缓存和输出分开列出，不能直接折算价格或计算量。记录经过的时间含启动、等待及工具执行。本机并发运行，时间受排队与负载影响。
3. 随机种子 300021 打乱题对，按对交替指定先派发的模式，排队顺序允许重叠。不同模式没有共享会话或反馈。关闭可用 MCP 工具和常规工具，检查模型、强度、提供方、只读沙盒、工具事件和回执。两边都有宿主环境的通用指令来源，未宣称 API 层的上下文逐 token 一致。服务端内部实现、训练集和缓存不受评测方控制。
4. 正式派发前，按题目和模式排他创建票据并落盘。已有票据但回执不明时隔离，不能再次提交。正式试卷之外做过一次仅含校准码的工具通信检查，不计成绩。记录时间以 UTC 写入。只保存最终答案、工具候选、回传指标、必要元数据和计数，没有保存隐藏思维文本。
5. 正式判定只看单回合的最终 JSON。结构错误、超预算和确认启动后的超时记失败。服务端异常、无法确认的回执和基础设施故障需单列，不折作模型错误。只要还有未知，整组该条件的 Pass@1 保持空值。辅助分保留赛道自身量纲转换，不跨赛道排名。工具试验的第一版只在离线用相同终验复判，没有把最好的一版替换最终提交。

## 复验

原环境为 macOS arm64、Python 3.11.7、Icarus Verilog 13.0、Yosys 0.70+286、ngspice 47、klayout.db 0.30.14。参考 [实际工具指纹](rtl/controls.json) 和 [模拟器版本](analog/evidence/tool.txt)。命令行工具需置于 PATH，KLayout 可通过环境变量 `XB3_KLAYOUT_PYTHON` 指向含该模块的 Python 解释器。判分在可写目录进行，临时目录独立并自动清理。工具及 PDK 版本变化可能影响数值、综合映射或文件摘要。额外的版图穷举诊断用 NumPy 2.4.6。

在解压出的 XinBench3 目录执行。仅第一组文件摘要、协议测试和离线报告可不依赖 EDA 工具。

```sh
shasum -a 256 -c SHA256SUMS
python3 -B release.py
python3 -B test_protocol.py
python3 -B bench.py verify
python3 -B stress/bench.py verify
```

有相同工具环境时运行以下复验。全过程使用已有回执，无模型请求。分析脚本会核对会话指纹、输入、公开反馈、最终判定、首案追评和汇总，再按字节与归档结果比较。环境缺失时先恢复工具，勿用新答卷替代旧回执。

```sh
python3 -B bench.py controls
python3 -B stress/bench.py controls
python3 -B analysis.py --check
python3 -B stress/analysis.py --check
python3 -B evidence.py
python3 -B supplement.py
python3 -B review.py
```

单题离线打分从标准输入读一个 JSON 对象。公开代理只可调用 probe，禁止把 grade 或本地路径交给受测模型。

```sh
python3 -B bench.py probe XB3-ANA-6T < results/designs/XB3-ANA-6T/agent/candidate.json
python3 -B bench.py grade XB3-ANA-6T < results/designs/XB3-ANA-6T/agent/candidate.json
```

模型实测入口是 experiment.py，必须显式选择实时提交。发布副本中的票据会阻止再次发送，复核无需登录或执行该入口。新实验应在独立目录、独立实验编号和获准的资源下进行，保留历史证据。公开本地题目及答案后，新的严格盲测需要未泄露的留出样本。

## 文件索引

- [主榜冻结清单](freeze.json)、[压力组冻结清单](stress/freeze.json) 固定题面摘要、评分脚本、门槛、控制结果与评测协议。辅助诊断、报告和导出脚本以包级 SHA256SUMS 验证，不属于事前主分。
- [逐条件账本](results/ledger.csv) 含两个题组的 44 个模式位置。[主榜配对表](results/paired.csv)、[压力配对表](stress/results/paired.csv) 与各自的 verdicts.json 支持独立分析。各题 runs 目录保留 ticket.json 和 receipt.json。摘要用于核对本地一致性，不等同于服务商数字签名。
- [主榜工程余量](results/headroom.csv) 将最小值约束的实测减阈值、最大值约束的阈值减实测分别除以阈值绝对值。零约束只列原始差错。指标是离线诊断，不修改判决。
- [主榜物化设计](results/designs/index.json) 从最终答卷重建可用设计。电路附各角网表和提取读数，RTL 附 DUT、测试台、向量、仿真摘要及通过功能门槛时的综合直方图，DFM 附回写 GDS，实测决策附方案与损失明细。超预算终稿单列，由 supplement.py 输出离线复判的设计文件。压力组的类似记录在 stress/results/designs 下。
- [判分器与解空间诊断](diagnostics/README.md) 说明逻辑变异、合法方案精确计数与随机试验。所有控制样本均与模型结果分开。


## 独立压力与补充分析

压力组的 [ECO](stress/eco/README.md)、[PVT](stress/pvt/README.md)、[LOT](stress/lot/README.md) 分别说明逻辑优化、跨档电路与新增 HBM2 实测数据。两套任务都由同一套 CLI 通道运行。主榜最多 6 个并发位置，压力组最多 4 个，两批有重叠。工具与时间预算按每个任务独立计数。

[主榜补充表](results/sensitivity.csv) 和 [独立压力组补充表](stress/results/sensitivity.csv) 是事后敏感性检查。official 统一遵守所有预算。engineering_answer_only 只看实际收到的终稿能否满足工程要求，未收终稿时留空。ignore_total_token_cap 仅取消总 token 上限，保留输出和时间等要求。subtract_cached 用上报总量减去缓存输入，再对照原始上限。这两种假设都没有重跑模型，不是同等条件下新做的实验。受限 Agent 可能被累计输入上限更频繁地截断计分。

终稿以外的试验在评测完成后用留出重新检查，记录在两组各自的 results/probe_replay.csv 和 results/supplement.json。any_joint_pass 检查试验中曾经出现过的可行方案，绝不把它补进正式成绩。主榜和压力组的首案对比只在有首案且按预算完成的 Agent 答卷上计算，分母单列。补充表另列实际发起过试验的超限回合。追评材料仍属于评测方私有部分。

python3 -B release.py 校验完整归档，无网络、模型和 EDA 调用。python3 -B release.py --package 仅供在独立副本重新生成两个压缩包。完整包中的公开材料、代码和模型沿用各自上游条款，未统一授予新的第三方再分发权。主榜与压力组都是新编工程题，没有将 2.0 的代理判分改为官方判分，也没有引入企业内部工单、生产 PDK 或商业仿真授权。
