# XinBench 原题接入和人类对照

版本以 `source-lock.json` 为准。目录中的题面与上下文仅供本地评测，未将第三方数据改作可再发布的公共题库。原始问题、参考解、测试、PDK、可执行程序均保留各自许可。

## 19 道原题

[题号和上游地址](../../output/Memory-Landscape-20261229/tasks.csv) 与 [派发记录](dispatch.jsonl) 使用同一顺序。以每行的 `prompt` 作为考生输入，`format` 已包括在其中。其余字段用于审计，不能把 controls、参考解或测试目录提供给模型。单轮文本适配与上游完整交互环境分开报告。每次重新导出时校验题面、文件与已有对照的哈希，交卷和重判分离。

| 题组 | 交付和判分 | 解释范围 |
|---|---|---|
| [CVDP v1.1.0](https://huggingface.co/datasets/nvidia/cvdp-benchmark-dataset/tree/5b807d945f6a99aa645f7e43a64a2115e281b4bf) 两道理解 | 原输入与上下文，原样答复。调用 [Repository.sbj](https://github.com/NVlabs/cvdp_benchmark/blob/b78edfa428e055dfd9795bb81e8e53792f603588/src/repository.py) 与该版 subjective.py，BLEU-2 和 ROUGE-2 均须严格大于 0.40 | score 是双阈值指示量，保留两项原始值。0021 参考自比 ROUGE-2 约为 0.864865，原算法分子去重、分母保留重复。仅反映词面匹配 |
| CVDP SDRAM 控制器 | 单一完整 rtl/sdram_controller.sv。NVIDIA Harbor 原转换器、验证脚本、命令回执和 reward 判分，执行空文件、错模块对照 | 原数据的 output.context 对应文件为空，缺公开金标实现。两项负对照有效也不能证明可达满分 |
| CVDP 五道商业题 | 三道单文件补全，两道 Agent 题提交相对路径到完整文件正文的 JSON。题面与合法上下文取自原始 split | 本机欠缺 Xcelium 商业仿真环境。只登记交付可用性，不能把缺判分记为拒绝或通过。Agent 题没有将隐藏 patch 路径暴露给模型 |
| [ICLayout-Bench](https://huggingface.co/datasets/lizhangmai/ICLayout-Bench/tree/f4eaa1dbae749edfa234721822cfa184ec029f78/tasks/freepdk45/OpenRAM) 三道 | 各有原 problem.md、SPICE 网表和材料。本机按 [交卷规范](../layout/README.md) 将 JSON 图形转为 GDSII，使用 KLayout、Magic、ngspice 执行检查与后仿 | 三题 DRC、LVS、寄生提取和标称后仿均通过，按原函数计连续分。未运行官方交互流程，单列本机成绩 |
| [SiliconBench](https://github.com/hkust-zhiyao/SiliconBench/tree/00013f96c553e33902b1dfb569c1933facf8bf05) 八道 | 保持 instruction.md 原文。只从环境公开区选取全文或原文片段，每题序列化上限 98,000 字节。交完整文件或有唯一旧文本的顺序替换 JSON。原 tests/test.sh 作用于完整工程，核对全部种子 | 参考解需通过，初始工程需有明确拒绝。超时、环境失败、参考被拒均不判模型错。本地 macOS 仿真链与官方整套 Linux 镜像有差异。2001、9014 另以原版本 Linux OpenROAD 检查物理阶段 |

[逐题对照与阻塞原因](coverage.csv) 中的可判和 `ready` 仅表示当前可由 `grade.py` 独立判分，不表示模型完成或通过。三道版图题走独立的本机交卷与原函数评分路径，`ready=false` 指官方交互流程未运行。其余题的结果动态更新以 `controls/<id>.json` 的 ok 和 blocker 为准，`bridge.py` 同步派发清单。评分器在没有通过本轮控制时返回空判决。无效格式与环境异常单列。对照正文仅留摘要或简短尾日志。未读取以往模型分数替代本次评测。

### FreePDK45 本机回放

[工艺配置](../layout/pdk.toml) 与 [本机脚本](../layout/post.py) 记录独立的执行环境。三份版图的文件、几何、DRC、LVS、PEX 和后仿均通过，源网表的标称仿真与冻结基线一致。原评分函数 `score_layout` 单题满分 100，本机等权均分 **77.851452**。未使用官方交互式工作区，不能把该均值并入二元通过率或视作公开榜单成绩。各题原始材料地址见 [coverage.csv](coverage.csv)，离线检查入口见 [audit_post.py](../layout/audit_post.py)。

| 任务 | 原函数得分 | 证据 |
|---|---:|---|
| 六管存储单元 | 93.710186 | [cell_6t](../layout/post/cell_6t/summary.json) |
| 灵敏放大器 | 56.528295 | [sense_amp](../layout/post/sense_amp/summary.json) |
| 写驱动器 | 83.315876 | [write_driver](../layout/post/write_driver/summary.json) |

2026-12-30（UTC+8）逐项检查三个公开题面链接，页面和固定提交的原始文件均返回 HTTP 200。下载的 `problem.md` 分别为 13,968、12,907、13,451 字节，SHA-256 与派发清单的 `input_files` 一致。

## 操作与复核

以下命令在 XinBench/original 运行。依赖相邻 dram-bench 的固定虚拟环境和只读镜像。主评测不要执行重建控制命令覆盖正在使用的收据。普通复核只需 verify.py 和 jwac_human.py。

```sh
../../dram-bench/.venv/bin/python -B verify.py
python3 -B jwac_human.py
python3 -B grade.py cvdp_copilot_sram_fd_0017 /absolute/path/to/answer.txt
```

`verify.py` 核 1,118 份本地依赖文件、CVDP 记录与原始验证器、ICLayout 归档树及题面、DRAMBench 归档和自检、人类榜序。SiliconBench 原始 tar 未留在本地，使用锁定提交的已有目录、任务索引、原题说明哈希、判分入口哈希和当前选中题完整目录的逐文件摘要。独立执行新对照时按 qa、rtl、silicon 顺序调用 `control.py`，随后重建清单。RTL 与后端验证的子进程要求 macOS sandbox-exec 或相应 Linux 隔离，缺隔离时保留空判决。不得关闭内层隔离。

2026-12-30 00:53:16（UTC+8），相邻项目中 `external_run/engine.py` 与 `runtime_check.py` 的文件时间和哈希出现变化。原始控制进程此前已启动，答卷诊断在此之后启动。逐行核实改动针对 SiliconBench 失败时的种子、子进程日志与超时分类。原始题库、原判分程序与另 1,116 份文件哈希保持不变。保留原锁与两套运行器快照，见 [对照记录](runtime-change.json)。复核只接受这两套配对版本，混搭或其他改动会报错。各次进程的实际导入哈希没有在启动时单独采集，无法把文件时间视作运行时证明。

```sh
../../dram-bench/.venv/bin/python -B control.py qa
../../dram-bench/.venv/bin/python -B control.py rtl
../../dram-bench/.venv/bin/python -B control.py silicon
../../dram-bench/.venv/bin/python -B linux_road.py case_2001 case_9014
../../dram-bench/.venv/bin/python -B bridge.py
python3 -B coverage_table.py
```

`linux_road.py` 仅使用已存在并且在运行的专用 Lima 客机。原测试、综合和种子检查保留在 macOS 隔离区，受控脚本将上游生成的 Tcl、映射网表和工艺数据送入临时断网容器。数据目录按任务隔离，退出时清理。Linux 控制完成并通过时才可采用该执行路径，历史本机控制保留在 linux/mac-*。没有虚拟机生命周期操作。

## SiliconBench 分阶段诊断

正式结果只读 `grade.py`，单独的 `diagnose.py` 和 `diagnostics/` 永远返回 `passed=null`、`score=null`。待判时保留每题进度和阻塞原因，不能将直至某一阶段未报错换算为部分分。

| 证据 | 解释 |
|---|---|
| `insufficient_stage_control` | 初始工程没有明确在行为或功能测试被拒，或金标没有进到后续环节。没有调用该题模型答卷的仿真 |
| `functional_reject` | 同一前置测试已对照区分初始工程与金标，这份答卷在该阶段出现明确测试失败信号。保留原判分摘要和简短证据 |
| `no_supported_early_rejection` | 原测试没有给出上述功能拒绝。还需看 stage，不能由此推断通过 |
| `seed101_pre_pnr_pass` | 单独检查第一个种子 101 的仿真、约束、布局规则与综合，未运行布局布线与第二个种子 |
| `extended_all_seeds_pass` | 仅在放宽基础设施超时后跑通全部种子，和原版测试分开 |
| timeout 或其他环境状态 | 首个遇到的环境阻塞，判决为空 |

首轮 2001、9014 的金标在本机物理阶段被拒。改用现有 Linux OpenROAD 的两次独立金标控制均触及 580 秒传输和执行总超时。23010、23013、23014、25018 的金标在原版 OpenROAD 环节达到 600 秒上限。25010、25017 的初始工程和金标均在编译时触及 120 秒上限。[23010 加时金标](diagnostics/case_23010.extended.oracle.json) 用时 750.795 秒，通过两个原始种子的完整检查。逐项原始对照见 [controls](controls) 与 [linux](linux)。

本轮八份完整回执均完成诊断记录，五份实际进入隔离仿真，三份停在对照或交卷检查。原版计分均为空。

| 对应诊断 | 本轮观察 |
|---|---|
| [2001](diagnostics/case_2001.json)、[9014](diagnostics/case_9014.json) | 到达物理阶段，分别与本机金标的结果摘要相同。摘要一致不能证明设计等价 |
| [23010](diagnostics/case_23010.json) | 未加时答卷进入布线和时序签核，停在 `pnr_sta_signoff`。本条只保留阶段、原因摘要及日志摘要，不能据此分解具体违反项 |
| [23013](diagnostics/case_23013.json)、[23014](diagnostics/case_23014.json) | 第一个种子 101 的布线前检查通过。未覆盖后端和第二个种子 |
| [25010](diagnostics/case_25010.json)、[25017](diagnostics/case_25017.json) | 正负对照均超时，未运行答卷仿真 |
| [25018](diagnostics/case_25018.json) | 顺序文本替换的第 2 项在第一项应用后没有匹配，交卷解析失败。离线检查可重现 |

默认按原判分流程诊断。若 23013、23014、25018 金标在 101 的 OpenROAD 明确超时且功能对照可区分，为节省后端资源，诊断只在临时副本里给原脚本传入内置选项 `--skip-pnr` 并限定第一个原种子 101。该路径不改判分器 Python 代码，保留输入过滤。加 `--full` 可重走后端。另一独立实验 `--relaxed` 对临时副本仅提高 OpenROAD 内部超时到 1,800 秒和外层超时到 4,200 秒，不改变其他阈值。必须先跑通该题加时金标才能使用加时答卷诊断。各临时文件的改动前后摘要写入诊断记录。`adapters/` 保留运行中曾使用的入口版本，便于验证早期记录。

以下第一行只读核对现有结果，加 `--strict` 要求全部 8 份回执已处理。第二行只处理新到的完整回执，先校验题面、派发和答卷摘要，跳过已绑定同一回执的诊断。它不会发送请求，不写正式评测结果。后两行用于手工复核单个控制和答卷，原始输出只写标准输出。

```sh
../../dram-bench/.venv/bin/python -B check_diagnostics.py
../../dram-bench/.venv/bin/python -B watch_silicon.py
python3 -B diagnose.py case_23010 --control oracle --relaxed
python3 -B diagnose.py case_2001 /absolute/path/to/answer.txt --full
```

## DRAMBench 与 JWAC 独立记录

[DRAMBench](https://github.com/normal-computing-oss/DRAMBench/tree/4ab21b554022d7965ddd722cdcf8976499a81017) 用归档与源码树逐文件对照，原版 [pytest 日志](dram/current-pytest.log) 涵盖全部十个构造参数。深度 1 仅作快速诊断，低于原 Jaccard 默认深度 4。[参考网自比](dram/comparison.json) 同时检查 timing_constraint_recall。第一次逐任务 35 秒限制下，十个自比均超时，随后在单进程中逐项复核。可运行 `../../dram-bench/.venv/bin/python -B dram_control.py` 重算这一诊断。本机没有已核对授权和版本的 JEDEC 全套规格输入，且官方未释出所有代际真值。没有把自比算作正式任务或模型分数。

[JWAC 2012 官方成绩](https://users.cs.utah.edu/~rajeev/jwac12/results_table.html) 8 支队伍的 4 组分榜整理在 [human.csv](jwac/human.csv)。周期、能量延迟积、PFP、平均最大减速按原发布值复核排序。周期与能量延迟积的非支配方案为论文编号 5、2、6。按 [规则](https://users.cs.utah.edu/~rajeev/jwac12/) 仅交 scheduler.c 和 scheduler.h，模拟硬件存储上限 69,632 字节。注意官方说明与 [统计程序](https://users.cs.utah.edu/~rajeev/jwac12/runscript2.txt) 的 PFP 文字定义存在差异，复现时保留原程序口径。程序实际使用经筛选工作负载的周期总和乘以平均最大减速。

[获取记录](jwac/anchors.json) 区分 GET 内容摘要与 HEAD 可达性。复核了 17 份调度器 C/H 文件、规则、成绩页和解析脚本的摘要。USIMM 与两套工作负载仅核 HTTP 元数据，原 runsim_all 不可达。没有编译或运行历史提交，也没有宣称重跑 32 项原始工作负载。无许可确认的源码只留临时缓存。默认 `python3 -B jwac_human.py` 离线核对名次，`--cache` 还会从临时缓存重建同表并逐项验证，`--refresh` 仅补齐缺失的小文件并校验。
