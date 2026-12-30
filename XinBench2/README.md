# XinBench 2.0

离线存储工程评测，包含 1.0 原档、旧卷复核、新增核心卷和实测专项。**受试模型只接收独立试卷包中的题面与对应输入图。** 本目录是评测方使用的公开复核包，含答案、参考实现、原始实验材料与模型回执。

[打开交互看板](index.html) · [研究报告](报告.md) · [108 题台账](results/all108.csv) · [协议](PROTOCOL.md) · [来源](sources/README.md) · [核算汇总](results/overall.json)

## 先看哪些结果

| 文件 | 内容 |
|---|---|
| [旧题复核 CSV](results/replay.csv) · [物理与对照逐次记录](results/silicon_runs.csv) · [原版 1.0](archive/XinBench-1.0.zip) | 8 份 SiliconBench 和 5 份商业答卷的原始摘要。原题完整生成、仿真和评测完成需分别核实 |
| [SiliconBench](silicon/README.md) · [商业题](commercial/README.md) | 逐次对照、扩时记录、输入和输出、工具部署与本地复现说明 |
| [新题逐题成绩](results/new36.csv) · [逐题决策效用](results/decision.csv) · [门槛敏感性](results/sensitivity.csv) | 26 道核心与 10 道专项共 36 份首次答卷，不混入旧轮。核心 26 的独立结果见 [summary.json](results/summary.json) |
| [核心题面](public.jsonl) · [实测专项](lab/public.jsonl) · [十张原题图像](lab/inputs/) | 原题数据和实测派生的工程问题。专项的 images 顺序就是呈现顺序，文件路径相对于 lab/ |
| [SEM 图版](semraw/README.md) · [NAND 原数据](nand/README.md) · [BRAM](sramraw/README.md) | 数据资产、溯源、加工、局限与独立核验 |
| [原件准入](dataset/status.json) | 长鑫 SEM、GAA SRAM 及新结构 NAND 的目录与访客权限记录。仅在材料和口径确认后才能接入新一批题 |

1.0 的 72 道全部收据保留在原 ZIP。新版先完成 26 道核心，再增加 6 道直接读图和 4 道 FPGA 读回。all98.csv 为第一阶段台账，all108.csv 为本次最终台账。all108 中旧题的 passed 仅表示原先或新取得的严格判分，独立证据另看 replay.csv。每一列为空都有相应口径，勿把空分改为 0。完整 108 题合并通过率不成立。

## 复算

在解压得到的 XinBench2 目录执行。参考环境为 macOS arm64、Python 3.11。离线查分仅用标准库。完整的原图重读需要 Pillow，原始 FIG 的第二套解析用标准库，科学栈并非查分的必要条件。命令不会提交模型、联网、运行参评 Verilog 或下载外部依赖。

```sh
python3 -B release.py --verify
python3 -B publish.py --check
python3 -B archive/bind.py
python3 -B -m unittest discover -s tests
python3 -B verify_all.py --public
```

- 第一条核对文件集合及 SHA-256。第二条从原回执重算成绩、表格和 HTML。第三条从原 ZIP 内逐条重放文本编辑、核实仅调整时限、比对 5 份商业原始答卷。第四条做正负控制及重复提交防护测试。最后一条另验独立解法、实验数列、图像和原始题档，完整运行需 Pillow（验证环境 12.2.0）。可选 `python3 -B tests/ui.py` 用 Playwright 和本地 Chrome 检查桌面/移动筛选及原图链接。
- 如需在干净目录查看旧工程，先将 archive/XinBench-1.0.zip 解压到 XinBench2 的父目录，得到相邻的 XinBench。现有工作区已经有 1.0 时请保留原目录。离线存档验证无需手工解压。重跑 EDA 需要 1.0 文档中对应版本的 dram-bench、工具链和隔离客机，商业原判另需授权 Xcelium、IMC。附带的核验脚本能证明存档、答卷和结果的一致性，不能取代重新执行物理设计与商用仿真。只有模型测试显式命令会进入模型派发，归档内全部已有 ticket，正常复算不调用这些入口。

## 复原外部研究数据

