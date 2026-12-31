# XinBench 4.0.1

**存储芯片研发、制造与可靠性评测** · DRAM / HBM / SRAM / 3D NAND / SSD

[4.0.1 Release](https://github.com/tohnee/XinBench/releases/tag/v4.0.1) · [公开完整包](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Public.zip) · [下载交互式看板](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Dashboard.html) · [GLM 实测包](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-GLM54-Max.zip) · [六模型排行榜](output/XinBench-4.0/排行榜.md) · [题库盘点](output/XinBench-4.0/题库盘点.md) · [七道公开样例](XinBench4/public_exam/README.md) · [发布核验](https://github.com/tohnee/XinBench/blob/v4.0.1/PUBLICATION.md)

XinBench 用可执行的工程验收评测大模型。4.0 主集有 **25 道题**，覆盖控制器修复、DRAM 时序恢复、SRAM 宏布局、晶圆刻蚀和 DDR4 现场预警等任务。另有 2 道追加压力题独立计分。1.0 至 3.0 的题目、报告和版本归档继续保留。

**GLM-5.4 Max 补测完成。** 主集闭卷 16/25（64%），受限 Agent 19/25（76%），净增 3 分。Agent 与 GPT-6.3 Astra Max 同为 19 分，25 道题中各有 2 道独自通过。闭卷共同定分的 24 题中，Astra 得 21 分，GLM 得 16 分。其他模型覆盖不齐，暂不排六模型名次。

4.0.1 沿用 4.0 的冻结题面、判分器和预算。本版归档补测成绩，增加同题比较和题库筛选。历代正式选入的任务含独立组按题面精确去重有 **156 道**。把上游候选也算入的 **1,069 份输入** 中，913 份未进入任何一版选集。只有 7 道自编题在本版单独提供公开题面。

## 六模型 Max 排行榜

[GLM 补测与同题比较](output/XinBench-4.0/GLM实测.md) · [GLM 逐题 CSV](output/XinBench-4.0/glm-max.csv)

2026-12-31T08:41:54+08:00 核分快照。分数为**得分 / 已定题数**。两种模式各有 25 道主集题，只有全部定分才显示该组百分比。横线表示缺测，模型按固定顺序排列。

| 模型 | 闭卷主集 | 闭卷待定 | Agent 主集 | Agent 待定 | 本轮证据 |
|---|---:|---:|---:|---:|---|
| **GPT-6.3 Astra Max** | **21/24** | 1 | **19/25 · 76.00%** | 0 | 原题复用与本轮新答卷 |
| **GLM-5.4 Max** | **16/25 · 64.00%** | 0 | **19/25 · 76.00%** | 0 | 复用 7 份历史闭卷，其余独立测量 |
| DeepSeek V4.1 Flash Max | 1/2 | 23 | — | 25 | 部分闭卷原题 |
| Kimi K3.1 Pro Max | — | 25 | — | 25 | 旧 R2 去重 4/5，另列历史诊断 |
| Claude Opus 5.6 Max | — | 25 | — | 25 | 暂无本轮判决 |
| Claude Fable 5.2 Max | — | 25 | — | 25 | 暂无本轮判决 |

Astra 闭卷首轮缺少一份异步 FIFO 答卷。已有历史补测答卷的两版原判均未通过。**含补测的闭卷累计值为 21/25（84.00%）**，不回填首轮。GLM 和 DeepSeek 的样本范围不同，不按局部得分率排序。

[闭卷与 Agent 分榜](output/XinBench-4.0/排行榜.md) · [汇总 CSV](output/XinBench-4.0/leaderboard.csv) · [闭卷逐题](output/XinBench-4.0/closed.csv) · [Agent 逐题](output/XinBench-4.0/agent.csv) · [同题配对](output/XinBench-4.0/paired.csv) · [缺测核对](output/XinBench-4.0/缺测核对.md)

## GLM-5.4 Max 实测

| 任务 | 闭卷 | 受限 Agent |
|---|---:|---:|
| 主集 25 | 16/25 · 64.00% | 19/25 · 76.00% |
| 其中原题 11 | 4/11 · 36.36% | 6/11 · 54.55% |
| 其中新增工程 14 | 12/14 · 85.71% | 13/14 · 92.86% |
| 控制器 6 | 6/6 · 100.00% | 5/6 · 83.33% |
| 物理设计 2 | 2/2 · 100.00% | 2/2 · 100.00% |
| 实测数据 6 | 4/6 · 66.67% | 6/6 · 100.00% |
| 独立压力组 2 | 1/2 · 50.00% | 1/2 · 50.00% |

两种模式共同定分的 25 道主集题中，闭卷 16 分，受限 Agent 19 分。Agent 提高 4 题、持平 20 题、下降 1 题。 详见[配对分析与限制](output/XinBench-4.0/GLM实测.md)。

## GPT-6.3 Astra Max 实测

| 任务 | 闭卷 | 受限 Agent |
|---|---:|---:|
| 七赛道存储原题，11 道 | 8/10，1 道待定 | 7/11 |
| 控制器与协议，6 道 | 6/6 | 6/6 |
| 版图与时序，2 道 | 2/2 | 2/2 |
| 实测数据与制造，6 道 | 5/6 | 4/6 |
| **其中新增工程题小计，14 道** | **13/14 · 92.86%** | **12/14 · 85.71%** |
| **主集首轮，25 道** | **21/24，1 道待定** | **19/25 · 76.00%** |
| 追加压力组，独立 2 道 | 2/2 | 2/2 |

同题配对的 24 道主集题中有 22 道持平。受限 Agent 少得的两分来自不同原因。

- **预算约束**　外存 AXI FIFO 的终稿通过了[离线 SiliconBench 功能原判](output/XinBench-4.0/overbudget_diagnostic.json)。客户端在终稿返回后记录到 439,112 个累计 token，含缓存输入，超过 196,608 的计分上限，正式判零。
- **跨厂商泛化**　DRAM 时序表征的 Agent 终稿通过公开校准，在未见厂商的 tRCD 图样损失上未达标。两种模式在 DDR4 现场预警的 5% 复检容量条件下均未通过留出验收。此处标签为后续登记告警，不能直接解释为物理故障率。

新增 14 题的闭卷累计用量为 287,622 token，Agent 为 915,894 token，包含 43 次公开试验。离线复判 Agent 的首次试验方案时，10/14 通过终验，正式终稿为 12/14。没有向模型返回私有终验结果。两道压力题在观察到早期高通过率后追加，现有证据仍不足以证明已解决强模型饱和。

[Astra 27 题明细](output/XinBench-4.0/astra-max.csv) · [完整实测报告](output/XinBench-4.0/实测报告.md) · [新增题分析](output/XinBench-4.0/新增工程题分析.md) · [脱敏收据](output/XinBench-4.0/receipts.json) · [逐项验收](output/XinBench-4.0/measurement_checks.csv)

## 原题接入与工程扩展

| 赛道 | 范围 | 验收方式 |
|---|---|---|
| [七套原判](XinBench4/original/README.md) | CVDP Heavy、CVDP RTL、ChipBench、RTLLM、SiliconBench、Verified Heavy、Verified RTL | 固定版本原测试程序与提交约束，保留双版判决和防作弊检查 |
| [控制器与协议](XinBench4/extensions/control_data/README.md) | OpenHBM、LiteDRAM、Ramulator 2、DreamRAM | 多文件修复、原生模拟、Python 与 RTL 三路核验 943 条命令 |
| [物理设计](XinBench4/extensions/physical_data/README.md) | Rule2DRC、PlaceReasoner-Bench | KLayout 读取 12 个原始 GDS，OpenSTA 验收 12 条派生地址路径，范围限于研究任务 |
| [实测与制造](XinBench4/extensions/empirical_data/README.md) | CMU-SAFARI 三项实测、BSC Mess、BOSCH ZFM、SmartMem | 按器件、配置或批次隔离。刻蚀覆盖 88 片晶圆，现场数据核对 21,885 个完整成员 |
| [独立压力组](XinBench4/extensions/stress_data/README.md) | 跨协议调度与热约束四栈容错 | 12,096 个请求排列与 1,474,200 个设计方案的穷举对照 |

七赛道的 **1,212 个二元判分位置** 合并为 **932 份独立输入**。其中 280 对共用同一份答卷。主集选取 11 份存储相关输入，对应 15 个原判位置，覆盖全部七个赛道。ChipBench 与 RTLLM 采用冻结的 ChipAgents Verified 版本。使用商业模拟器的 280 个位置、123 个文本指标和 4 个对照超时位置不在上述分母内。

原题目录、14 道新增工程题与 2 道压力题合计 948 份独立输入。原题目录与既往版本有 9 份重叠。全库接入范围和本轮实测范围分别见[目录复算](XinBench4/original/recount.py)及[原判分项](output/XinBench-4.0/原判分项.md)。

## 判分与复核

1. 同一模型、模式、输入只认一次正式尝试。若同一输入有两版判分器，各占半分。缺任一判决则整题待定。未发卷、认证失败和环境异常不按错误答案计分。
2. Max 请求的单题上限为 1,800 秒、65,536 输出 token、196,608 累计 token。闭卷无工具，受限 Agent 最多调用 6 次公开检查。只对最终正式提交计分。旧闭卷答卷与本轮客户端、执行时间有差异。
3. 六模型、双模式、27 题共有 324 个位置。主集定分 101/300，压力组定分 8/24。另有 203 个未发送、12 个已隔离。没有依据给缺测题估分。

解压 [4.0.1 公开包](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Public.zip)，或检出仓库的 v4.0.1 标签。[v4.0.0](https://github.com/tohnee/XinBench/releases/tag/v4.0.0) 保留补测前的固定快照。在根目录使用 Python 3.11+ 标准库即可离线核对文件、逐题账本和排行榜。核对不联网，不请求模型。

```sh
python3 -BS publication/verify4.py
python3 -BS publication/inventory4.py
python3 -BS XinBench4/recount.py
python3 -BS XinBench4/original/recount.py
```

在浏览器中打开 `output/XinBench-4.0/index.html` 可切换模式、查看两模型分歧、选择模型和检索 932 份原题的索引。GitHub 文件页只显示 HTML 源码。

> [!IMPORTANT]
> 公开包包含评测代码、部分开发参考构造、7 道可独立阅读的自编题、版本摘要和脱敏成绩。评测时只向模型提供单题及获准的公开反馈。第三方原题、受限原件、设备级记录、私有样本及划分规则、种子、私有阈值、原始答卷和认证信息不随 4.0 分发。重跑原始仿真和留出终验需要相应授权、工具和评测端材料。各来源沿用原条款，详见[许可与范围](XinBench4/NOTICE.md)。

## 历史版本

| 版本 | 内容 | 入口 |
|---|---|---|
| 3.0 | 16 道主榜题、6 道压力题。Astra Max 主榜闭卷 15/16，Agent 14/16 | [Release](https://github.com/tohnee/XinBench/releases/tag/v3.0.0) · [原版 README](https://github.com/tohnee/XinBench/blob/v3.0.0/README.md) · [报告](https://github.com/tohnee/XinBench/blob/v3.0.0/XinBench3/报告.md) |
| 2.0 | 36 道新增题与 13 份旧答卷复核 | [Release](https://github.com/tohnee/XinBench/releases/tag/v2.0.0) · [使用说明](https://github.com/tohnee/XinBench/blob/v2.0.0/XinBench2/README.md) |
| 1.0 | 72 道初始题与历史证据 | [历史报告](https://github.com/tohnee/XinBench/blob/f1e8884/XinBench/报告.md) · [来源说明](https://github.com/tohnee/XinBench/blob/f1e8884/XinBench/third_party/README.md) |

历版的题型、样本和执行条件不同，不合并计算跨版本通过率。
