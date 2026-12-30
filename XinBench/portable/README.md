# CVDP 离线复核包

【已证实事实】2026-12-30 本机复核。两道 SRAM 理解题可单独使用本目录离线复跑，主路径加载原版 NVIDIA Repository。原生结果中移除每次不同的运行耗时后，余下字段全部一致。六个控制均与原记录相同。五道商业题仅完成静态检查，另有一道 SDRAM 题导出了原始环境。这六题本次均未执行答卷，没有新增仿真判分。

| 理解题尾号 | BLEU-2 | ROUGE-2 | 两项均严格大于 0.40 |
|---|---:|---:|---|
| 0017 | 0.47519096331149147 | 1 | 是 |
| 0021 | 0.9225597451607607 | 0.8648648648648649 | 是 |

每题都另测参考原文、空答和固定错误句。0021 的参考自比中 ROUGE-2 仍为 0.8648648648648649，原因是上游实现对相交二元组去重而分母保留重复。分数说明词面匹配，无法证明电路语义等价。

## 独立复跑

在本目录运行。可将整个目录复制到新位置，不需额外安装 Python 包、访问网络、密钥或相邻仓库。完整模式需 Apple Silicon macOS 及 CPython 3.12，已验证 3.12.1。目录需能创建临时文件夹。脚本不调用模型，QA 答案始终按普通字符串传入。

```sh
python3.12 -IBS replay.py
python3.12 -IBS selftest.py
python3 -IBS replay.py --lexical
```

- 主路径用压缩包中的原始代码和离线依赖实例化 `Repository(..., manage_network=False)`，调用 `Repository.sbj`，再用原函数取两项指标。留存 [full.json](full.json)。[qa](qa/) 中的答卷、原判分、三项控制均锁定。如相邻 XinBench 的 results 仍在，会额外核对原回执与当前 native.json。移走后 `live_crosscheck=false`，仍核对快照。
- `--lexical` 用固定源文件中的原方法和 NLTK 算法，省去框架初始化和平台二进制依赖。在 CPython 3.11.7 和 3.12.1 验证。该补充路径只验证评分方法，见 [lexical.json](lexical.json)。
- `selftest.py` 复制最小材料至独立临时目录，检查双路复算与控制一致、六个环境及七份隔离文本、目标目录冲突和答卷被改写时拒绝继续。它不执行任何 RTL 或测试平台提交。

## 固定来源与许可

