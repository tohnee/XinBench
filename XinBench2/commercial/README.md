# 五道 CVDP 商业题的离线复核

【已证实事实】2026-12-30，本机五道题均取得独立工程证据。原始商业判分完成 **0/5**，五道官方分均为 `null`。[机器汇总](summary.json) 中的 diagnostic 各自描述可观察行为，不能相加为通过率。

| 题号 | 操作与结果 | 结论边界 |
|---|---|---|
| DRAM 0001 | [原 Icarus 直接测试](direct.json) 给答卷写 0xAAAAAA，22 位地址越界。[原 DUT 正对照](reference.json) 完成 4 项检查，0 失败。[单地址对照](width.json) 复现差异 | 答卷自带 DUT 和 TB 配对可以运行。答卷 TB 与原夹具 DUT 展开失败，Icarus 与 slang 均报参数不兼容，Icarus 识别出 9 个未知参数。没有运行商业覆盖率分支 |
| DRAM 0004 | [Verilator 完整运行](coverage_0004.json) 共 2,314,582 周期，4 次初始化，刷新需求最大 1023，忙时请求 227 周期，并发请求 502 周期。行覆盖点 65/71，分支点 32/36 | 原激励完整执行。IMC 综合覆盖率须达到 92%，无法从 Verilator 覆盖点数换算 |
| SRAM 0024 | [Icarus](sram.json) 和 [Verilator](coverage_0024.json) 均跑 9,030 周期。16 种使能组合两端均检查，各口写遍 16 地址，无同址双写。Verilator 行 2/2、分支 12/12、翻转 174/174 | 仿真器随机数流不同，启用且空闲的周期分别为 321 和 319。两者均满足观察项，仍无法判断 IMC 是否为 100% |
| SRAM 0026 | [原 DUT 的四个 BUG 宏](sram.json) 逐个启用，答卷分别报告 30、16、134、118 个端口不符。正常设计通过 128 周期、256 个端口检查。未补全的原 starter 漏掉 4/4 | Icarus 重现原测试的正常退出及异常退出要求。没有调用 Xcelium |
| SRAM 0028 | [Verilator 开启 SVA](sva.json)，ADDR_WIDTH=2、DATA_WIDTH=4 与原脚本一致。原答卷和关闭故障的对照均完成 505 周期。两口读、片选关闭、闲置保持、写入和未写单元保持共九种独立注错，逐一触发预期断言 | 仅在对照副本中注错，未改原答卷。使用二态仿真与独立激励，无法替代原 cocotb 测试或验证 X/Z 语义 |

[资料版本](../../XinBench/portable/README.md) 取 NVIDIA [数据 v1.1.0](https://huggingface.co/datasets/nvidia/cvdp-benchmark-dataset/tree/5b807d945f6a99aa645f7e43a64a2115e281b4bf)，[上游代码 b78edfa](https://github.com/NVlabs/cvdp_benchmark/tree/b78edfa428e055dfd9795bb81e8e53792f603588)。保留原许可。本地从 XinBench/portable/dataset 取测试，从 XinBench/results/00-commercial 的原回执取答卷，按冻结散列逐项核对。0001 的两个相对路径只提供了文件名，诊断按对应文件名识别，不改回执，不因隐藏目录未填而判负。原 direct 测试仅替换本地路径、运行选项和环境，未改 test_runner.py 或 test_dramcntrl.py。脚本中部分计数失败仅会打印日志，因此正对照同时检查退出码与内部计数。

[环境清单](inventory.json) 检查 PATH、常用安装目录及现有本机工具库，未找到 xrun、imc 或本地商业镜像运行环境。名为 xcelium 的两处目录仅有工程构建模板。只检查授权相关环境变量是否存在，没有读取值、访问授权服务器、向外部系统发送答卷或申请许可。结果仅描述本机可见范围。

## 可复现步骤

从本目录运行 `python3.12 -IBS summarize.py --check`，只重算收据、对照与判定条件，不执行答卷。要复现实验，可在同级工作区副本中运行以下命令。它们会重写当前副本的诊断 JSON。要求 macOS、CPython 3.12、相邻原始工作区及 dram-bench 的本机已装工具，含 Icarus 13、Verilator 5.038、slang、cocotb 2.0.1、pytest 9.2.0。完整运行耗时受机器负载影响。

```sh
python3.12 -IBS inventory.py
python3.12 -IBS lab.py
python3.12 -IBS direct.py
python3.12 -IBS reference.py
python3.12 -IBS dram.py
python3.12 -IBS sram.py
python3.12 -IBS assertions.py
python3.12 -IBS coverage.py
python3.12 -IBS summarize.py
python3.12 -IBS summarize.py --check
```

[隔离器](lab.py) 给所有答卷相关编译、展开、仿真和测试子进程使用 macOS sandbox-exec，禁止网络，限制用户目录读取，只允许写入本次临时目录和空设备，限制 CPU、超时与单文件大小。启动前用拒读本地脚本和正常执行作对照。环境不支持嵌套隔离时需在具备 sandbox-exec 权限的本机终端运行，脚本不会自动退回无隔离模式。任何命令因环境或超时而中止时，旧 JSON 不能充当新结果。

[DRAM 独立监视器](dram.py) 另外用空闲与定向激励核查边界及并发请求计数。Icarus 首次全长在 330 秒内未结束，保留 [65,000 周期前缀](dram.json)，随后优化 Verilator 并用行和分支覆盖完成全长。前缀和全长不能相加。监视器的 ready 字段探测答卷自行声明的线网，原 DUT 没有同名输出，该字段已从汇总剔除。首次原 DUT 的 direct 正对照 150 秒超时，提高预算后完整结束。覆盖率仅统计文件 dut.sv 内覆盖点。保存提取值、原 coverage.dat 散列及一条格式样本，原始构建目录和波形随子沙箱清理。
