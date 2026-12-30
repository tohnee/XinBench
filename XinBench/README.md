# XinBench 1.0　存储芯片研发、制造与运营评测

公开归档版，2026-12-30。当前模型为 GPT-6.3 Astra，推理档 max，已完成一次派发。直接打开 [离线看板](index.html) 或 [评测报告](报告.md)。本目录保留首轮原始成绩。后续复判见 [XinBench 2.0](https://github.com/tohnee/XinBench/tree/main/XinBench2)。

本次公开版保留原评测输入、工单、模型答案、评分代码与判分证据，运行日志中的本机路径已脱敏，关联摘要已更新。上游许可及出处见 [third_party](third_party/README.md)。完整后仿需要 5 个外部文件，在确认上游使用条件后执行 `python3 -B layout/restore.py --fetch` 恢复 42 份对应的支持文件并逐项核对 SHA-256。文件清单见 [external.json](layout/external.json)。离线核分不需要这些依赖。

**完整性说明**　72 道均有请求票据和回执，71 份有完整答卷。一道工程题因客户端错误缺可判分正文。19 道原题全部生成，3 道得到原版二元判决，3 道通过本地物理和电气验证并有独立质量分，另外 13 道保留未决。没有可靠依据给出 72 题总通过率。6 道追加挑战独立列示。没有企业实测、指定国家数据中心原件上的测试或模型参加 JWAC 原赛的名次。

## 阅读入口

|入口|内容|
|---|---|
|[评分规程](PROTOCOL.md)|判定、预算、盲化、异常及分母处理|
|[逐题表](results/scores.csv) · [结构化汇总](results/summary.json) · [全部判决](results/verdicts.json)|布尔值仅表示严格二元判决，空值配原因，版图质量单列在 separate_native_layout|
|[三份版图一览](results/layouts.png) · [本地后仿](layout/README.md)|GDSII、提取、量测及连续质量分。物理子目录的 validation.json 是电气前的检查点，后续以 layout/post 下的 summary.json 为准|
|[原题](original/README.md) · [19 题清单](original/coverage.csv) · [CVDP 独立复跑](portable/README.md)|对照、工具依赖和诊断|
|[器件](device/README.md) · [晶圆厂](fab/README.md) · [PHM](phm/README.md)|每组的固定源、选样、变换、边界与生成器|
|[JWAC 人类成绩](original/jwac/human.csv) · [DRAMBench 参考控制](original/dram/comparison.json)|历史基线和原始实现核验，均不计入模型分数|
|[原件导入](ingest/README.md) · [企业评测](enterprise/README.md)|授权数据可用时的离线检查、匿名关联、切分与计分。企业夹具只作自测|

## 快速复算

解压后在 XinBench 目录运行。标准库路径使用 Python 3.11 或 3.12，复算不访问模型。检查发布包前请保持原始文件不变。

```sh
python3 -B release.py --verify
python3 -B recount.py --check
python3 -B -m unittest discover -s tests -v
python3 -B challenge/independent.py
python3 -B upstream/bundle.py
python3 -IBS portable/replay.py --lexical
```

在 Apple Silicon macOS 和 CPython 3.12 下，另可原样加载离线依赖，复算原版 QA 与 ICLayout 评分。其他平台的 layout_score.py 需要正常环境可导入 zstandard 0.25.0，此时不要加 -S。

```sh
python3.12 -IBS portable/selftest.py
python3.12 -IBS upstream/layout_score.py
```

recount.py 从 72 张票据逐项核验参数、先冻结再请求的时间顺序、题面和答卷摘要、标准判分记录以及版图量测关联。工程和挑战题逐一重判。原题检查封存的判决和来源。upstream/layout_score.py 直接从 inputs.zip 读取锁定的原计划和评分程序，使用三组原测量逐项重算，无需 EDA 运行时。重新做波形仿真、仿真器编译及物理检查的工具链另见各目录说明。在副本中执行 `python3 -B publish.py` 可重新生成报告、SVG、离线看板和分数表，截图预览和界面检查可用 Playwright 运行 site/preview.py 与 tests/ui.py。重建后如有文件变化，保留原发布包作对照。

## 独立测其他系统

仅把 public 下相应 JSONL 文件提供给被测方。每行是 id 和 prompt，唯一输入为 prompt。公开分发须另行核查原题授权。将新模型的每道原文答卷存入一个 JSON 对象，键为题号，值为完整输出字符串，例如 `{"CORE-TIM-01":"[0,1]"}`，示例为错误答案。空缺题或字符串格式错误固定记错，未知题号拒收。完整提交和既有首轮回执分开保存。

```sh
python3 -B exam.py score engineering /path/to/answers.json
python3 -B exam.py score challenge /path/to/hard-answers.json
```

原题使用原判分工具。保留的 19 道题面在 public/original.jsonl。ICLayout 三题传输约定附上原设计规则和几何编码；任务工程目标未改。题面比对以实际冻结后的 data/00-layout 为准。不要执行任何模型提供的任意命令。重新运行原题 EDA 判分需隔离环境、对应工具与许可。仅用此包可以复算本轮表格和连续分，不能凭 ZIP 就获得商业模拟器、完整厂商数据或官方赛场。新题生成和硬件验证不是快速复算的前置条件。

## 制题与版本

- 每个 data 子目录存 questions.json、key.json 和 lock.json。key 包含答案，绝不能作为模型输入。prepare.py 对已有卷执行一致性检查，拒绝原位换题。每份 answer_sha256 对应 UTF-8 原文，没有尾部修正。标准摘要以 engine/common.py 的紧凑排序 JSON 计算，发布清单则按文件原始字节计算。锁和哈希用于对照漂移，无第三方时间戳担保。
- engine/dispatch.py 和 guarded.py 是此次调用入口。原 results 有独占 ticket，即使两个队列争取同题，后者也会在启动服务调用之前被拒。出现 FileExistsError 代表票据保护生效。不要清理已发票据。网络元数据异常可以复查订阅，未决答卷不能直接重发。评测者若需要不同模型，用 exam.py 和单独目录，另存调用参数和用量。不要以新调用覆盖该版本。
- core/build.py 从固定归档启动 DRAMpyML，独立约束计算与逐命令边界核对，对应 6 道时序题。另有 2 道 JWAC 历史指标改编和 2 道穷举调度。core/DRAMBench.tar.gz 含原 Apache-2.0 许可；原环境使用 rustworkx 0.17.1、SymPy 1.14.0 等，重建依赖见归档。挑战真值由 challenge/build.py 生成，HBM 输入复用 device 固定的 ground_truth_random 源。独立复核脚本从题面整数表重建，不读取最优解作求解输入。
- upstream/inputs.zip 收录 8 个 SiliconBench 任务的 1,105 个锁定文件、ICLayout 三个案例、原评分程序归档、流程资源声明及上游清单。portable 包含 8 个 CVDP 原始记录和原判分依赖。原模型回答不在上游输入档案里。部分原始数据文件由来源许可证与下载条件限制，外部数据通过引用和哈希定位；参与判分的小表已冻结。完整的 EDA 和源文件控制复跑依赖相邻 dram-bench、系统工具、受控临时目录及对应平台。原始上游测试和厂商文件不统一改授许可。
- 所有模型调用均在本轮进行。旧题 ID 和已锁定人类题面用于对照，历史模型答案、人工控制样本和模拟夹具未作为本次得分。各阶段获取、控制、调用和验收按资源情况有并行重叠。最终审计以每题 lock 与 receipt 的时间和内容为准。

## 缺口

四套未取得文件在 [ingest/status.json](ingest/status.json) 中逐项列示。[QCFlash](https://zenodo.org/records/21517028) 是另一个 96 层 QLC 实测数据候选。此次获取归档返回 HTTP 403，未用它替代指定 3D NAND 电学数据。指定原件必需实物与授权。无任何真实工单、客户样本或生产库凭据纳入本包。公共测试最佳实践是保留下一批数据作盲测，不把本卷训练后的重跑当成泛化成绩。
