# XinBench 4.0 控制器工程扩展

每个题面独立计 1 分。闭卷和 Agent 使用同一公开输入、同一终验。Agent 的公开工具只给校准反馈。六题均为 XinBench 工程任务，外部来源、历史回归与本地新增要求分开记录。

| ID | 原件与改动 | 终验 |
|---|---|---|
| CTL-OPENHBM | [OpenHBM edd3e97](https://github.com/Netie-AI/OpenHBM/tree/edd3e975bd81dfe272f72851273e46d3671dbf31/hw/ip/hbm4_ctrl/rtl) 的 bank_fsm、ras 和 pmu 三份 SV 源码与 pkg。复现 DRAM-Bench v15 本地回归合同 | 对提交的行号补丁做布尔语法检查，写回真实源文件，在 Icarus 编译。公开 9 组、隐藏 108 组回放，同时检查合同下的全部条件组合 |
| CTL-LITEDRAM | [LiteDRAM PR 481](https://github.com/enjoy-digital/litedram/pull/481) 的 [修复前版本](https://github.com/enjoy-digital/litedram/tree/eb6c39eff2f7a538503e9494c3b99be8b7c0a753) 和 [合并后原测试](https://github.com/enjoy-digital/litedram/blob/4232944a8ce4b6049ae71745aa8d21e7f317d8f2/test/test_init.py)。修改 common.py、modules.py 和 init.py | 运行原 test_ddr4_tccd_l、test_ddr4_write_recovery、test_ddr3_dll_off，附加位置参数兼容性、MR6 解码、时序裕量与 512 组隐藏边界检查 |
| CTL-DDR5 | 16Gb x16、5600B，5 个待恢复参数 | 20 段 327 条命令全部一致 |
| CTL-HBM3 | 16Gb 8Hi、6400Mbps，6 个待恢复参数 | 20 段 296 条命令全部一致 |
| CTL-HBM4 | 32Gb 16Hi、8000Mbps，6 个待恢复参数 | 20 段 320 条命令全部一致 |
| CTL-DREAM | [DreamRAM 5ba234c](https://github.com/harvard-acc/DreamRAM/tree/5ba234cbe2c8b1460694917c7ae347d6c02a13ca) HBM3 设计扫描，新增三栈容错选型 | 原生重新计算 162 个组合，返回 59 行。每订单穷举 32,509 个不同编号三元组。校验最坏可用容量、功耗、裸片数量、时延、容错带宽及字典序裁决 |

## 证据范围

- OpenHBM 只验证三个单元的局部合同，未进行全系统流片签核。上游没有在本任务中确认三项均为真实缺陷。Icarus 对原 enum 三元表达式的兼容改写与 DRAM-Bench v15 一致。模型可以选择不同位置和逻辑，不能直接提交脚本或任意 HDL。
- LiteDRAM 的 MR6 tCCD_L 修复源自真实合并记录。提交采用结构化补丁，框架补全三个文件的接口连接。解码、裕量与额外边界合同是本地扩展。裁剪过大的 MR6 请求不能证明实际颗粒安全。
- 三道时序题都采用 [Ramulator 2 固定版本](https://github.com/CMU-SAFARI/ramulator2/tree/7bead6cb7c4b03e095c6d4769ae3181a8e0bf6da)。同一组命令用 [DRAM-Bench v24](https://github.com/tohnee/dram-bench/tree/de130699fb427a2eb811247b7fe3b8ae154b951b/tools/v24) 的 Python 最大约束递推、原生 C++ 设备逐 tick 探测及独立 FIFO RTL 仿真三路核对。建题阶段对 60 段共 943 条命令逐条断言相等，三路共享公开器件参数。每个家族有 6 组公开标定、2 组待预测队列和 12 组隐藏队列。终验对待恢复参数逐项检查，使用候选参数在递推引擎中回放，并与三路锁定的轨迹对照。目标队列还须提交每条命令的精确 tick。每种时序配置均通过字段逐项加一的可辨识性检查。三个家族共享调度模型，结果相关，不能由此推导 JEDEC 全协议合规。
- DreamRAM 由 tools/v7/external.py 的 dream_run 调用真实模拟器，比较原始输出和已有快照后，量化为整数。59 条有效行中存在部分性能相同的设计。模型按题目给定编号区分，未返回的组合不参与优化。堆栈失效、需求和调度规则由本地定义，数据只代表模型预测。
- [evidence.json](evidence.json) 记录外部输入锁、三路核对、扰动检出次数、留出承诺及 DreamRAM 设计表摘要。[validation.json](validation.json) 记录 95 个离线断言和实际运行的代码摘要。参考解、负例、格式拒绝和工具回归不能计入任何模型成绩。

## 离线复核

命令在包含 XinBench4、dram-bench、private-xinbench 的工作区根目录执行。需要 Python 3.11 或以上，生成阶段采用 Python 3.12、Icarus Verilog 13.0、migen 0.9.2、litex 2024.12、numpy 2.5.5、pandas 3.1.2、nanobind 2.4.0、PyYAML 6.0.5。测试环境为 macOS arm64。Icarus 可在 PATH，亦可置于 DRAM-Bench 的 vault/v20/isolated-tools/iverilog-v13/bin。LiteDRAM 测试默认使用 DRAM-Bench 的 .venv/bin/python，可设置 XIN4_CONTROL_PYTHON 覆盖。

```sh
export DRAM_BENCH="$PWD/dram-bench"
export XIN4_CONTROL_PRIVATE="$PWD/private-xinbench/v4/control"
python3 -B XinBench4/extensions/control_data/restore.py
"$DRAM_BENCH/.venv/bin/python" -B XinBench4/extensions/control_data/build.py
python3 -B XinBench4/extensions/control_data/selftest.py
```

restore.py 默认只对照 11 个 SHA-256。新环境可检出 [DRAM-Bench de13069](https://github.com/tohnee/dram-bench/tree/de130699fb427a2eb811247b7fe3b8ae154b951b)，创建其 Python 环境并预装依赖。运行 restore.py --download 可从各上游补齐四份缺失归档，逐一核对哈希，不覆盖已有文件。重建三路证据需在 DRAM-Bench 新环境根目录运行 tools/v7/build-ram.sh 构建原生绑定，该步骤依赖 CMake、C++ 编译器和上游构建依赖。固定的 Ramulator 存档名为 ramulator2-HEAD，取自 DRAM-Bench 的 vendor 目录，以证据文件 SHA-256 为准。

公开包不携带私有 seed 和 timing.json。原轮复算必须保留这两份文件并按承诺核验。无原件时要在隔离副本中选择新的 XIN4_CONTROL_PRIVATE 空目录，并仅对该副本运行 build.py --replace 生成新的留出集。新种子会改变证据和测试承诺，另立评测轮次。不要在原目录覆盖证据。自测默认全部离线，无模型请求。只有公开工具可供答题环境调用，禁止向模型暴露参考解、判分器源码或留出目录。

## 权利和来源

保留 [OpenHBM Apache-2.0](licenses/OpenHBM.txt) 与 [NOTICE](licenses/OpenHBM-NOTICE.txt)、[LiteDRAM BSD-2-Clause](licenses/LiteDRAM.txt)、[Ramulator 2 MIT](licenses/Ramulator2.txt)、[DreamRAM Apache-2.0 声明](licenses/DreamRAM.txt)。DRAM-Bench 的工具及其适用派生内容遵循 [LicenseRef-MITNC-1.0](licenses/DRAM-Bench.txt)，含第 2 节。复核时应区分上游项目许可和本地评测工具许可。未打包第三方完整源码、仿真器二进制或商业 EDA 组件。