公开版将 HBM-Power 两份实验表与 Jing Shi 六份 SEM 处理表改为上游获取，保留 SHA-256 和固定版本。题面、答卷和分数复算可直接离线使用。需要从八份原表重建试题时，在确认适用上游条款后执行以下命令。

```sh
python3 -B sources/restore.py --fetch
python3 -B verify_all.py
```

第二条比离线的 `--public` 多执行原表重建和独立的 SEM、SRAM 出题核对。脚本拒绝覆盖同名但哈希不符的文件。公开归档不打包后来恢复的外部表格。日志里的个人目录已替换，本次随附的 1.0 归档是脱敏公开版。原有请求票据、回执、题面、答案和原评分引擎保持原字节。第三方声明见 [来源说明](sources/README.md) 和 [1.0 许可目录](https://github.com/tohnee/XinBench/tree/main/XinBench/third_party)。

## 复用尚缺原判的答卷

在相邻目录还原 1.0 后，XinBench/portable/ 内已经包含冻结的 CVDP 题行、原始上下文、参考、隐藏测试、五题商业答卷与一题 SDRAM 答卷。可从该目录运行 `python3.12 -IBS export_env.py /path/to/new_directory`，目标目录必须尚不存在。它生成 6 套环境与独立的答卷文本。index.json 记录预期文件、实际提交路径和摘要，未安装或执行答卷。应从中只取 [本次五个商业 ID](commercial/summary.json)，核对 [原始答卷摘要](results/replay.csv)，有许可的隔离环境还须跑原始对照、原版商业判定及覆盖率检查，留存各阶段退出码和日志。缺工具或导出成功都不给原版分。任何答卷重放都不需要请求模型。

对于 SiliconBench，依据 [每题的原时限诊断和双种子说明](silicon/README.md) 选择可运行原脚本的机器。失败可在第一处确定错误退出。2001 和 9014 的第二个种子仍做物理验证，其余六题按原脚本在第二个种子省略物理步骤。扩时结果与原时限结果必须分别归档。

## 评测另一份答案

给受试方的独立 ZIP 只有试题、图像和说明。测评方保存每题**原始输出字符串**，每行 JSON 对象只含 id 和 answer 两项。例如空作答的字符串为 `{"id":"XB2-GAA-BIAS","answer":""}`。可以把两份答案按试卷分别存储，或用一个 JSONL 文件包含全部 36 行。重复、额外 ID 或非字符串答案被拒绝，缺题标为未知。仅凭输出文本不能证明题面、预算、工具使用与首次作答均符合协议，公开比较时须另保留独立运行凭据。

```sh
python3 -B score36.py /path/to/core_answers.jsonl /path/to/lab_answers.jsonl
python3 -B exam.py --score /path/to/core_answers.jsonl
python3 -B -m lab.score --score /path/to/lab_answers.jsonl
```

第一条命令对 36 道题一起评分，也能只传一个合并文件。输出按总卷、分卷、材料、隐藏决策分组，缺题时完整卷比例留空。后两条命令按卷独立查分。

36 道新增题的模型评测已完成。旧卷 0 次重发。请勿删除现有 ticket 或在原路径执行无锁重试。只读核验、独立答案查分与新模型计费运行是不同操作。若重新建立外部评测，请在独立受控环境只投递题面，并保持同一规则、原始分母和预算。

## 校验边界

交卷后审计发现，原零容差比较使用十进制减法，极端指数会下溢，可能把非零的 1e-2000000 当成零。保留冻结判分程序与原始分数。三个外部导入入口均由 [精确校验](exact_guard.py) 附加直接相等比较，完整回放同时核对原分和导入分。36 份实际答案均未受此边界影响。试卷 ZIP 从冻结内容重新导出，同时逐字节核对公开投影与每张图的哈希，额外字段或图像变更会阻止打包。

## 材料使用

本版不提供统一的上游再授权。科研原件的许可见各来源目录。FPGA 读回原 ZIP 因未见明确许可证，只保留于本机相邻的 private-xinbench/BRAM-original/，完整包提供哈希、冻结派生量和原作者下载方法。该读回原包未上传。原件取得时间、目录准入与缺口见报告。
