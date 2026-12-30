# XinBench 4.0 原题对照

本目录固定 2026-12-31 本机 Chip-Max 首轮快照。七个赛道共 1,212 个二元判分位置，932 份独立输入。另有 123 个文本指标、280 个依赖商业工具的位置、4 个对照超时位置，均不在这七行内。全库只导入已有记录。新增评测采用 11 份存储相关输入（15 个判分位置），不自动补发全库。

| 原始赛道 | 实际来源与原判路径 | 全库位置 | 核心位置 |
|---|---|---:|---:|
| CVDP Heavy | [NVIDIA v1.1.0](https://huggingface.co/datasets/nvidia/cvdp-benchmark-dataset/tree/5b807d945f6a99aa645f7e43a64a2115e281b4bf) heavy 网络隔离工程验证器 | 75 | 2 |
| CVDP RTL | 同版 NVIDIA nonagentic、agentic 代码分片，原测试包 | 392 | 3 |
| ChipBench | [ChipAgents 修订集](https://huggingface.co/datasets/chipagents/ChipBench-verified/tree/39a8f2b72332d25be90b11f4680f82c453e54fed)，原测试台和 [ChipBench 分析器](https://github.com/zhongkaiyu/ChipBench/tree/d9354fb0d73390eeb5c98c3d40056ea8a43d17f7) | 134 | 1 |
| RTLLM | [ChipAgents v2.1 修订集](https://huggingface.co/datasets/chipagents/RTLLM-verified/tree/035592e7afeb92d18c44d405da85ace9676948cf)，原测试台、Icarus 与显式结果核查 | 50 | 1 |
| SiliconBench | [HKUST v1.0](https://github.com/hkust-zhiyao/SiliconBench/tree/00013f96c553e33902b1dfb569c1933facf8bf05)，每题 tests/test.sh 与原定种子 | 94 | 2 |
| Verified Heavy | [ChipAgents heavy](https://huggingface.co/datasets/chipagents/cvdp-agentic-heavy-no-commercial-verified/tree/b8b66ce9bc0cf5b8315e4283cf67d72cc04c91e8)，独立修订测试包 | 75 | 2 |
| Verified RTL | [ChipAgents nonagentic](https://huggingface.co/datasets/chipagents/cvdp-nonagentic-no-commercial-verified/tree/61b55b664e510e7f7e0b636fb545c262e1eca33d) 和 [agentic](https://huggingface.co/datasets/chipagents/cvdp-agentic-no-commercial-verified/tree/bbe2be478de1240dc4e89427d705cdb19b66ddf3)，独立修订测试包 | 392 | 4 |

这里的原题原判指本机冻结版本的原始题面、提交约束和原测试程序。长工程使用历史同一套公开上下文截取规则，保留原始指纹。执行环境是本机隔离工具链和 Lima 中既有开源镜像。CVDP 不兼容本机原生环境的任务走原 Docker 服务，两个特殊物理任务走 OpenROAD 桥。复用 external_run/guard.py 的 RTL 隔离、宏及 Lint 保护，保护规则引发的不确定阻断独立列示。上游官方环境、抽样次数和展示分数不可混用。此包仅包含指纹、元数据和适配器，不包含上游题库、模型答卷、专有软件或凭据。原始数据和工程文件仍受各自许可约束。

## 核心选题和计分

[选题表](selection.py) 固定 RAM 时序修复、异步 FIFO 实现和工程调试、SDRAM 控制器两个版本、双口 ECC、直写缓存 Lint、DDR4 工程局部仲裁、DCCM SECDED 与外存 AXI FIFO。扰码器面积优化仅作为数据通路 PPA 对照。列表只使用题义和版本信息。历史结果已存在，不能视为盲选。既有 DRAM Bench [审计](https://github.com/tohnee/dram-bench/blob/de130699fb427a2eb811247b7fe3b8ae154b951b/docs/cvdp-v5.zh.md) 记录 SDRAM 两版对自动刷新缺失存在漏检，原判保留，协议能力另测。

以实际序列化题面 SHA-256 分组，再要求组内公开输入摘要一致。280 对共用答卷，包含普通 RTL 243 对和 Heavy 37 对。同名但题面不同的 187 对分开处理。所有判分位均已定分后，该组取各版本分数算术平均，双判冲突计 0.5。漏判一侧则整组待定。全库与 3.0 及之前版本有 9 份题面相同，净新增 923 份。核心含旧 SDRAM 题一份，跨代汇总需剔除重复。闭卷与允许公开探测的 Agent 分别计分。

| 旧 Max 首轮 | 原位置通过 / 已定 | 去重分 / 已定输入 | 分歧组 | 核心分 / 已定输入 |
|---|---:|---:|---:|---:|
| Astra | 907 / 1172 | 659 / 896 | 8 | 8 / 10 |
| GLM | 710 / 1029 | 513.5 / 778 | 11 | 4 / 7 |
| DeepSeek | 190 / 236 | 161.5 / 203 | 1 | 1 / 2 |
| Kimi、Opus、Fable 各自 | 未派发 | 未派发 | — | — |

以上仅为已定分的历史样本，完整分母分别是 1212、932、11。当前新轮看总报告。Astra 一份隔离票据有单独补测，两版均未通过。[离线重放](offline-replay.json) 包括 10 份首轮和这一份补测，15 个原始判分结果全部吻合。补测合并观察值 8/11 不改变首轮分母或收据。

## 复核及执行

- [manifest.json](manifest.json) 存储上游原题号、分片、题面、公开输入与判分器指纹。核心 ID 的缩写仅供显示，实际分组使用完整 SHA-256。
- [snapshot.json](snapshot.json) 保留 7272 行首轮去敏记录。[verified.json](verified.json) 包含来源、逐赛道汇总和 1212 个判分包、题面与公开输入的实物核验计数。[secondary.json](secondary.json) 单列已存在的补测和复查。
- [reuse.json](reuse.json) 含六模型 66 行首轮核心状态。submitted 代表已有票据。hold 禁止自动重发。[past.json](past.json) 单列旧协议碰撞。Kimi R2 仅在原票据、答卷、会话摘要、Max 档、单步空工具和实际消耗都吻合时才可作等效预算诊断。若同题有多份合格答卷只用最早一份。旧 GLM 无显式档位，Claude 旧抽样重叠 048 和 091 均未派发。旧协议不回填本轮。
- Agent 公开接口仅把可见上下文片段交给 Icarus 和 Yosys，缺失依赖可能造成片段编译失败。返回中不含隐藏测试结果。最终才启动原判。环境异常一律保留未决。

从 benchmark 工作区根目录复核。第一条仅依赖 Python 标准库。其他命令需已有 dram-bench 工作区、其 Python 3.12 环境、固定版本工具、已授权题库和本地留存记录。构建脚本拒绝覆盖不同快照，历史账本变化需另建版本。

```sh
python3 XinBench4/original/recount.py
(cd XinBench4 && python3 -B -m unittest -v original.test_original)
(cd dram-bench && PYTHONPATH=tools .venv/bin/python -B ../XinBench4/original/build.py)
(cd dram-bench && PYTHONPATH=tools .venv/bin/python -B ../XinBench4/original/audit.py)
(cd dram-bench && PYTHONPATH=tools .venv/bin/python -B ../XinBench4/original/past.py)
python3 -B XinBench4/original/replay.py
```

在 XinBench4 目录运行 Python。tasks() 仅提供核心，tasks(full=True) 本地还原完整范围。grade(id, answer, public=True) 只提供公开诊断，public=False 执行终判。适配器无推理请求入口。工具运行期可启动既有封闭 Lima 虚机，缺少依赖时不降级为其他判分器。

## 旧 Kimi 的补充诊断

[离线重放](past-replay.json) 使用 5 份满足等效时限、实际用量和客户端 Max 绑定核验的 R2 历史答卷，8 个原判位置通过 7 个，按同题面等权计 4/5。其中旧 983 共同样本覆盖 3 份输入，均通过。旧 R2 使用供应商控制的输出上限，CLI 与当前协议存在差异，故不计入本轮独立 Max 成绩。可在上面的 past.py 命令后添加 `--replay` 在本地复核原判。复核不会请求模型。
