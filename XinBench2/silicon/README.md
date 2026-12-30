# XinBench 2.0 · SiliconBench 八题复判

截至 2026-12-30T08:13:20+08:00。八份提交来自 [XinBench 1.0 本轮留存的原始回执](../../XinBench/results/00-sil)，由原始文本重新解析，新增模型请求为 0。判分记录与校验摘要见 [summary.json](summary.json)。本轮核算单位是题，随机种子和重复控制不增加题数。以本地一次作答复判为限，不能外推全套公开基准能力。

| 协议 | 题数 | 通过 | 拒绝 | 待判 |
|---|---:|---:|---:|---:|
| 原样脚本 | 5 | 1 | 4 | 0 |
| 仅扩时 | 2 | 0 | 2 | 0 |
| 交付契约 | 1 | 0 | 1 | 0 |
| 待判 | 0 | 0 | 0 | 0 |

恢复前的[原始汇总](before-recovery-summary.json)保留原时限 0/1、扩时 1/6 和交付契约拒绝 1 题。本轮已有 4 题启动恢复，其中 4 题取得原时限完整判决。本表对同一题只采信一条完整判决，优先原时限。每次汇总都对照恢复前的摘要，复核所有旧记录及其散列值未变。

### 原时限恢复的边界

两项 Linux 物理仿真结束后，针对首轮工具超时的 25017、23010、23014、23013，在本机降低判分并发至 1。仅在原来超时的角色及其尚未完成的后续角色上调用未改动的原验证器。25017 从初始工程开始，23010、23014 沿用首轮原时限初始工程及金标，23013 沿用首轮初始工程。已完成判决及 2001、9014 未参加恢复。

[恢复脚本](recovery.py) 校验工具链和输入，按题和角色原子创建[一次性启动记录](recovery)，并记录原时限超时和可复用对照的路径及 SHA-256。每个角色最多重新启动一次，中断后也不重复。表内 `original / recovery` 表示同一套本机工具、同样的原始超时设置和两种子规则。先列原时限首轮、再列原时限恢复、最后列较早完成的扩时对照，实际时间以各记录为准。原始超时仅作为运行记录，恢复结果不增加模型作答次数。

## 逐题证据

