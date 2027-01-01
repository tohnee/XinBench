# XinBench 5.0 公开工程指南

[实测结论](../output/XinBench-5.0/实测结论.md) · [题目目录](public_exam/catalog.csv) · [公开题面](public_exam/questions.jsonl) · [压力诊断](../output/XinBench-5.0/压力诊断.md) · [独立复核](../publication/verify5.py)

## 直接使用

在仓库或公开 ZIP 解压后的根目录运行。推荐 Python 3.12。核分程序只使用标准库，另行执行电路仿真需要 ngspice 47。

```sh
python3 -BS publication/verify5.py
python3 -BS XinBench5/public.py --verify
python3 -BS XinBench5/public.py --list
python3 -BS XinBench5/public.py --show D-SENSE
python3 -BS XinBench5/public.py --probe D-SENSE < candidate.json
```

`--probe` 从标准输入读取单份候选，输出公开反馈。35 题可重新生成并对照摘要，其中 34 题有独立公开检查。其余未配备公开检查的题返回未判定。单次分数、工具使用量与正式判定分开。进行盲测需由评测管理员隔离可见材料，受测端只挂载单题，不能将整份源码和成绩表放进作答环境。

## 内容与许可

| 任务 | 正式题数 | 公开题面 | 内容与边界 |
|---|---:|---:|---|
| 历版主集 | 41 | 21 | [3.0](https://github.com/tohnee/XinBench/tree/v3.0.0/XinBench3) 原公开的 16 题和 [4.0.1](https://github.com/tohnee/XinBench/blob/v4.0.1/XinBench4/public_exam/README.md) 控制器 5 题，沿用[原条件](https://github.com/tohnee/XinBench/blob/v4.0.1/XinBench4/NOTICE.md) |
| [新增历史原题](../output/XinBench-5.0/originals.csv) | 12 | 0 | 19 个上游判分位置、17 种判分框架摘要。原数据与判分环境按[各自条件](https://github.com/tohnee/XinBench/blob/v4.0.1/XinBench4/original/README.md)取得 |
| [控制器与物理验证](engineering/README.md) | 5 | 5 | LiteDRAM 修复、AXI 故障定位、OpenHBM 时序约束，仅附公开观测与检查器 |
| [器件及制造](manufacturing/README.md) | 6 | 6 | SKY130 原始扫描、UCI SECOM 的训练和公开反馈派生量，不附原件与终验 |
| [电路设计](circuits/README.md) | 10 | 10 | 9 题可用 ngspice 重放，P、H 工况参数本就列在题面。第 10 题只发布题面 |
| [DRAM、NAND、测试](silicon/memory/README.md) | 12 | 8 | 公开 BSD、CC BY 派生题及研究模型，电压与保持相关 4 题不含原始输入 |
| [HBM 封装](silicon/package/README.md) | 6 | 6 | HBM2 公开统计，逐项验证候选证书 |
| [晶圆决策](silicon/wafer/README.md) | 4 | 2 | 公开 BOSCH 刻蚀训练摘要，WM-811K 不分发 |
| [EDA 竞赛衍生](silicon/contest/README.md) | 4 | 0 | 原始套件与样例请按竞赛方条件获取 |

合计 100 题，58 份可读原输入，42 份只列索引与证据。每题是否包含原文见 `public_prompt` 列。分组冻结记录位于 [freeze](freeze/)，模型指令、预算和原始评分源码指纹按当时状态保留。公开检查器是移除专用终验材料后的适配版。协议源代码记录见 [protocol_source](protocol_source/README.md)。使用公开 ZIP 可以复算榜单及部分题目的工程验收，无法还原封闭评测所需的全套原件和留出。

- [电路压力诊断](diagnostic_pvt/README.md)和[晶圆诊断](diagnostic_wafer/README.md)复用终稿，不参加正式分。压力组合为事后增加的诊断条件，原题没有要求额外达标。
- [FAB-ION](pilot_ion/README.md) 未取得完整原件，已提供离线准入和合成测试。[HBM 补线与电测联排](pilot_join/README.md) 单独试验，未请求模型作答。两者均不在 100 题内。
- [华大九天 PyAether](https://www.empyrean.com.cn/solutions/index-129.html) 与[2025 研究生创“芯”大赛命题](https://edaoss.icisc.cn/file/cacheFile/2025/8/8/2d3806d9ad86447590733f5d4acae3a4.pdf) 为设计流程参考。未使用商业原题判分环境。
- 上游数据、代码与文档各自保留原有条件。DRAM-Bench 派生内容受 [LicenseRef-MITNC-1.0](engineering/licenses/DRAM-Bench.txt) 第 2 条限制。下载与再利用前请阅读相应条款。
