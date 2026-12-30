# XinBench 2.0 公开版发布核对

2026-12-30 · [GitHub Release](https://github.com/tohnee/XinBench/releases/tag/v2.0.0)

## 下载和校验

下载三份 ZIP 及 [SHA256SUMS](https://github.com/tohnee/XinBench/releases/download/v2.0.0/SHA256SUMS) 后，可在下载目录执行 `shasum -a 256 -c SHA256SUMS`。只需要测评方资料时下载 2.0 包即可，其中 `archive/XinBench-1.0.zip` 与单独发布的 1.0 公开包逐字节相同。

| 资产 | 字节 | SHA-256 |
|---|---:|---|
| [2.0 公开复核包](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-2.0-Public.zip) | 67,713,436 | `7eda0c96ae587c2c257ba860ce79749ceb7867fd0b6c9057a834d716c089afd2` |
| [独立试卷](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-2.0-Exam36.zip) | 1,390,452 | `944c2bc98867c89a98bf3a5af2720ab318fe58f91d34d7953b490b296d5d055d` |
| [1.0 公开归档](https://github.com/tohnee/XinBench/releases/download/v2.0.0/XinBench-1.0-Public.zip) | 20,078,496 | `1117c476073d0de524672aff095c92e672758a7488115ce46440133129b4c1b6` |

GitHub 自动生成的源码压缩包采用不同的文件布局，上述校验值只适用于指定资产。仓库检出后可在两个子目录分别运行 `python3 -B release.py --verify` 对照各自的文件清单。检出文件需保持原始字节和换行符。

## 与本地研究档案的对应关系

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

## 来源恢复与复验

| 外部材料 | 恢复方式 | 校验范围 |
|---|---|---|
| HBM-Power 2 表、Jing Shi 6 表 | [restore.py](XinBench2/sources/restore.py) 读取固定提交及摘要 | 8 份重新获取的 CSV 逐项匹配。已用恢复文件从解压副本运行完整校验 |
| Magic 与 OpenRAM | [layout/restore.py](XinBench/layout/restore.py) 读取 5 个上游文件，按原配置应用变更 | 42 份支持文件逐一匹配 [external.json](XinBench/layout/external.json) |
| BRAM 读回原 ZIP | [原作者版本、文件摘要及测量口径](XinBench2/sramraw/README.md) | 保留派生事实、题目与原件核验脚本，原 ZIP 由使用者按上游条件获取 |
| 指定的长鑫 SEM、GAA SRAM、新结构 3D NAND | [官方登记和权限记录](XinBench2/dataset/status.json) | 本轮未获原件，没有基于这三套原件的模型实测分 |

公共分发保留输入来源、答案及评分器。查分和测试不发起模型请求。重跑物理工具、获取外部依赖和进行新一轮推理是独立操作。不要将包含参考答案的目录或仓库交给参评模型。
