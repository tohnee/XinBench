# XinBench 5.0

**半导体与存储芯片工程评测** · DRAM / HBM / SRAM / 3D NAND / SSD

[5.0 Release](https://github.com/tohnee/XinBench/releases/tag/v5.0.0) · [下载公开工程包](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Public.zip) · [交互式排行榜](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Dashboard.html) · [在线阅读实测报告](output/XinBench-5.0/实测结论.md) · [压力诊断](output/XinBench-5.0/压力诊断.md) · [公开阅题册](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Questions58.html)

XinBench 5.0 以工程交付验收模型能力。主集覆盖控制器修复、器件建模、晶圆决策、封装电测、量产测试与电路设计。**100 道主集题，399/400 个位置有正式判决，58 道题面可直接下载。** 交互式 HTML 下载后可在浏览器离线打开。

## 两模型榜单

2026-12-31 至 2027-01-01，北京时间。每题每模式最多 1 分。闭卷不开放工具，受限 Agent 最多可运行 6 次公开测试。表中分母为正式定分题数。

| 模型 | 闭卷 | 受限 Agent | 同题净变化 | 新编 47 题闭卷 | 新编 47 题 Agent |
|---|---:|---:|---:|---:|---:|
| [GPT-6.3 Astra Max](output/XinBench-5.0/Astra63-Max.csv) | **91/99** | **85.5/100** | −5.5 | 45/47 | 44/47 |
| [GLM-5.4 Max](output/XinBench-5.0/GLM54-Max.csv) | 64.5/100 | 73/100 | +8.5 | 30/47 | 33/47 |

在两模型共同定分的闭卷 99 题上，Astra 91 分，GLM 64.5 分。Agent 100 题差距为 12.5 分。Astra 的 7 次同题退步中有 5 次涉及 Agent 超预算。GLM 的 17 次同题改善中有 8 次由闭卷未交付有效终稿变为 Agent 通过。工具可用性与预算内交付共同影响得分。

- 复用 151 个已有判决，新增实测 248 个。Astra 闭卷 `OR-42548040490b` 缺首次答卷，未重发。历史补测为 0，保留在 `supplement` 列，计入补测时为 91/100。
- 历史答卷保留对应系统指令与原判。GLM 请求设为 Max，接口确认模型名，未回显推理强度。未使用其他模型代答。调用记录不能直接换算为费用。
- [逐题四列对照](output/XinBench-5.0/paired.csv) · [完整台账](output/XinBench-5.0/ledger.csv) · [模式分析](output/XinBench-5.0/模式分析.md) · [用量审计](output/XinBench-5.0/用量审计.md) · [同题统计](output/XinBench-5.0/matched.csv)

## 主集构成

| 题组 | 题数 | Astra 闭卷 | Astra Agent | GLM 闭卷 | GLM Agent |
|---|---:|---:|---:|---:|---:|
| 4.0.1 锚题 | 25 | 21/24 | 19 | 16 | 19 |
| 3.0 锚题 | 16 | 15 | 14 | 12 | 14 |
| 新增历史原题 | 12 | 10 | 8.5 | 6.5 | 7 |
| 控制器与时序诊断 | 5 | 5 | 5 | 2 | 2 |
| 器件与制造 | 6 | 5 | 5 | 3 | 1 |
| 电路设计 | 10 | 9 | 9 | 8 | 10 |
| DRAM、NAND、SSD 与测试 | 12 | 12 | 12 | 10 | 9 |
| HBM 封装与电测 | 6 | 6 | 6 | 3 | 4 |
| 晶圆决策 | 4 | 4 | 3 | 1 | 3 |
| EDA 竞赛衍生 | 4 | 4 | 4 | 3 | 4 |

41 道锚题、12 道新增历史原题、47 道新编题按题面去重。12 道原题对应 [19 个上游判分位置](output/XinBench-5.0/originals.csv)，同输入在各判分版本间均分权重。新编题中 23 道四项全过，24 道有分差，其中 10 道在四组均正常交卷时仍有分差。只有两款模型，不能据此推断稳定的行业排名。

## 压力诊断

复用九道电路尺寸设计题的 36 份终稿，累计重放 **2,580 个工况实例**。逐题要求此前所有工况继续满足约束。扩展工况在正式评测开始后设计，结果不回写主榜。

| 模型与模式 | 原规格 | 再加 520 个范围内组合 | 再加 62 个单因素越界点 |
|---|---:|---:|---:|
| Astra 闭卷 | 8/9 | 5/9 | 4/9 |
| Astra Agent | 8/9 | 5/9 | 4/9 |
| GLM 闭卷 | 7/9 | 4/9 | 3/9 |
| GLM Agent | 9/9 | 5/9 | 4/9 |

晶圆风险诊断覆盖 13/16 份答卷。未交付的 3 份不估算生产风险。封装、CP/FT 和电路题包含研究模型，不能外推企业量产良率。电路闭环使用 ngspice，PyAether 与国内 EDA 竞赛用于流程参考。四道 ISPD 衍生题中仅 2008 子问题调用原版评测器。未执行商业签核。

[压力诊断全文](output/XinBench-5.0/压力诊断.md) · [工况明细](output/XinBench-5.0/stress-pvt.csv) · [晶圆连续指标](output/XinBench-5.0/stress-wafer.csv) · [原卷超预算复核](output/XinBench-5.0/overtime.csv)

## 离线使用

下载并解压公开工程包，或检出 v5.0.0。以下命令在根目录执行，使用 Python 3.12 标准库，无需模型凭据。

```sh
python3 -BS publication/verify5.py
python3 -BS XinBench5/public.py --list
python3 -BS XinBench5/public.py --show DEV-IV
```

[工程指南与许可](XinBench5/README.md) · [100 题目录](XinBench5/public_exam/catalog.csv) · [58 道公开输入](XinBench5/public_exam/questions.jsonl) · [独立核分包](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Results.zip) · [发布核验](https://github.com/tohnee/XinBench/blob/v5.0.0/PUBLICATION.md)

公开版完整保留 100 题目录、合同摘要、评分证据及可分发的软件和输入。其余 42 道只提供目录、方法与指纹。完整私有试卷、受限原始数据、留出集、原始请求及答卷、密钥都不在发布范围内。各来源许可分别适用，DRAM-Bench 派生部分保留[原许可及第 2 条限制](XinBench5/engineering/licenses/DRAM-Bench.txt)。

## 历史版本

[4.0.1 六模型双榜](https://github.com/tohnee/XinBench/blob/v4.0.1/README.md) · [4.0.0](https://github.com/tohnee/XinBench/releases/tag/v4.0.0) · [3.0.0](https://github.com/tohnee/XinBench/releases/tag/v3.0.0) · [2.0.0](https://github.com/tohnee/XinBench/releases/tag/v2.0.0)。早期结果保留原评测分母和版本时间，未混入未测模型的 5.0 分数。
