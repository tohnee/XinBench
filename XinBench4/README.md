# XinBench 4.0.1

> **评测组织说明。** 仓库包含开发用参考构造、判分程序和公开校准上限。被测模型只能接收单题的 prompt 和规定的公开反馈，不得挂载本包。

存储芯片控制器、工艺和实测数据工程评测。版本日期为 2026 年 12 月 31 日。该工作区独立于 [XinBench 3.0](https://github.com/tohnee/XinBench/releases/tag/v3.0.0)，保留历代冻结成绩。

[4.0.1 公开包](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Public.zip)　·　[题库盘点](../output/XinBench-4.0/题库盘点.md)　·　[实测看板](../output/XinBench-4.0/index.html)　·　[闭卷与 Agent 成绩](../output/XinBench-4.0/实测报告.md)　·　[新增工程题分析](../output/XinBench-4.0/新增工程题分析.md)　·　[原判分项](../output/XinBench-4.0/原判分项.md)　·　[逐题收据摘要](../output/XinBench-4.0/ledger.csv)

**本轮状态**　[GLM-5.4 Max](../output/XinBench-4.0/GLM实测.md) 双模式均已完成，主集闭卷 16/25，受限 Agent 19/25。Astra 主集的闭卷首轮有 24 题定分，得 21 分。计入历史缺卷补测的累计口径为 21/25。受限 Agent 得 19/25，其中一份终稿累计 439,112 token，按规则计零，[离线原判](../output/XinBench-4.0/overbudget_diagnostic.json)通过。六模型共 324 个位置，已定 109 个，未发送 203 个，隔离 12 个。覆盖不齐时不排六模型名次。详见[缺测核对](../output/XinBench-4.0/缺测核对.md)。

## 评测范围

| 层级 | 独立输入 | 验收与证据 |
|---|---:|---|
| [七个原版赛道](original/README.md) | 932 | 全量挂接 1,212 个可评位置。对照 7,272 行历史记录，按题面和公开输入归并 280 对。保留各版测试和防作弊检查 |
| [主集原题](original/selection.py) | 11 | 从上述目录按存储功能和工程类型精简，15 个判分位置，覆盖七个赛道。含 1 道早期版本收录的 SDRAM 控制器题 |
| [控制器与协议](extensions/control_data/README.md) | 6 | OpenHBM、LiteDRAM 历史修复与扩展合同、DDR5/HBM3/HBM4 三路时序验证、DreamRAM 设计空间 |
| [物理设计](extensions/physical_data/README.md) | 2 | Rule2DRC 原始 GDS 与 KLayout 阈值检查，PlaceReasoner-Bench 真实 LEF/DEF 宏布局与派生地址路径的 OpenSTA 验收 |
| [硅片、系统和制造实测](extensions/empirical_data/README.md) | 6 | CMU-SAFARI 三套 DRAM 实测、BSC Mess 曲线、BOSCH ZFM 刻蚀与 SmartMem 现场数据。按模块、厂商、配置或批次留出 |
| [追加压力组](extensions/stress_data/README.md) | 2 | 跨 DDR5/HBM4 调度与四栈热约束容错优化。观察到前 8 道工程题两种模式都通过后追加，单独冻结和出分 |

**主集共 25 题。** 原题 11 + 工程题 14。全量原题目录与主集存在包含关系。与过去 130 道题面比对，全量原题目录重叠 9 份，净增 923 份。全量目录中 123 道独立文本指标、280 个依赖商业仿真的位置和 4 个对照超时位置不属于七行二元评分范围。ChipBench 与 RTLLM 对应本次冻结的 ChipAgents Verified 数据和原测试程序。工程题及追加压力题由 XinBench 自定合同，不能作为各上游项目官方榜单成绩。

[纯题面清单](exam_manifest.json)提供题面文件摘要。生成后的 `private-xinbench/v4/exam/` 在本机包含主卷 main25.jsonl、压力组 stress2.jsonl 和七套原题 archive932.jsonl，合并后有 948 份不同题面。每行只有题号、赛道和题面。工程任务与压力组分别独立于全量原题。题面含上游原文，仅供按各自使用条件本地运行。公开版仅提供清单和适配代码。可独立阅读的七道自编工程题见[公开样例](public_exam/README.md)。

## 公开材料与复现范围

[六模型双榜](../output/XinBench-4.0/排行榜.md) · [来源及许可](NOTICE.md) · [公开包校验程序](../publication/verify4.py)

本轮五个冻结适配器和评分证据按原字节保存。历史审计记录对应实测时的本地评测方版本。公开版对收据只保留核分字段，移除服务会话、账户窗口与运行配置。实测数据模块需要外置分组规则和题面说明，物理设计元数据从许可允许的原件本地生成。授权评测端在独立副本准备这些材料后，才能重跑 EDA 和留出验收。原始答卷、原题附件、受限数据、私有种子及留出集均未随包分发。不得把离线核分解释为重新调用模型或重新执行了私有终验。

## 冻结和判分

- 每个模型、题面摘要、模式只保留一条正式计分记录。GLM 闭卷的历史认证拒绝和旧协议题处理见[本轮说明](../output/XinBench-4.0/缺测核对.md)。共享输入的不同判分版本每版各占半分。任一版缺判则整题未定。完整分母才能公布该组百分比。分组内计分使用各独立输入得分的算术平均。分母不足时展示得分和已定分数。
- [五份冻结合同](freeze)记录题面指纹、判分入口摘要、工具权限和预算。各组在派发新题前冻结，旧原判答卷按原协议保留。对照选择基于题型覆盖，历史成绩可见，不能视为完全盲选。已有原题与新题的调用客户端和取样时间不同。
- Max 请求上限为单题 1,800 秒、65,536 输出 token、196,608 累计 token。客户端检查包括缓存输入和工具往返。服务商内部推理量、实际费用和确切模型快照不保证一致。Astra 使用独立临时线程，关闭联网、文件、命令、MCP 工具和模型回退，校验模型与档位。部分客户端只能在返回后检查 token 上限。
- 闭卷不提供工具。受限 Agent 只使用 test_candidate，最多 6 次公开检查。原题反馈范围为公开文件片段和工具诊断，新题使用公开模拟器或校准集。评测方独立终验最后一次提交。记录每次试验并统计未调用工具的终稿。Kimi 预留外置 JSON 试验接口，协议有别于原生工具，须另标。
- [收据](../output/XinBench-4.0/evidence.json)保留状态、模式、题面、请求、响应、版本判定和终验摘要。原始候选、私有种子、厂商数据、阈值和未脱敏收据留在本机受控目录。未收据、超时、认证错误、未定环境问题均保留票据，禁止自动重发。申请目录和独占票据在网络请求前创建。工具往返属于同一题的交互预算。客户端不自行重试 HTTP 或跳转。
- 旧版 R1、R2、历史缺卷补测与本轮单次答卷分列。Astra 闭卷 1 道缺卷已有独立补测，保留首轮空位，另给累计值。Kimi 旧 R2 的 5 份答卷通过本地复验后仍在历史诊断栏。其余未确认的请求保持隔离。原始记录未改写。

## 复核与使用

所有命令从工作区根目录执行。4.0 公开包中包含代码、原判清单、冻结合同、去敏记录、分数与离线看板。只用 Python 3.11+ 标准库即可核对计分和覆盖。

```bash
python3 XinBench4/recount.py
python3 XinBench4/original/recount.py
```

真实仿真和留出集复判需要对应本机原件。目录按同级的 XinBench4、dram-bench、private-xinbench/v4、private-dram 与 output 组织。依赖版本见[实测环境](../output/XinBench-4.0/checks.json)。具体原件的版本、文件摘要、下载或本地重建说明见上表链接。离线重放使用已有授权的原件、已装工具和受控目录，不需要 Xcelium。仅复制公开包到空机器可以复算榜单，无法恢复私有留出原件。不要将判分目录或开发参考暴露给候选模型。

```bash
dram-bench/.venv/bin/python -B XinBench4/validate.py
dram-bench/.venv/bin/python -B XinBench4/diagnostics.py
dram-bench/.venv/bin/python -B XinBench4/overbudget.py
dram-bench/.venv/bin/python -B XinBench4/report.py
dram-bench/.venv/bin/python -B XinBench4/study.py
dram-bench/.venv/bin/python -B XinBench4/position_report.py
dram-bench/.venv/bin/python -B XinBench4/viewer.py
```

以下命令供备齐本地依赖的评测方检查未领取任务。仅程序显式传入 --dispatch 才会调用模型。模型使用各自的官方入口。仅在评测端通过受控环境配置认证信息。不要把凭据写入仓库、命令参数、报告或聊天。重启前须保留完整历史票据、私有目录和锁。公开包默认不具备重新发卷所需的历史证据。

```bash
dram-bench/.venv/bin/python -B XinBench4/run.py astra physical control empirical original stress
dram-bench/.venv/bin/python -B XinBench4/run.py glm54 physical control empirical original stress
```

## 使用边界

[来源与使用说明](NOTICE.md)列出外部许可。SmartMem 仅用于非商业研究，本机样本的 21,885 个完整成员已逐份复算。未收录原始遥测、芯片 ID 或企业工单。保持外推、刻蚀恢复和登记告警预测分别使用自己的研究量纲。不能推断量产良率、客户流出率或商业 PDK 签核。原题部分存在上游测试覆盖局限，例如原 SDRAM 测试可能放过自动刷新缺失，FIFO 的题面与可修改路径不完全一致。详见[原题说明](original/README.md)和[版图勘误](extensions/physical_data/README.md)。
