# XinBench 4.0 实测数据赛道

本模块包含六道基于原始测量或官方整理曲线的**新策略题**。题目、损失和通过线由 XinBench 制定。每道题提交一个全局策略，在同一批对象内逐项复验。测量点数只描述证据规模，不计作独立题数。

[题目标识与冻结摘要](../../freeze/empirical.json) · [判分实现](../empirical.py) · [来源及分区指纹](manifest.json) · [校准上限与承诺](cards.json) · [自测摘要](audit.json)

## 输入和留出

| 题号 | 完整原件规模 | 校准 / 终验计量单元 | 决策 |
|---|---:|---:|---|
| EMP-LAT | 11,970 行 | 503 / 374 个有误码的完整扫描组合 | 双轴各减半图样，惩罚峰值漏估 |
| EMP-VOLT | 28,657 行 | 2,104 / 1,008 个 bank 匹配组 | 跨电压的位错估计及单侧尾部风险 |
| EMP-VTS | 304,024 行 | 23 / 43 个完整时间窗口 | 从前三个等待时间外推下一档保持位错 |
| EMP-MESS | 57,860 个测量点 | 42,273 / 9,268 个段内点 | 三个锚点恢复整条带宽–延迟曲线 |
| EMP-ETCH | 7,832 点、88 片 | 1,280 / 1,840 个未见位置 | 每片 9 点恢复其余 80 点，兼顾平均和尾部误差 |
| EMP-FIELD | A 类日志 21,885 个完整成员 | 4,868 / 7,175 个有决策资格的对象 | 在日累计 1% 和 5% 复检容量下压低登记告警误放比例 |

**主要限制。** 每套数据只形成一道策略题。单片多位置、同模块多窗口、同系统多曲线均有组内相关性。商用器件代际、部分测试条件和跨数据集样品身份无法统一。VTS 只读保持实验中的计数，排除没有完整测量记录的窗口，Temp 使用原表标记。BOSCH 实验没有给出 DRAM 量产良率标签。SmartMem 取压缩档案中固定区间内的完整对象，受文件大小和抽样窗口影响，未登记告警仍可能有观测截尾。只预测后续登记，不能据此声称预测器件首次物理失效、通过生产签核或达到生产误放指标。

## 计分与隔离

- 各题只接收严格 JSON 的有限数值向量。重复键、非有限数、布尔值、越界参数或多余字段均拒绝。判分器没有动态执行答卷的入口。
- 开发参考策略及两阶段容差根据校准数据定稿，先固定 [策略指纹](cards.json)，再由 [freeze.py](freeze.py) 在留出数据上计算参考损失并冻结上限。参考策略只用作可达性和评分控制，不是模型成绩或理论最优解。
- 公开调用只加载校准分区，返回汇总损失。正式提交需同时满足题面所有校准上限，并逐项满足留出上限。后者是同一留出样本上开发参考策略对应损失乘以题面约定倍率。终验仅反馈接受或拒绝。有效策略若缺本地终验材料，判分为 `null`。
- 闭卷与受限 Agent 使用相同题面和终验规则。前者只能根据题面给出的汇总统计与约束设计策略，后者可在统一预算内利用校准反馈。受限反馈不含 ID、个体特征、逐项标签或留出指标。
- 隔离适用于模型运行时。上游部分研究数据和抽样方法公开，存在训练集污染可能。复测应使用受控执行环境，不能把本地数据树、参考策略及阈值文件作为工具资源开放给参评模型。

## 公开复核与评测方复验

公开版提供 6 道策略题的计分公式、参数约束、校准上限、分区摘要和汇总结果。只核对榜单请在仓库根目录运行 `python3 -B XinBench4/recount.py`。原题所含分组说明、测量统计和标识信息保留在评测端。各题使用厂商、模块、系统配置、批次或设备分组，计量单元数量不等于独立设备数。

