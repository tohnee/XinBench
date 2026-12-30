# 来源、保留条款与运行范围

本目录是 XinBench 4.0 的公开评测代码、版本指纹与统计结果。对上游原件采用版本化引用和摘要验证。没有为所有组件指定一种统一许可。商业模拟器并非本批任务的依赖，模型订阅、API、数据许可及授权原件仍为独立事项。

| 来源 | 处理 |
|---|---|
| [七个原判来源](original/README.md) | 保留数据集与验证器版本、逐位置摘要和判定，不打包上游题库、工程仓库、参考设计或容器。验证依赖已配好的本地工作树 |
| [控制器及仿真](extensions/control_data/README.md) | OpenHBM、LiteDRAM、Ramulator 2、DreamRAM 见 [许可与 NOTICE](extensions/control_data/licenses)。按固定上游版本读取，模型仅获得规定的任务材料 |
| [DRAM-Bench](extensions/control_data/licenses/DRAM-Bench.txt) | 在同级目录调用受控的原判和差分程序。保留 LicenseRef-MITNC-1.0 全文及相应派生条款，尤其第 2 条。不能把整体工作包重标为 MIT。独立第三方自用评测与向他方授予数据使用权是不同事项 |
| [物理设计](extensions/physical_data/README.md) | 只保存任务约束和所需摘要。Rule2DRC 数据卡与代码许可分别适用，PlaceReasoner、Nangate45、OpenSTA、KLayout 及源设计各自保留条款 |
| [实测数据](extensions/empirical_data/README.md) | 保留 Latency BSD-3 以及 BOSCH ZFM 的署名和加工说明。未确认再分发权的测量仅用本地引用。SmartMem 按 CC BY-NC 4.0 用于非商业研究，本包无原始记录及样本特征 |
| XinBench 既往版本 | 复用本机已有的 3.0 临时会话实现。过去版本的题目和评分保持不变 |

评测方代码包含开发检查及部分参考构造。参加考试的模型仅接收 tasks() 返回的单题 prompt 和允许的公开反馈。持有评测包的人员可复核评分和设计，正式测试需管控答题端的信息边界。