- [NVIDIA CVDP v1.1.0 数据版本 5b807d9](https://huggingface.co/datasets/nvidia/cvdp-benchmark-dataset/tree/5b807d945f6a99aa645f7e43a64a2115e281b4bf) 的四个 split 各取所需原始 JSONL 行，共八行。保留参考、上下文与隐藏测试，只能用于复核，不能作考生输入。非代码按 CC BY 4.0，原始代码按 Apache-2.0，衍生作品另见 [LICENSE](dataset/LICENSE) 和 [NOTICE](dataset/NOTICE)。
- [NVlabs/cvdp_benchmark b78edfa](https://github.com/NVlabs/cvdp_benchmark/tree/b78edfa428e055dfd9795bb81e8e53792f603588) 保留 [完整原始包](vendor/cvdp_benchmark.tar.gz)、[原评分源码](vendor/nvidia/src/)、[Apache-2.0](vendor/nvidia/LICENSE)、[NOTICE](vendor/nvidia/NOTICE) 和上游依赖列表。QA 离线运行子集为 NLTK 3.9.1、PyYAML 6.0.2、python-dotenv 1.0.1、psutil 6.0.0 和 regex 2026.12.19。来自本机冻结环境，按已安装包的 RECORD 验证，许可见 [vendor/licenses](vendor/licenses/)。本包未携带商业 EDA、许可、容器或仿真工具链。
- [lock.json](lock.json) 记录 split 全文件长度与 SHA-256、八条原记录、题面和答卷散列、原始脚本与依赖归档散列。入口固定 lock 的 SHA-256。额外的 [code_answers.json](code_answers.json) 在读取时逐答检查散列。校验检测内容变化，没有作数字签名。
- 仅重建冻结材料时才需要原有镜像。先在原位置运行 `python3 -IBS freeze_inputs.py ../../dram-bench`，再运行 `python3 -IBS bundles.py --freeze`。已有文件若内容不同会拒绝覆盖。日常复核直接运行上述三个命令即可。

## 五道商业题静态检查

[诊断记录](diagnostic.json) 独立于计分。使用 [OSS CAD Suite 2026-10-30 的 darwin-arm64 版](https://github.com/YosysHQ/oss-cad-suite-build/releases/tag/2026-10-30) 中的 slang 12.1.0+42710c788。若已有这个版本，可运行下列命令。工具二进制需另外提供，脚本会锁定其 SHA-256。

```sh
python3 -IBS diagnose.py /path/to/oss-cad-suite/libexec/slang
```

逐个文件检查，固定 `--parse-only`。只放行本批实际出现的五种具体反引号指令行，拒绝其他宏及 include。禁止本地 include、嵌套深度上限 0、逐文件核对 include 依赖为空。用合法和缺标识符的小模块验证可接受与可拒绝。没有展开设计、链接 DUT、编译运行或计算覆盖率。

| 题号 | 单文件语法 | 原始验证条件 |
|---|---|---|
| agentic DRAM 0001 | 2 个文件无诊断，路径待核 | Icarus 对 RTL 做 direct 测试，还需 Xcelium 与 IMC 对验证平台查覆盖率，TARGET 为 81 |
| agentic DRAM 0004 | 无诊断 | Xcelium 与 IMC，TARGET 为 92 |
| SRAM 0024 | 无诊断 | Xcelium 与 IMC，TARGET 为 100 |
| SRAM 0026 | 无诊断 | Xcelium 正常运行及 BUG_0 至 BUG_3 四个注错变体 |
| SRAM 0028 | 无诊断 | Xcelium、cocotb 与断言检查 |

0001 回执使用两个文件的 basename，原始 patch 预留的是 `rtl/dramcntrl.sv` 和 `verif/dramcntrl_tb.sv`。模型收到的任务叙述使用 basename，未提供隐藏 patch 路径。保留其实际提交，不自动改名，不据此判负。其余两种题型中，agentic 0004 路径相符，三道 copilot 按预先指定的唯一槽位放置全文。不能用语法通过替代完整仿真。

## 六套环境导出与重判

```sh
python3.12 -IBS export_env.py fresh_export
```

输出目录必须尚不存在。导出器生成 `index.json` 文件清单、原始 NVIDIA 仓库 nv、离线 Python 子集 deps、Harbor 任务 harbor 和五套商业环境模板 commercial。所有考生文件另存于 quarantine，以 `.sv.txt` 结尾，不进入工作区。清单记录原始提交路径、期望路径和文件校验值。以下为后续在有授权的隔离系统内重判的步骤，本次只验证导出。

1. 在独立、无宿主敏感挂载、资源受限的沙箱内准备匹配版本的仿真工具。测试与评判器只读，锁定镜像、工具版本和随机种子记录。商业环境仅允许必要的授权服务连接。先在空工作区和已知错误模块上复验负对照。六个记录的代码目标槽位均为空，本包无法提供可通过的人类参考实现。
2. 非商业 SDRAM 的任务目录取自 index 中 kind 为 code 的 root，记为 BASE。原版 Harbor 转换器已生成测试与计划文件。确认沙箱后将隔离的全文按提交散列逐字写入 `BASE/environment/workspace/code/rtl/sdram_controller.sv`，使用与原验收环境匹配的 Icarus、pytest、cocotb。仅在该沙箱内按以下参数调用原验证器，BASE 和 LOG 取绝对路径。

   ```sh
   python3 "$BASE/tests/verifier.py" \
     --plan "$BASE/tests/.harbor_verifier_plan.json" \
     --code-root "$BASE/environment/workspace/code" \
     --tests-root "$BASE/tests" --log-dir "$LOG"
   ```

   要求验证器成功退出、commands.jsonl 非空、reward.json 的 reward 为 0 或 1。命令缺失、权限错误、依赖异常及无回执均单列环境问题。既有主评测中的 SDRAM 原判负，此处没有重跑。
3. 商业题保留上游原文和 `docker-compose.yml` 模板。核对 index 及提交路径后，只将路径符合约定的提交装入对应工作区。0001 先冻结路径映射规则再决定是否另做修正后诊断。由持有授权的隔离环境用 `nv/src/repository.py` 的 `restore_files`、`docker_cmd` 和 `obj_harness` 流程配置 `__VERIF_EDA_IMAGE__`、必要的 `__OSS_SIM_IMAGE__` 与许可证网络，挂载原 docs、rtl、verif、rundir、src。按原 Compose 服务和测试脚本运行所有分支，保留日志、退出码、覆盖报告与命令收据。若只具备 Icarus，0001 的 direct 分支仅能作局部诊断。缺少 Xcelium 时五题均保留未判状态。