[历史审计](audit.json) 封存运行时摘要。[公开副本校验表](public_pins.json) 列出替换分组参数读取方式后的文件摘要。五个评分适配器与冻结快照逐字节一致。公开版不提供原轮私有材料。刻蚀预处理显式按 Python 3.11 的先后顺序累加浮点数，以在 Python 3.12 下复现原始分区字节。

在独立副本中，授权评测方需准备对应版本的 dram-bench 原件及本地私有目录，默认路径为同级 private-xinbench/v4/empirical。build.py 从该目录读取 split_plan.json 的分组映射，生成分区及本地来源清单。freeze.py 读取 spec.json 与 reference.json，校验并生成题面和阈值。verify_local.py --full 校验原始文件和特征。不同分组、开发方案、输入或阈值均须另立版本，不能回填本榜。

**全量复验**　64 个来源文件、12 个分区和 SmartMem 原始 112 个 16 MiB 片段均通过 SHA-256 核验。先抽取 24 份核对，再执行 `verify_local.py --full` 对 21,885 份完整成员逐份解压、CRC 校验和特征重算，全部匹配。这里的全量仅指纳入当前样本的成员，未覆盖上游整个数据集。[核验收据](full-replay.json)

## 数据归属和许可

| 来源 | 固定版本与使用边界 |
|---|---|
| [CMU-SAFARI DRAM Latency Variation](https://github.com/CMU-SAFARI/DRAM-Latency-Variation-Study/tree/1eabc9b13501cd046364b6600d23a1b52d6be250) | Chang 等，SIGMETRICS 2016。保留 [BSD-3-Clause 许可](LICENSE-latency)。 |
| [CMU-SAFARI DRAM Voltage Study](https://github.com/CMU-SAFARI/DRAM-Voltage-Study/tree/b2089c3c7c2aac1d0936b4cfc572a675f5fd73f4) | Chang 等，SIGMETRICS 2017。仅读取 retention_time_profile.csv。固定版本未确认数据转授权，不分发原件。 |
| [CMU-SAFARI ReadDisturbanceVTS25](https://github.com/CMU-SAFARI/ReadDisturbanceVTS25/tree/5d734309457cc8a4ea3b1ec36b93932925548bac) | 仅使用 11 个 retention CSV。上游 README 对代码声明 MIT，未据此假定数据许可。 |
| [BSC Mess-Results](https://github.com/bsc-mem/Mess-Results/tree/7542a00cbe8216a07a2615dc42050650f0aa4044) | 读取 38 个配置的 processed/memory_curves.csv。未确认数据转授权，按本地适配处理。 |
| [BOSCH Plasma-Etching，ZFM](https://doi.org/10.5281/zenodo.17122442) | Sayyed、Seifert、Zieger、Schwarzenberg、Deshmukh、Haase 与 Langer，2025-09-15。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。使用 89 点表，自行拆批、选择可见坐标、计算残差模板。 |
| [Smartmem Dataset](https://doi.org/10.5281/zenodo.15516113) | Huawei Technologies (China)，Zhou、Xie 等。[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)。仅非商业研究。由首日历史生成特征，分组和告警标签只留在本地。 |

本目录不分发原始测量、SmartMem 档案、特征缓存、服务单、样本 ID、私有分区、参考权重和终验阈值。上述数据的许可分别适用。若用途不符合某个来源的条件，应将相关任务单列不可用，不能以模拟样本替代。

**SmartMem 本地准备。** 已有 v18 缓存时不需要联网。若从头重建且符合来源使用条件，在独立的 dram-bench 工作副本里通过 `PYTHONPATH=tools python3 -m v6.field fetch` 准备索引，再用 `PYTHONPATH=tools python3 -m v18.source fetch` 和 `PYTHONPATH=tools python3 -m v18.source extract` 生成 A 类历史。首次提取依赖 v6 的 ZIP 索引。XinBench 复验时会在私有临时目录重建稀疏索引，不会写回原项目。