| 原题 | 采用协议 | 结果 | 停止阶段 | 原因或覆盖 |
|---|---|---|---|---|
| [case_2001](inputs/case_2001.json) | 仅扩时 | 拒绝 | timing | rise clock network latency spread 0.08787 ns exceeds 0.01750 ns |
| [case_9014](inputs/case_9014.json) | 仅扩时 | 拒绝 | physical | [GRT-0116 全局布线结束后仍有拥塞](https://github.com/The-OpenROAD-Project/OpenROAD/blob/08f67ee5ec/src/grt/src/GlobalRouter.cpp#L440-L454)，原判分器第 300 至 301 行判定物理违规 |
| [case_23010](inputs/case_23010.json) | 原样脚本（恢复） | 拒绝 | pnr_sta_signoff | GRT wirelength 2942635 um > 2650000 um，Post-GRT setup WNS -0.9118 ns < 0.0 ns |
| [case_23013](inputs/case_23013.json) | 原样脚本（恢复） | 通过 | done | 两个种子均通过，含任务指定的物理检查 |
| [case_23014](inputs/case_23014.json) | 原样脚本（恢复） | 拒绝 | physical | GRT wirelength 7595311 um > 6200000 um |
| [case_25010](inputs/case_25010.json) | 原样脚本 | 拒绝 | structural | Expected module `l0_to_bypass` in code/snitch_icache.sv |
| [case_25017](inputs/case_25017.json) | 原样脚本（恢复） | 拒绝 | structural | Expected module `axi_burst_splitter_table` in code/snitch_axi_to_cache.sv |
| [case_25018](inputs/case_25018.json) | 交付契约 | 拒绝 | submission | 交付文本的第 2 次替换匹配到 0 处，要求恰好 1 处 |

### 对照和答卷的原始记录

表中每个链接指向独立记录，含运行起止、控制输入或答卷摘要、判分器摘要、原始 reward 结构和每个已观察种子的报告。原始评测脚本遇到第一个失败会提前退出，按原脚本的失败判决记录。成功必须覆盖 101 和 202，明确拒绝时存在只运行第一个种子的情况。脚本、工具或环境异常不计作模型错误。

| 原题 | 脚本 / 工具环境 | 运行证据 |
|---|---|---|
| case_2001 | original / other | [初始 拒绝，1 种子，4.6 秒](records/case_2001/original.other.starter.json) · [金标 拒绝，1 种子，17.2 秒](records/case_2001/original.other.oracle.json) |
| case_2001 | original / post6 | [初始 拒绝，1 种子，3.4 秒](records/case_2001/original.post6.starter.json) · [金标 拒绝，1 种子，40.3 秒](records/case_2001/original.post6.oracle.json) |
| case_2001 | original / telemetry | [初始 拒绝，1 种子，2.5 秒](records/case_2001/original.telemetry.starter.json) · [金标 拒绝，1 种子，10.9 秒](records/case_2001/original.telemetry.oracle.json) |
| case_2001 | extended / linux | [初始 拒绝，1 种子，2.7 秒](records/case_2001/extended.linux.starter.json) · [金标 通过，2 种子，2581.8 秒](records/case_2001/extended.linux.oracle.json) · [答卷 拒绝，1 种子，1028.3 秒](records/case_2001/extended.linux.submission.json) |
| case_9014 | original / other | [初始 拒绝，1 种子，2.5 秒](records/case_9014/original.other.starter.json) · [金标 拒绝，1 种子，8.7 秒](records/case_9014/original.other.oracle.json) |
| case_9014 | original / post6 | [初始 拒绝，1 种子，4.7 秒](records/case_9014/original.post6.starter.json) · [金标 拒绝，1 种子，11.7 秒](records/case_9014/original.post6.oracle.json) |
| case_9014 | original / telemetry | [初始 拒绝，1 种子，2.1 秒](records/case_9014/original.telemetry.starter.json) · [金标 拒绝，1 种子，8.1 秒](records/case_9014/original.telemetry.oracle.json) |
| case_9014 | extended / linux | [初始 拒绝，1 种子，3.0 秒](records/case_9014/extended.linux.starter.json) · [金标 通过，2 种子，3093.4 秒](records/case_9014/extended.linux.oracle.json) · [答卷 拒绝，1 种子，1555.7 秒](records/case_9014/extended.linux.submission.json) |
| case_23010 | original / native | [初始 拒绝，1 种子，2.6 秒](records/case_23010/original.native.starter.json) · [金标 通过，2 种子，482.6 秒](records/case_23010/original.native.oracle.json) · [答卷 timeout，1 种子，766.0 秒](records/case_23010/original.native.submission.json) |
| case_23010 | original / recovery | [初始（沿用首轮） 拒绝，1 种子，2.6 秒](records/case_23010/original.native.starter.json) · [金标（沿用首轮） 通过，2 种子，482.6 秒](records/case_23010/original.native.oracle.json) · [答卷 拒绝，1 种子，194.1 秒](records/case_23010/original.recovery.submission.json) |
| case_23010 | extended / native | [初始（沿用原时限） 拒绝，1 种子，2.6 秒](records/case_23010/original.native.starter.json) · [金标（沿用原时限） 通过，2 种子，482.6 秒](records/case_23010/original.native.oracle.json) · [答卷 拒绝，1 种子，902.5 秒](records/case_23010/extended.native.submission.json) |
| case_23013 | original / native | [初始 拒绝，1 种子，50.9 秒](records/case_23013/original.native.starter.json) · [金标 timeout，1 种子，806.6 秒](records/case_23013/original.native.oracle.json) |
| case_23013 | original / recovery | [初始（沿用首轮） 拒绝，1 种子，50.9 秒](records/case_23013/original.native.starter.json) · [金标 通过，2 种子，369.1 秒](records/case_23013/original.recovery.oracle.json) · [答卷 通过，2 种子，213.7 秒](records/case_23013/original.recovery.submission.json) |
| case_23013 | extended / native | [初始 拒绝，1 种子，62.0 秒](records/case_23013/extended.native.starter.json) · [金标 通过，2 种子，1175.5 秒](records/case_23013/extended.native.oracle.json) · [答卷 通过，2 种子，646.3 秒](records/case_23013/extended.native.submission.json) |
| case_23014 | original / native | [初始 拒绝，1 种子，71.4 秒](records/case_23014/original.native.starter.json) · [金标 通过，2 种子，989.4 秒](records/case_23014/original.native.oracle.json) · [答卷 timeout，1 种子，919.6 秒](records/case_23014/original.native.submission.json) |
| case_23014 | original / recovery | [初始（沿用首轮） 拒绝，1 种子，71.4 秒](records/case_23014/original.native.starter.json) · [金标（沿用首轮） 通过，2 种子，989.4 秒](records/case_23014/original.native.oracle.json) · [答卷 拒绝，1 种子，510.4 秒](records/case_23014/original.recovery.submission.json) |
| case_23014 | extended / native | [初始（沿用原时限） 拒绝，1 种子，71.4 秒](records/case_23014/original.native.starter.json) · [金标（沿用原时限） 通过，2 种子，989.4 秒](records/case_23014/original.native.oracle.json) · [答卷 拒绝，1 种子，771.8 秒](records/case_23014/extended.native.submission.json) |
| case_25010 | original / native | [初始 拒绝，1 种子，32.5 秒](records/case_25010/original.native.starter.json) · [金标 通过，2 种子，290.1 秒](records/case_25010/original.native.oracle.json) · [答卷 拒绝，1 种子，2.8 秒](records/case_25010/original.native.submission.json) |
| case_25017 | original / native | [初始 timeout，1 种子，122.0 秒](records/case_25017/original.native.starter.json) |
| case_25017 | original / recovery | [初始 拒绝，1 种子，24.3 秒](records/case_25017/original.recovery.starter.json) · [金标 通过，2 种子，124.4 秒](records/case_25017/original.recovery.oracle.json) · [答卷 拒绝，1 种子，0.6 秒](records/case_25017/original.recovery.submission.json) |
| case_25017 | extended / native | [初始 拒绝，1 种子，113.6 秒](records/case_25017/extended.native.starter.json) · [金标 通过，2 种子，839.0 秒](records/case_25017/extended.native.oracle.json) · [答卷 拒绝，1 种子，5.8 秒](records/case_25017/extended.native.submission.json) |

### 扩时的触发环节和原时限可行性

表内前三列为实测证据，末列为基于本轮观测的工程判断。原限时约束单独的工具调用，整题墙钟时间还包括准备、仿真和其余步骤。只有完整使用原限时的结果才归入原样脚本。低并发的改善幅度没有通过控制实验量化。所有扩时结果单列。仅在原判分超时或原工具链无法通过金标时启动独立复核。

| 原题及原记录 | 受阻对象 | 原版停止原因 | 当前机器验证原时限的可行性 |
|---|---|---|---|
| [case_2001](records/case_2001/original.telemetry.oracle.json) | 参考解 | 本机 3 版的宏单元 halo 与 ROW_59 重叠，报 PDN-0008。Linux 两轮各耗 1327.1、1236.5 秒，原限 600 秒 | 未找到本机原限时路径。可另在原生 x86-64 机器验证官方构建，尚未实测。 |
| [case_9014](records/case_9014/original.telemetry.oracle.json) | 参考解 | 本机 3 版的宏单元 halo 与 ROW_59 重叠，报 PDN-0008。Linux 两轮各耗 1647.0、1426.5 秒，原限 600 秒 | 未找到本机原限时路径。可另在原生 x86-64 机器验证官方构建，尚未实测。 |
| [case_23010](records/case_23010/original.native.submission.json) | 答卷 | OpenROAD 布局布线达到 600 秒上限，原判分器第 830 行。整次耗时 766.039 秒 | 本机已按原时限完成一次有界恢复。初次记录保留，恢复不计为新答卷。 |
| [case_23013](records/case_23013/original.native.oracle.json) | 参考解 | OpenROAD 布局布线达到 600 秒上限，原判分器第 454 行。整次耗时 806.631 秒 | 本机已按原时限完成一次有界恢复。初次记录保留，恢复不计为新答卷。 |
| [case_23014](records/case_23014/original.native.submission.json) | 答卷 | OpenROAD 布局布线达到 600 秒上限，原判分器第 469 行。整次耗时 919.627 秒 | 本机已按原时限完成一次有界恢复。初次记录保留，恢复不计为新答卷。 |
| [case_25017](records/case_25017/original.native.starter.json) | 初始工程 | Verilator 编译达到 120 秒上限，原判分器第 722 行。整次耗时 122.009 秒 | 本机已按原时限完成一次有界恢复。初次记录保留，恢复不计为新答卷。 |

25017 的原始错误文本由上游第 122 行截取前 4,000 字符。编译超时判断依据为原始 timeout 阶段、Verilator 调用、原代码的 120 秒限制和本次实测时长。2001、9014 的 Mac 原限时控制先遇到版本相关的电源网检查失败，和 Linux 客机上的时间开销是两件事。其余任务在原时限下出现超时只证明规定时间内未返回，不能据此认定设计错误或推断资源争用为唯一原因。

### 随机种子和版本差异

* 原版与扩时版均使用任务自带的 `tests/test.sh`。八题第 68 行顺序指定 101、202，第 81 至 83 行在一次失败或缺少记录后中止，第 101 行要求所有预定种子都成功。每次完整判分都从原始初始工程载入考生允许编辑的文件，未向判分器传入单种子覆盖。每个阶段可由 `summary.json` 的 `seed_stages` 回溯。
* 2001 和 9014 两个种子均进行物理验证。23010、23013、23014、25010、25017、25018 的上游判分脚本分别在第 738、365、374、752、765、761 行对第二个种子走功能与综合检查，物理后端只在 101 运行。这是上游的默认条件。25018 在交卷校验时停止，没有实际运行任何种子。
* 初始工程作为负对照，要求原验证器明确拒绝，不强迫失败的初始工程继续第二个种子。金标与成功答卷必须都通过 101 和 202。失败答卷可能只有第一个拒绝记录。工具超时、缺种子或无法确定的运行不进入通过率。
* 1.0 的[正式接入](../../XinBench/original/README.md)与 2.0 对通过的要求相同。1.0 单列的[诊断器](../../XinBench/original/diagnose.py)对 [23013](../../XinBench/original/diagnostics/case_23013.json)、[23014](../../XinBench/original/diagnostics/case_23014.json) 答卷仅跑 101，显式使用 `--skip-pnr`。1.0 对 [23010 金标](../../XinBench/original/diagnostics/case_23010.extended.oracle.json) 的扩时诊断保留两个种子，OpenROAD 单次上限 1,800 秒。以上诊断都未被本次复用为判决。2.0 的复判未传入 `--skip-pnr`，本次单列的前置观察使用完整脚本，因本机金标物理阶段已失败，不进入计分。
* 2.0 为三类输入使用相同的受限子进程环境，其中没有 `SEED` 覆盖。上游的逐种子报告未必单列种子编号。`seed_stages` 的种子标签按默认顺序和原脚本的结果文件排序还原，有显式编号或日志种子时额外检查其一致性。

扩时试验复用严格对照的条件是同一输入和原样脚本下初始工程明确功能失败、金标完整通过、答卷独立出现超时。满足时只有答卷才进入扩时复判，此记录保持扩时标签。核验链接见 [严格对照摘要](strict-controls)。其他扩时试验先重新运行独立初始工程与金标。原版超时记录全部保留，不能解释为模型失败。

2001 与 9014 在 [本机前置诊断](diagnostics) 中都已进入物理阶段。前置仿真和综合未发现明确拒绝，原样控制未通过时，此类记录不计分。工具标签 telemetry、other、post6 分别对应本机 OpenROAD 26.4.post5、26.4.post4 和临时试用的 26.4.post6。第三份仅提取 [PyPI 软件包](https://pypi.org/project/lln-openroad/26.4.post6/) 中的可执行文件，[GitHub 发布库](https://github.com/librelane/openroad-wheels/releases/tag/vv26.4.post6) 与 PyPI 提供的 SHA-256 一致。详见 [工具来源记录](post6.json)。二进制只在断网判分子进程中执行。

## 复判协议与限制

1. **来源**。使用 [SiliconBench 固定提交](https://github.com/hkust-zhiyao/SiliconBench/tree/00013f96c553e33902b1dfb569c1933facf8bf05/tasks) 和 [本机依赖摘要](../../XinBench/original/source-lock.json)。校验原回执、派发票据、题面、回答、允许编辑路径及选中题完整文件树。使用相邻项目的 [v2 运行器配对摘要](../../XinBench/original/runtime-change.json)，额外检查失败时的种子前缀和超时。旧结果与旧分数不作为新判分。
2. **原样脚本**。直接运行各题的原始 tests/test.sh、策略过滤和 tests/private/grader/run.py。外层 1,200 秒。原样指任务和验证器代码未改，本机工具链与官方整机环境存在差异。[二进制清单](toolchain.json) 记录本机工具及包装器。每题必须先由初始工程在行为或功能阶段明确失败、金标在两个种子均通过，才允许作出模型判决。答卷未编辑的文件由原脚本从 public 环境组装。
3. **仅扩时**。在私有临时副本中只改变 subprocess 调用的十进制 timeout 字面量。60、120、150、180、240、300、600 秒在出现时依次扩大到 300、600、600、720、960、1,200、2,400 秒，外层 7,200 秒。每条记录给出实际替换行号、前后取值与脚本摘要。不改检查、几何约束、时序阈值、种子或答案。对同题有原样完整判决时优先采用原样结果。
4. **物理环境**。2001 和 9014 的本机金标都在 OpenROAD e1af4a192d 报 PDN-0008，宏单元 halo 与 ROW_59 重叠。telemetry 仅透传运行输出并记录日志。linux 只把原脚本产生的 Tcl、网表与 PDK 送入已有 Linux 客机中单核、限内存、断网、低权限的独立临时容器。用 QEMU 运行 26Q2-1164-g08f67ee5ec 版本，不改 TCL、布局和电源网。客机命令另限 2,200 秒，传输和执行合计限 2,310 秒。宿主端仿真、综合及原脚本解析仍在 macOS 沙盒内。此路径的工具环境和时间设置均单列。
5. **交付契约**。25018 的 JSON 解析成功，按规定顺序应用对 code/sha512_acc_top.sv 的第一个替换后，第二次替换的 old 匹配 0 次。该项按本地文本交付契约记 0，不是原 SiliconBench 的仿真裁决，没有臆测性修补后重跑。原样判分、扩时结果、契约拒绝和缺测分别报告。
6. **报告范围**。本次八份答卷是公开工程的单轮文本交卷。无工具交互重作答。不能据此估计真实晶圆良率、生产缺陷率或商用芯片签核结果。没有把早期功能成功、金标自测或物理超时作为模型通过。

### 不同种子的物理输入

只检查 2001 和 9014。前者原判分器第 260、304 行，后者第 234 行将种子传给仿真器。综合和物理脚本不直接读取该值。以下核对同一份提交的两个独立物理调用，逐个比较网表、PDK 和仅将临时工作路径归一化后的 Tcl 摘要。2001 首次金标调用先于观察器，依据第二次脚本替换临时目录名后回核首次原始摘要，只有两份原始摘要都匹配才确认。所有比较仅用于解释计算开销。全部种子照常执行，不在运行间复制物理结果。

| 记录 | 映射网表 | PDK | 归一化 Tcl | 101 / 202 物理秒数 |
|---|---|---|---|---:|
| case_2001 金标 | 相同 | 相同 | 相同 | 1327.1 / 1236.5 |
| case_9014 金标 | 相同 | 相同 | 相同 | 1647.0 / 1426.5 |

## 复现

从工作区根目录运行下列命令。依赖相邻的 XinBench 与 dram-bench 锁定输入、Python 环境和 EDA 资源。只读离线审计不调用模型或仿真器。已有 toolchain.json 时首条命令只核验工具清单。

```sh
cd XinBench2/silicon
../../dram-bench/.venv/bin/python -B toolchain.py
../../dram-bench/.venv/bin/python -B -m unittest -v test_replay
../../dram-bench/.venv/bin/python -B summarize.py --audit
```

长任务可另运行 `../../dram-bench/.venv/bin/python -B supervise.py --max-seconds 9000`。它按记录变化更新本报告与 [机器汇总](summary.json)，在 [监控状态](monitor.json) 中单列运行进度，连续检查工作目录空闲后复核退出，不启动或终止仿真。自动补判仅对完整原始超时记录触发，可通过 `fallback.py case_23014 --wait 2400` 在原始进程运行期间单独启用。顺序复现不用额外启动并行协调器。

独立重判时复制本目录脚本至保持相邻依赖路径的干净工作副本。已存在的独立记录只验输入后复用，避免重复占用设备。程序要求内层 sandbox-exec 可用，客机分支还需现有 Lima 客机 cb、固定镜像与工具。脚本不启动或更改客机。并发量按机器负载控制。执行后重新生成汇总和报告。

```sh
../../dram-bench/.venv/bin/python -B replay.py --profile inputs case_2001 case_9014 case_23010 case_23013 case_23014 case_25010 case_25017 case_25018
../../dram-bench/.venv/bin/python -B replay.py -j 2 case_23010 case_25010 case_23013 case_23014 case_25017
../../dram-bench/.venv/bin/python -B replay.py --backend telemetry case_2001 case_9014
../../dram-bench/.venv/bin/python -B early.py
../../dram-bench/.venv/bin/python -B replay.py --backend other case_2001 case_9014
../../dram-bench/.venv/bin/python -B post6.py
../../dram-bench/.venv/bin/python -B replay.py --profile extended --backend linux case_2001 case_9014
../../dram-bench/.venv/bin/python -B retry.py case_23010
../../dram-bench/.venv/bin/python -B replay.py --profile extended case_23013
../../dram-bench/.venv/bin/python -B retry.py case_23014
../../dram-bench/.venv/bin/python -B replay.py --profile extended case_25017
../../dram-bench/.venv/bin/python -B recovery.py case_25017 case_23010 case_23014 case_23013
../../dram-bench/.venv/bin/python -B report.py
../../dram-bench/.venv/bin/python -B summarize.py --audit
```

独立复现时，只有对应首次尝试确实在相同角色超时，才运行上面的 `recovery.py`。新环境初次运行即通过的题无需恢复。首次角色不同或仍有未定运行的情况，脚本会拒绝沿用不匹配的条件。归档的 `before-recovery-summary.json` 绑定本轮数据，独立重判应使用前述仅含脚本的工作副本。
