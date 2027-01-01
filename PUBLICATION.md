# XinBench 公开发布核对

## 5.0.0 · 存储芯片工程实测与压力诊断

[Release](https://github.com/tohnee/XinBench/releases/tag/v5.0.0) · [核分说明](output/XinBench-5.0/README.md) · [压力诊断](output/XinBench-5.0/压力诊断.md) · [校验表](https://github.com/tohnee/XinBench/releases/download/v5.0.0/SHA256SUMS)

5.0 主集冻结 100 个不同题面，两模型两种模式共 400 个位置。复用 151 个已有判决，新增 248 个正式判决，保留 1 个历史缺卷。公开 58 个完整输入。受限原件、剩余题面、私有留出、控制答卷、原始响应及凭据未打包。

下载 Release 全部附件后，可在同一目录执行 `shasum -a 256 -c SHA256SUMS`。在公开工程包内执行 `python3 -BS publication/verify5.py`，或在核分包内依次运行 `python3 -BS verify.py` 和 `python3 -BS verify_extended.py`。全部命令只做离线检查。执行 `python3 -BS publication/package5.py ../dist-v5` 可用清单中的文件重新生成附件，输出目录须为空。不同压缩库可能产生不同的 ZIP 字节，文件级核验用包内清单。

4.0.1 标签及其发布附件不变。当前分支的 4.0 校验表只同步了根 README 与 .gitignore 的新摘要。5.0 的独立工程包按 v5 清单打包，含两份已公开的 HBM-Power 历史聚合表，历史版本的完整归档请从对应标签下载。

| 资产 | 字节 | SHA-256 |
|---|---:|---|
| [XinBench-5.0-Astra63-Max.csv](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Astra63-Max.csv) | 58,439 | `99a6d1930dd7c7aa64f1c20e7a882a5f3ccc9d3cf5eca0f4f42eeb9be8306833` |
| [XinBench-5.0-Catalog100.csv](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Catalog100.csv) | 20,758 | `6d40f36e2be2a4cf3b9e867d369dca92abf923d36968058936b3503e7b305cdc` |
| [XinBench-5.0-Dashboard.html](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Dashboard.html) | 52,269 | `fb8a1e61505de6b76f724c5ae1d841005363cb2277078fd92641a2849e80069c` |
| [XinBench-5.0-GLM54-Max.csv](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-GLM54-Max.csv) | 58,513 | `9e8253980f3ae3545947c98fe1a7c85f8be39789f3af07370993cffe21beac5b` |
| [XinBench-5.0-Leaderboard.csv](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Leaderboard.csv) | 247 | `ca8d2858e7a0d56309a5a118b24484bc673c0bcf8df2879f856bdab94060135a` |
| [XinBench-5.0-Public.zip](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Public.zip) | 796,912 | `3f08218340358463037030efd80295b67e479d2974768ca06b49e3878d4ea7e0` |
| [XinBench-5.0-Questions58.html](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Questions58.html) | 150,163 | `3488071cfd14218ee2a8c92a6476e44caa96a4a4d91c280f2b73f7c0a03d06ba` |
| [XinBench-5.0-Questions58.jsonl](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Questions58.jsonl) | 138,734 | `2983bc9130123122bf518ea694bf9926621eee0829ac39ad85097585a9aaad50` |
| [XinBench-5.0-Report.md](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Report.md) | 6,135 | `4b5acd87f1c5c41b2fcc327da7ca1537ff467fb1417552d8982199593226c30f` |
| [XinBench-5.0-Results.zip](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Results.zip) | 329,224 | `82c7bd1bf3f21ad80c6141ccb15697841d128417dcc1110f740bf43c4ac04a0a` |
| [XinBench-5.0-Stress.md](https://github.com/tohnee/XinBench/releases/download/v5.0.0/XinBench-5.0-Stress.md) | 4,206 | `4f4fe988d4ad1f0af6135d3e9014eb02f694245cef58628527d0c90046de20e8` |

## 4.0.1 · GLM-5.4 Max 双模式实测与六模型看板

[Release v4.0.1](https://github.com/tohnee/XinBench/releases/tag/v4.0.1) · [版本双榜](https://github.com/tohnee/XinBench/blob/v4.0.1/output/XinBench-4.0/排行榜.md) · [GLM 明细](https://github.com/tohnee/XinBench/blob/v4.0.1/output/XinBench-4.0/GLM实测.md) · [题库盘点](https://github.com/tohnee/XinBench/blob/v4.0.1/output/XinBench-4.0/题库盘点.md)

核分时间 2026-12-31T08:41:54+08:00。GLM 主榜闭卷 16/25，受限 Agent 19/25，独立压力组均为 1/2。54 个位置含 7 份复用闭卷和 47 份新测记录。六模型主榜已定 101/300，压力组已定 8/24，另有 203 个未发送、12 个隔离。未在发布过程中请求模型，未调整题面、冻结判分器或主榜预算。

| 发布资产 | 字节 | SHA-256 |
|---|---:|---|
| [XinBench-4.0.1-Public.zip](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Public.zip) | 916,047 | `7b057805d003cbd35e4acf9f0e14ef55cf1cce3fc5d67e86b522732cafb7c3f2` |
| [XinBench-4.0.1-Dashboard.html](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Dashboard.html) | 338,385 | `0820e6a73810d9aa381bd16b42dfb6d3d139ea568b5e0f6ff38b03221b227b83` |
| [XinBench-4.0.1-Leaderboard.csv](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Leaderboard.csv) | 1,556 | `1d5febf913dfbe4edc4780934328b63fd7c76a5bca00f8261b95ff3790d452f7` |
| [XinBench-4.0.1-GLM54-Max.csv](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-GLM54-Max.csv) | 2,634 | `81e7cbb8faa4efd37330dbc07f7f49d88afa5acb8457944269a549ca531037eb` |
| [XinBench-4.0.1-Astra63-Max.csv](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Astra63-Max.csv) | 2,712 | `ddbd1b877eba22d9909e7d5c723d642fb224ce9fbfd18fa1cdc580fce972a77b` |
| [XinBench-4.0.1-Inventory.csv](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Inventory.csv) | 727 | `a2af2ee75ddf69cb8e09a59e2c2165d96e3102c57d4e7d0233936cbe4a0bda52` |
| [XinBench-4.0.1-Samples7.zip](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-Samples7.zip) | 21,860 | `4b438f1fad93709ea0a451cbc039c5c9e3d012ad48e87a1c1e6ed662ae46d2db` |
| [XinBench-4.0.1-GLM54-Max.zip](https://github.com/tohnee/XinBench/releases/download/v4.0.1/XinBench-4.0.1-GLM54-Max.zip) | 42,079 | `37067e515a48fc9e8206eee436a0887a85083494f0dd9ffecafb1fe17c578ae8` |
| [SHA256SUMS](https://github.com/tohnee/XinBench/releases/download/v4.0.1/SHA256SUMS) | 761 | `9a2e0da099fcf19f8e63b6ddc91c8b7be1e0d6eb47cb9e43c38108c69cba395a` |

下载资产与 `SHA256SUMS` 到同一目录后，用 `shasum -a 256 -c SHA256SUMS` 检查整套文件。公开包在根目录解压后可运行 `python3 -BS publication/verify4.py` 及 `python3 -BS publication/inventory4.py`。清单沿用 4.0 系列文件名。完整包内看板使用相对文件链接，单文件看板内嵌图表与数据，页脚材料链接指向固定版本。单独的 GLM 包有 27 组配对、两张逐题表和 47 条脱敏收据。

4.0.1 专用资产不含受限原始数据、私有留出样本及划分、原始模型答卷和认证信息。公开仓库含历代材料，GitHub 自动生成的仓库源码存档与本版专用 Public.zip 范围不同。评测代码含部分开发参考和求解器。请遵循[各来源许可](https://github.com/tohnee/XinBench/blob/v4.0.1/XinBench4/NOTICE.md)，特别是 [DRAM-Bench 的派生使用条款](https://github.com/tohnee/XinBench/blob/v4.0.1/XinBench4/extensions/control_data/licenses/DRAM-Bench.txt)。公开版支持离线复算，复跑全部工程终验还需授权材料和工具链。

## 4.0 · 六模型分榜与 Astra Max 实测

2026 年 12 月 31 日 · [Release v4.0.0](https://github.com/tohnee/XinBench/releases/tag/v4.0.0) · [README](README.md) · [六模型双榜](output/XinBench-4.0/排行榜.md) · [实测报告](output/XinBench-4.0/实测报告.md)

首发版本的 [原始双榜](https://github.com/tohnee/XinBench/blob/v4.0.0/output/XinBench-4.0/排行榜.md) 截止于补测前。4.0 公开包以固定版本的源码、冻结判分器和脱敏证据为准。主集为 25 题，追加压力组 2 题单列。闭卷首轮与历史补测分开。六个模型的任务状态共 324 行，已定 62 个，未发送 246 个，隔离 16 个。缺测不会换算为错误答案。此次发布没有额外发起模型请求。

| 发布资产 | 字节 | SHA-256 |
|---|---:|---|
| [XinBench-4.0-Public.zip](https://github.com/tohnee/XinBench/releases/download/v4.0.0/XinBench-4.0-Public.zip) | 866,799 | `aa0d273dce0e6f383179cc2089a9553477c1f46bd72ec1c9b571d96867e442da` |
| [XinBench-4.0-Dashboard.html](https://github.com/tohnee/XinBench/releases/download/v4.0.0/XinBench-4.0-Dashboard.html) | 333,476 | `f0b3229c98d1099be3987a1a7e4e895feb6882ab71d86420db972a0523bc2533` |
| [XinBench-4.0-Leaderboard.csv](https://github.com/tohnee/XinBench/releases/download/v4.0.0/XinBench-4.0-Leaderboard.csv) | 1,469 | `1fca5c06f06afca46da99baf5b9a7f67db74c56494bd2d8b930c0366440eb057` |
| [XinBench-4.0-Astra63-Max.csv](https://github.com/tohnee/XinBench/releases/download/v4.0.0/XinBench-4.0-Astra63-Max.csv) | 2,712 | `ddbd1b877eba22d9909e7d5c723d642fb224ce9fbfd18fa1cdc580fce972a77b` |
| [XinBench-4.0-Samples7.zip](https://github.com/tohnee/XinBench/releases/download/v4.0.0/XinBench-4.0-Samples7.zip) | 20,499 | `1d1530fd94f010139073cb35c3e9865e9163391c5c31055c9e26ca52c344d390` |

- [SHA256SUMS](https://github.com/tohnee/XinBench/releases/download/v4.0.0/SHA256SUMS) 校验上述五项资产。将它们放在同一目录，运行 `shasum -a 256 -c SHA256SUMS`。
- Public.zip 只含本版公开载荷、README、忽略规则、核对程序与[文件级摘要](publication/XinBench-4.0.sha256)。自动生成的仓库源码包还包含历史版本。解压后运行 `python3 -BS publication/verify4.py` 即可离线校验文件、独立输入、首轮、补测、原判位置、模式配对和样例指纹。
- Dashboard.html 可在浏览器离线交互，底部明细链接指向该版本的 GitHub 文件。公开包中的看板链接指向包内文件。Leaderboard.csv 包含六模型的 12 条模式汇总，未测组的得分与百分比为空。Astra63-Max.csv 含 27 行，独立列示历史补测及超预算功能诊断。
- Samples7.zip 提供 5 道主集样例和 2 道压力题。题面经冻结摘要校验，样例不代表完整主集。第三方适用条款见 [NOTICE](XinBench4/NOTICE.md)。
- 评测端本地快照的五个判分适配器保持原始字节。公开版将实测分组、题面配置和物理设计元数据外置，精简账户与会话信息。原运行快照中的辅助脚本审计与公开文件级摘要分列。实测预处理与版图还原在临时副本中做过比对。私有留出集、许可受限原件、授权试卷、模型答卷及认证材料不分发。完整复验需具备相应本地材料。
- 实测发生在发布前。离线重建结果不能代表重新测量模型能力。校验程序不会访问外部 API。

---

## 3.0 · 闭卷与受限 Agent

2026 年 12 月 30 日 · [Release v3.0.0](https://github.com/tohnee/XinBench/releases/tag/v3.0.0) · [Astra Max 实测报告](XinBench3/报告.md) · [逐条件账本](XinBench3/results/ledger.csv)

[完整包](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Astra63-Max.zip) 包含 661 个文件，解压后与恢复历史归档后的仓库 `XinBench3/` 对应。目录中有 660 个载荷文件和文件级 SHA256SUMS，包含 2.0 与 1.0 历史公开归档。归档内的 2.0 ZIP 与 v2.0.0 公开资产摘要一致。版本 1.0、2.0 的历史题面、判分和答卷保持不变。

| 发布资产 | 字节 | SHA-256 |
|---|---:|---|
| [XinBench-3.0-Astra63-Max.zip](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Astra63-Max.zip) | 68,790,187 | `b280aaf58e4929dac7fcef1aa4305a8059d9b2b4f0b5e16962a9579addb9e0e1` |
| [XinBench-3.0-Exam22.zip](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Exam22.zip) | 32,760 | `a22cd230487b84f8cc2dd2baa3ef7a58614bde937e20a98c453f8abe1e2452b8` |
| [XinBench-3.0-Replay.txt](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Replay.txt) | 3,884 | `07855d1fb823713c5109a1f5b086817a6e42063c9246177cbc5ca3228d7624d9` |
| [XinBench-3.0-Results.csv](https://github.com/tohnee/XinBench/releases/download/v3.0.0/XinBench-3.0-Results.csv) | 10,333 | `09ba81ec337bf0af29f357e7ab4aba99d32625fbe86731de89f6bcbb8d2828b0` |

Git 检出以 `XinBench2/` 中的全部 493 个文件配合 [ZIP 原始顺序、时间戳、属性和哈希](publication/zip-metadata.json) 保存历史归档。执行 `python3 -B publication/restore.py` 可在本地恢复 `XinBench3/archive/XinBench-2.0-Public.zip`。每个源文件都经过核对，仅在压缩包的 SHA-256 与官方资产完全一致时才写入。若 zlib 版本造成差异，另有 `--fetch` 选项可下载原件。直接下载 3.0 完整包可省略此步。

将上表四个文件和 [SHA256SUMS](https://github.com/tohnee/XinBench/releases/download/v3.0.0/SHA256SUMS) 放入同一目录，执行 `shasum -a 256 -c SHA256SUMS`。GitHub 自动生成的仓库源码包与上述资产的文件布局不同。复验命令见 [3.0 使用说明](XinBench3/README.md)。

- **独立试卷**　Exam22 中主榜 16 题、压力组 6 题分别附协议。题面与冻结摘要一致。评测方在独立进程中执行公开试验并保管留出数据。
- **成绩表**　Results.csv 将 [主榜配对表](XinBench3/results/paired.csv) 与 [压力组配对表](XinBench3/stress/results/paired.csv) 按行连接，增加 `cohort` 区分 main 和 stress。各模式的 `*_passed` 是正式判定，`*_engineering_answer_only` 和 `*_issues` 来自对应组的 sensitivity.csv。超预算方案的工程判定单列，不据此改分。
- **运行凭据**　每个模式每题独立派发，44 个线程和回合，旧题无新增派发。CLI 记录两次流中断重试提示，未重复启动正式回合。包内只有最终答案、候选与工具反馈、必要的运行元数据和计数。模型名称和强度以客户端记录为准。正式作答之外的通信校准不计分。
- **复验**　Replay.txt 记录两个 ZIP 的独立解压、清单核验及离线重放。发布前还在 Git 工作副本对主榜和压力组分别运行了 `analysis.py --check`。重新评分不请求模型。

### 3.0 材料范围

[OpenRAM 固定提交](https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/models) 中的六张 VTG 卡保留原始内容，按工艺角命名，随附 [模型目录 Apache 2.0 文本](XinBench3/analog/models/APACHE-LICENSE-2.0.txt)、[项目 BSD 3-Clause 文本](XinBench3/analog/models/LICENSE) 和 [原始地址、Git blob 与摘要](XinBench3/analog/models/index.json)。3.0 的电路网表嵌入同一批卡。1.0 物理设计依赖仍沿用原恢复方式。两个填充任务复用 1.0 阶段生成的 [GDS](XinBench3/layout/README.md)，使用研究者自定的几何规则。

[BRAM、NAND 与 HBM 题](XinBench3/fab/README.md) 及 [新增 HBM2 压力题](XinBench3/stress/lot/README.md) 使用实测材料派生的统计量。保留来源、处理方式和文件摘要。3.0 未加入受限原包、商业软件、厂内工单或新的工艺授权。第三方条款按来源分别保留。

---

## 2.0 公开版发布核对

2026-12-30 · [GitHub Release](https://github.com/tohnee/XinBench/releases/tag/v2.0.0)

### 下载和校验

下载三份 ZIP 及 [SHA256SUMS](https://github.com/tohnee/XinBench/releases/download/v2.0.0/SHA256SUMS) 后，可在下载目录执行 `shasum -a 256 -c SHA256SUMS`。只需要测评方资料时下载 2.0 包即可，其中 `archive/XinBench-1.0.zip` 与单独发布的 1.0 公开包逐字节相同。

| 资产 | 字节 | SHA-256 |
|---|---:|---|
| [2.0 公开复核包](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-2.0-Public.zip) | 67,713,436 | `7eda0c96ae587c2c257ba860ce79749ceb7867fd0b6c9057a834d716c089afd2` |
| [独立试卷](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-2.0-Exam36.zip) | 1,390,452 | `944c2bc98867c89a98bf3a5af2720ab318fe58f91d34d7953b490b296d5d055d` |
| [1.0 公开归档](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-1.0-Public.zip) | 20,078,496 | `1117c476073d0de524672aff095c92e672758a7488115ce46440133129b4c1b6` |

GitHub 自动生成的源码压缩包采用不同的文件布局，上述校验值只适用于指定资产。仓库检出后可在两个子目录分别运行 `python3 -B release.py --verify` 对照各自的文件清单。检出文件需保持原始字节和换行符。

### 与本地研究档案的对应关系

| 核对项 | 结果 |
|---|---|
| 1.0 原始请求票据与回执 | 72 对，发布副本与原件逐字节相同。1 个客户端协议错误仍为缺测 |
| 2.0 新增票据与回执 | 36 对，逐字节相同。无旧题模型重发 |
| 题面、参考及判据 | 两版共 24 组 questions.json 和 key.json 均逐字节相同。冻结引擎未改动 |
| 旧题复核 | 8 份 SiliconBench 与 5 份商业题答卷，沿用原题 ID、答案摘要及判分状态。45 个执行记录单列 |
| 本机路径 | 本地用户目录改为通用路径。保留判分数值和停止阶段，重算相关日志、报告及归档的校验值 |
| 1.0 公开归档 | 655 个文件及校验清单。补录 [28 份许可和声明](XinBench/third_party/README.md)、依赖恢复脚本及公开版说明 |
| 2.0 公开归档 | 492 个文件及校验清单。历史压缩包改用 1.0 公开归档，校验入口按该包绑定 |
| 独立试卷 | 36 道题，10 张输入图，含说明共 13 个文件。与原独立试卷哈希相同 |

原研究快照仅供来源追溯，1.0 原 ZIP 的 SHA-256 为 `9716cade93749baf4b7e5aa4d1dffd35a6dfc08ec43f20c85b7c820e57c65e6b`，2.0 原 ZIP 为 `e9d146b783a3d8128eae02df3c6609b73bf55007b07c393af9f8a9d912707c68`。公开版保留各次模拟器的判定证据，不包含运行时缓存、凭据和临时虚拟机。

### 来源恢复与复验

| 外部材料 | 恢复方式 | 校验范围 |
|---|---|---|
| HBM-Power 2 表、Jing Shi 6 表 | [restore.py](XinBench2/sources/restore.py) 读取固定提交及摘要 | 8 份重新获取的 CSV 逐项匹配。已用恢复文件从解压副本运行完整校验 |
| Magic 与 OpenRAM | [layout/restore.py](XinBench/layout/restore.py) 读取 5 个上游文件，按原配置应用变更 | 42 份支持文件逐一匹配 [external.json](XinBench/layout/external.json) |
| BRAM 读回原 ZIP | [原作者版本、文件摘要及测量口径](XinBench2/sramraw/README.md) | 保留派生事实、题目与原件核验脚本，原 ZIP 由使用者按上游条件获取 |
| 指定的长鑫 SEM、GAA SRAM、新结构 3D NAND | [官方登记和权限记录](XinBench2/dataset/status.json) | 本轮未获原件，没有基于这三套原件的模型实测分 |

公共分发保留输入来源、答案及评分器。查分和测试不发起模型请求。重跑物理工具、获取外部依赖和进行新一轮推理是独立操作。不要将包含参考答案的目录或仓库交给参评模型。
