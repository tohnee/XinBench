# XinBench 的 FreePDK45 平面图形交卷与核验

本目录用于 `freepdk45.OpenRAM.cell_6t`、`freepdk45.OpenRAM.sense_amp`、`freepdk45.OpenRAM.write_driver`。模型只交平面矩形和文字。交卷器生成单顶层 GDSII，逐图形重读比对，然后运行原版规则和原版报告读取器。这里只提供离线本机检查，与官方交互式 MCP 设计流程、工具镜像和完整性能评分存在差异。

## 复现环境

从 XinBench 根目录运行。使用 Python 3.12 以上及 KLayout Python 库。若有相邻的 `../dram-bench/.venv/bin/python`，交卷器会在隔离模式下使用该解释器。KLayout 的 DRC/LVS 宏另需带 Ruby DSL 的原生 [KLayout CLI](https://www.klayout.de/build.html)。可用变量 `XIN_KLAYOUT` 指向其可执行文件，默认再搜索 PATH、系统应用目录和本地 `.tool/app/`。临时下载、解包的工具与对照输入保留在 `.tool/`，不作为模型成绩或项目发布资产。

案例及原始 Python 检查器只读引用同级工作区的以下文件。交卷器逐项检查 case.toml、原理图、PDK、检查器及规则的 SHA-256。

* `../dram-bench/vault/v3/icdata/tasks/freepdk45/OpenRAM/cases/<top>/`
* `../dram-bench/vault/v7/ic/benchmarking/eda/_scripts/{klayout_runner.py,geometry_runner.py}`
* 本目录 `pdk.toml` 的 `profiles.openram-physical` 指向 [OpenRAM 2f7b3866](https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/tech)。`resource/drc.lydrc` 和 `resource/lvs.lylvs` 对应同版本上游的 `freepdk45.lydrc` 和 `freepdk45.lylvs`，原始许可见 `LICENSE.openram`。

```sh
python3 -B layout/test_convert.py
python3 -B layout/convert.py freepdk45.OpenRAM.cell_6t answer.txt output-directory
```

每份不同提交使用单独的新目录。输入必须为一个 UTF-8 严格 JSON 对象。以下仅为传输测试数据，会触发物理不合格。

```json
{"rects":[[11,0,0,25,30]],"labels":[[11,0,0,"bl"]]}
```

坐标为整数 nm，矩形格式为层、左下 x、左下 y、右上 x、右上 y。绘制层限 1 到 29，文字只能在 9、11、13 直至 29 的奇数层。文字遵循 GDSII 可打印 ASCII 和长度限制。DBU 设为 0.5 nm，确保 2.5 nm 规则网格可表示。矩形和文字使用 datatype/texttype 0。交卷器保留重叠、重复、负坐标和离网输入，不进行吸附或补线。严禁在 JSON 中运行代码，模型交卷只经数据解析和图形 API。文件夹中生成的 Ruby 包装脚本只载入本地固定规则，写入运行完成标识和层名映射。

## 判定口径

* `validation.json` 记录交卷哈希、GDS 回读、工具版本、步骤状态和错误原因。合法交卷另生成 `layout.gds`。JSON 格式失败单独记 `transport_score=0`，原物理得分空缺。
* 原始 `artifact` 校验 GDS 文件、顶层、大小限制和非空图形。原始 `geometry_runner` 的独立轮廓检查与输入坐标包围盒交叉核对。面积和输入坐标网格诊断本身不代替原生验收。
* 原生 KLayout 批处理使用同一平面 GDS。DRC 要求完整的 157 个类别，不用豁免。LVS 比对原始 SPICE 和原生 xref，读取原始报告。完整运行会保留 `drc/` 和 `lvs/` 中的 `report.db`、`tool.log` 以及已生成的提取网表等。包装脚本含运行时临时路径，重放时由交卷器重建。
* 经确认的硬门失败计 0。工具缺失、运行失败或报告不完整不能据此认定设计失败。只有 DRC 和 LVS 都通过时才使用 LVS 数据库再跑原始几何检查。原任务还要求 Magic 寄生参数提取和 ngspice 电气性能验证，本交卷器不自行给出性能达标或成功分数。OpenRAM 本身的规则覆盖也不能替代流片签核。

## 本机核验环境

2026-12-30（UTC+8）使用 [KLayout 0.30.14 macOS ARM64 Tahoe 原生包](https://www.klayout.org/downloads/MacOS/ARM64/arm64ST-klayout-0.30.14-macOS-Tahoe-C32-1-qt5MP-RsysPsys.dmg) 和 Python 库 0.30.14。本地 DMG 的 SHA-256 为 `6bb2caa67b945e6f1b0a2b1ddf2f35dbfc8a84f9e9309e0b302a725a8cfe09e1`。CLI 的 SHA-256 为 `7b470b468ba9bac178bc2c932384c48b05754a4c8897d60bc36e5746d267c6a7`。无需挂载磁盘镜像，本机使用 7-Zip 解包，核对后还原 app 内 `Frameworks` 指向同一 app 的 `MacOS/{db_plugins,lay_plugins,pymod}` 的三个相对链接。

`test_convert.py` 涵盖三种顶层、非法交卷、空图、超界与原生物理核验。自造单 NMOS 对照具备两枚接触、9 个矩形、3 个标签，目的是区分规则合格和电路等价。该对照 DRC 零违规，LVS 对 6T 参考报告 `NoMatch`。测试不读取参考版图，也不向模型提供这些对照。

## 单独保存的后仿和评分

截至 2026-12-30 01:12 UTC+8，三份真实回执已经完成本机后仿。上一节 `convert.py` 的 `physical/validation.json` 仅保存物理阶段结果，`layout/post/<top>/summary.json` 另存最终检查、指标、质量得分及原始回执、GDS、物理验证文件的 SHA-256。交卷内容未作修复，工具仅在临时副本中按上游规则为端口设置别名，`ports/preparation-check.json` 记录几何不变。这里的 100 分制结果是本机原评分函数的输出，不能计作官方交互式排名。

| 顶层 | GDS 面积 µm² | 提取网络/总数 | MOS、R、C 元件数 | 后仿供电功率 µW | 本机原公式分数 |
|---|---:|---:|---:|---:|---:|
| cell_6t | 0.559625 | 7/7 | 6、32、42 | 6.83654 | 93.71019 |
| sense_amp | 3.72 | 10/10 | 11、59、73 | 5.43384 | 56.52830 |
| write_driver | 1.798 | 12/12 | 12、58、73 | 25.9167 | 83.31588 |

三题等权均值为 77.85145。三份原理图先独立仿真，24 个测量值均按存储精度与案例冻结基线一致。每份 GDS 运行两轮提取和后仿，逐题提取网表字节、标量测量和最终评分一致。以感放为例，判决下降延迟从原理图的 31.0132 ps 增至版图后的 61.7513 ps，供电功率从 2.9802 µW 增至 5.43384 µW。两项均进入原题得分，DRC、LVS 通过不保证高分。

[ICLayout-Bench](https://github.com/lizhangmai/ICLayout-Bench) 的 `MagicRCDocker.run`、`NgspiceDocker.run`、`parse_evaluation`、`score_layout` 直接从只读本地源码导入，哈希记录于 `post.py` 和 `summary.json`。脚本在进程内将 Docker 执行层替换为白名单本地子进程，把 `/workspace/support/` 映射到对应本地目录，不改原评测程序、原题参数或电路数值。Magic 8.3.701 使用上游 Dockerfile 所列的[源码发布包](https://github.com/RTimothyEdwards/magic/releases/tag/8.3.701)，本地无图形 Tcl 构建。工艺文件来自 [freepdk45-open-pdks 784b1a48](https://github.com/rjordans/freepdk45-open-pdks/blob/784b1a483a5f4de362d6f3629378de1199453f3c/freepdk45/libs.tech/magic/freepdk45.tech)，严格应用本目录 pdk.toml 的三处 VTG 和尺寸修订及原适配器的忽略层声明。四个 [OpenRAM 标称 MOS 模型](https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/models/tran_models/models_nom) 均来自同一锁定版本。提取脚本、日志、网表、ngspice 波形与原始测量输出分别在 `post/<top>/ports`、`rc`、`source_nominal`、`nominal` 中。

局限包括 macOS 原生环境与 Linux Docker 镜像存在差异，KLayout 0.30.14 与上游 Python 工具组 0.30.13 不同，Homebrew ngspice 47 与原镜像的定制构建未证明二进制等价。Magic 三份日志均提示导入时重设 lambda 网格，cell_6t 和 write_driver 各有一条 via1 小于提取规则预设的警告。原生 DRC、LVS、提取接口与电气要求均通过，保留全部警告，不把预测性 RC 仿真等同于制造实测。

### 执行和核对

在本机现有环境，以下前两条命令分别复核证据和在新目录重放后仿，第三条复核新结果。使用 `--out` 指定之前未使用的目录，避免覆盖既有收据。新环境先准备上述原始工作区、Python、KLayout、Tcl 8.6、ngspice 47、uv 和编译工具，可用 `sh layout/setup_post.sh` 在私有目录准备源码、辅助库和模型。

```sh
python3 -B layout/audit_post.py
python3 -B layout/post.py --out .tool/another-replay
python3 -B layout/audit_post.py .tool/another-replay
```

复核器重建 GDS 并逐字节比对，使用 KLayout 原生报告读取器重新核验 DRC、LVS、几何结果，再核验提取网表至后仿的传递、模型和波形摘要、日志量测、冻结基线以及原评分函数。工具校验不请求模型，不产生额外推理调用。
