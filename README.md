# XinBench 3.0

**存储芯片研发、制造与可靠性评测** · DRAM / HBM / SRAM / 3D NAND / SSD

[3.0 Release](https://github.com/tohnee/XinBench/releases/tag/v3.0.0) · [完整评测包](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Astra63-Max.zip) · [独立试卷](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Exam22.zip) · [逐题成绩 CSV](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Results.csv) · [研究报告](XinBench3/报告.md) · [发布校验](PUBLICATION.md)

XinBench 用存储工程任务评测大模型能否交付通过独立验收的设计与决策。3.0 新增 **16 道主榜题和 6 道独立压力题**，使用真实 EDA 工具及实测数据派生的工程约束。连同 1.0 的 72 题和 2.0 的 36 道新增题，仓库保留 130 个不同题目编号。本轮只测 22 道新题，历史成绩另列。SSD 任务见历史版本。

> [!IMPORTANT]
> 组织测试时请只向模型提供 [Exam22](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Exam22.zip) 中的当题题面和对应协议，由评测方托管公开试验。仓库和完整包包含参考方案、留出数据及模型答卷。公开后的严格盲测需要另备未泄露的留出样本。

## 6.3 Astra Max 实测

2026 年 12 月 30 日，Codex CLI 0.171.0 报告的模型为 `gpt-6.3-astra`，推理强度为 `max`。44 次独立作答全部判分，含 1 次超预算失败。每题每模式一次最终提交，以通过公开和留出验收的题数计算 Pass@1。

| 3.0 主榜 | 闭卷 | 受限 Agent | Agent 公开试验 |
|---|---:|---:|---:|
| [RTL 控制网络](XinBench3/rtl/README.md) | 4/4 | 4/4 | 4 |
| [晶体管电路设计](XinBench3/analog/README.md) | 4/4 | 4/4 | 20 |
| [实测数据与制造决策](XinBench3/fab/README.md) | 5/6 | 4/6 | 18 |
| [版图金属填充](XinBench3/layout/README.md) | 2/2 | 2/2 | 5 |
| **主榜 Pass@1** | **15/16 · 93.75%** | **14/16 · 87.50%** | **47** |

**主榜相差 6.25 个百分点，唯一产生差异的是 BRAM 双端口配对题。** Agent 终稿通过工程验收，累计 359,285 个 token，其中 251,942 个为缓存输入，超过事先冻结的 196,608 上限。对同一批终稿只做工程验收，两种模式均为 15/16。双方都在 HBM 双电流轨校准题上超过留出损失上限。[原始回执](XinBench3/runs/XB3-FAB-PAIR/agent/receipt.json) · [预算敏感性](XinBench3/results/sensitivity.csv) · [主榜配对表](XinBench3/results/paired.csv)

### 独立压力组

| 赛道 | 闭卷 | 受限 Agent | Agent 首案离线终验 |
|---|---:|---:|---:|
| [跨工况电路校准](XinBench3/stress/pvt/README.md) | 2/2 | 2/2 | 2/2 |
| [HBM2 排程与采样](XinBench3/stress/lot/README.md) | 2/2 | 2/2 | 0/2 |
| [门级逻辑优化](XinBench3/stress/eco/README.md) | 2/2 | 2/2 | 1/2 |
| **压力组** | **6/6 · 100%** | **6/6 · 100%** | **3/6** |

主榜最先完成的四对题均通过后，研究者追加并独立冻结这六题，故两组分开报告。压力组 Agent 进行了 19 次公开试验。首案到终稿由 3/6 提升到 6/6，闭卷也通过全部六题。单模型、单轮小样本且得分集中在高位，尚不足以证明两种模式有稳定优劣。[压力组配对表](XinBench3/stress/results/paired.csv) · [首案与终稿](XinBench3/stress/results/probe_replay.csv) · [44 份回合账本](XinBench3/results/ledger.csv)

## 如何复核 3.0

- **协议**　两种模式使用相同题面、独立临时线程、每题 1,800 秒和 65,536 个输出 token 上限。累计预算包含缓存输入和工具往返。闭卷无工具。受限 Agent 每题最多调用 6 次 `test_candidate`，只获得公开反馈，不能执行任意脚本或联网。正式成绩只计最终提交。[冻结协议](XinBench3/freeze.json) · [压力组协议](XinBench3/stress/freeze.json)
- **工程验收**　Icarus Verilog 与 Yosys 检查逻辑和综合约束，ngspice 运行晶体管级瞬态仿真，KLayout 回写并检查 GDS。实测决策使用 BRAM 低压读回、128 层 NAND 辐照及 HBM2 电流数据。预算和验收阈值是研究设定，结果不能换算为量产良率或代工厂签核。[判分诊断](XinBench3/diagnostics/README.md)
- **离线查看**　下载并解压完整包，或克隆本仓库，在浏览器中打开 `XinBench3/index.html` 和 `XinBench3/stress/index.html`。点题名查看题目、答案、试验轨迹和最终反馈。

[3.0 完整包](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Astra63-Max.zip) 已包含历史 ZIP，解压后可直接核验。Git 检出保留所有 3.0 题目、仿真文件、答卷和结果，以及 2.0 的全部 493 个文件。为避免重复存放同一批数据，**仅 Git 检出需先在仓库根目录执行**以下命令，使用已有历史文件离线恢复嵌套的 2.0 ZIP。

```sh
python3 -B publication/restore.py
```

如果本机 zlib 生成的压缩字节不同，可用 `python3 -B publication/restore.py --fetch` 从官方 2.0 Release 下载并核对原包 SHA-256。恢复后在仓库根目录使用 Python 3.11 执行校验。以下命令不发起模型请求。

```sh
cd XinBench3
python3 -B release.py
python3 -B bench.py verify
python3 -B stress/bench.py verify
python3 -B test_protocol.py
```

按照 [工具环境与复算说明](XinBench3/README.md) 配好 EDA 环境后，继续在 `XinBench3` 目录执行逐题复判。

```sh
python3 -B analysis.py --check
python3 -B stress/analysis.py --check
```

## 历史版本

[2.0 Release](https://github.com/tohnee/XinBench/releases/tag/v2.0.0) · [2.0 研究报告](XinBench2/报告.md) · [历史 108 题台账](XinBench2/results/all108.csv) · [2.0 评测协议](XinBench2/PROTOCOL.md) · [1.0 报告](XinBench/报告.md)

### 2.0 实测

2026 年 12 月 30 日，客户端指定 `gpt-6.3-astra` 与 `max` 推理强度。共 36 个独立请求和 36 份完整回执。每题只计首次作答，禁工具，墙钟上限 1,800 秒。客户端记录不能核实服务商内部路由。

| 试卷 | 主门槛通过 | 精确、容差内或全局最优 |
|---|---:|---:|
| 核心卷 | 26/26 | 20/26 |
| 实测与图像专项 | 8/10 | 7/10 |
| **新增合计** | **34/36 · 94.44%** | **27/36 · 75.00%** |

右列是附加诊断。11 道隐藏目标决策题的逐题效用与简单校准法相比为 4 胜 7 平，模型命中隐藏全局最优 4 次，校准法 3 次。只有一种模型的一轮测量，尚不足以证明跨模型区分度。详见 [36 题逐题记录](XinBench2/results/new36.csv)、[13 道决策题](XinBench2/results/decision.csv) 与 [门槛敏感性](XinBench2/results/sensitivity.csv)。

### 原始答卷复核

13 份旧答卷原样复用，旧题新增模型请求 0。5 道原时限判定中 1 道通过、4 道拒绝。2 道仅扩时验证均被拒绝，1 道提交格式被拒绝，5 道商业题有独立工程证据，缺少授权 Xcelium / IMC 的原分。加上原有判决，**19 道原题取得严格原判 8 道，其中 3 通过、5 拒绝**。另有 3 道版图仅本地验收。不计算跨版本总通过率。

[复核台账](XinBench2/results/replay.csv) · [45 次执行记录](XinBench2/results/silicon_runs.csv) · [SiliconBench](XinBench2/silicon/README.md) · [商业仿真](XinBench2/commercial/README.md) · [1.0 历史报告](XinBench/报告.md)

### 2.0 本地查看与核分

以下命令从仓库根目录开始。克隆后用浏览器打开 `XinBench2/index.html` 即可查看、筛选及展开每份答卷。也可下载 [2.0 公开包](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-2.0-Public.zip) 解压，内含 1.0 公开归档。以下命令在 Python 3.11 下验证，均不发起模型请求。

```sh
cd XinBench2
python3 -B release.py --verify
python3 -B publish.py --check
python3 -B -m unittest discover -s tests
```

评测其他模型时，保留每题的原始输出字符串。每行 JSON 对象仅含 `id` 和 `answer` 字段，例如 `{"id":"XB2-GAA-BIAS","answer":"[]"}`。允许单文件或分卷输入。缺题时完整卷比例留空。

```sh
python3 -B score36.py answers.jsonl > scored.json
```

[使用与复算说明](XinBench2/README.md) 说明了图像加载顺序、预算和复核边界。完整图像校验使用 Pillow，验证环境为 12.2.0。

```sh
python3 -B verify_all.py --public
```

## 公开范围与外部依赖

- 3.0 保留 [OpenRAM 模型卡、原始许可和来源索引](XinBench3/analog/models)，以及由这些卡生成的网表。[发布说明](PUBLICATION.md) 列出原始测量和模型的使用边界。
- 1.0 和 2.0 的公开版将仿真日志中的本机用户路径替换为通用路径，重新计算关联的记录与归档摘要。原题面、冻结判分引擎、108 份票据和回执保留原字节。发布版哈希与本地研究包不同。见 [发布核对记录](PUBLICATION.md)。
- 2.0 含 11 份 128 层 NAND 辐照图文件、94 份 Bath 研究图版和相应派生量。原始来源、许可及改动分别见 [NAND](XinBench2/nand/README.md)、[SEM](XinBench2/semraw/README.md)、[BRAM](XinBench2/sramraw/README.md) 和 [1.0 上游声明](XinBench/third_party/README.md)。
- 长鑫 SEM、8 英寸 GAA SRAM 和新结构 3D NAND 的指定原件均未取得。仅保存 [目录与权限记录](XinBench2/dataset/status.json)。试题另用公开实测材料、文献数字化曲线或仿真表，不据此推断相关厂商的量产良率。企业真实 CP、FT 和工单未进入本次评测。
- 8 份 HBM 与 SEM 来源 CSV、版图工艺支持文件、FPGA BRAM 原 ZIP 按出处获取。确认上游使用条件后可从仓库根目录执行下面的命令。普通查分无需下载这些文件。

```sh
python3 -B XinBench2/sources/restore.py --fetch
python3 -B XinBench2/verify_all.py
python3 -B XinBench/layout/restore.py --fetch
python3 -B XinBench2/sramraw/audit.py --fetch
python3 -B XinBench2/sramraw/verify.py --raw
```

第三方材料沿用各自许可。公开可见不构成对全部来源的统一再授权。复跑原始物理设计或仿真需另备相应 EDA 工具与隔离环境。模型答卷或上游工程中的可执行内容应当在隔离环境中运行。
