# XinBench

**存储芯片研发、制造与可靠性评测** · DRAM / HBM / SRAM / 3D NAND / SSD

XinBench 用工程题、实测数据、图像量测和设计决策评估大模型。仓库保留 108 个题位、可执行判分器、逐题模型输出和原题复核证据。1.0 有 72 个题位，2.0 新增 36 道。不同版本、原题判据与扩时验证分开计分。

[下载公开版与独立试卷](https://github.com/tohnee/XinBench/releases/tag/v2.0.0) · [研究报告](XinBench2/报告.md) · [108 题台账](XinBench2/results/all108.csv) · [评测协议](XinBench2/PROTOCOL.md) · [数据来源](XinBench2/sources/README.md)

> **参加评测时只发 [Exam36 试卷](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-2.0-Exam36.zip)。** 本仓库及完整版含参考答案、判分规则和模型输出。试卷包只有题面、说明和 10 张输入图片。公开后可能存在训练集污染，另行盲测时需设计独立留出。

## 2.0 实测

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

## 在本地查看与核分

克隆后用浏览器打开 `XinBench2/index.html` 即可查看、筛选及展开每份答卷。也可下载 [2.0 公开包](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-2.0-Public.zip) 解压，内含 1.0 公开归档。以下命令在 Python 3.11 下验证，均不发起模型请求。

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

- 公开版将仿真日志中的本机用户路径替换为通用路径，重新计算关联的记录与归档摘要。原题面、冻结判分引擎、108 份票据和回执保留原字节。发布版哈希与本地研究包不同。见 [发布核对记录](PUBLICATION.md)。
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
