# 可复核来源与加工记录

核查基准日为 2026 年 12 月 30 日，北京时间。每条来源有固定内容摘要，源论文及数据权利属于相应作者。公开版按原作者分别署名。Bath、ScienceDB、ESDED 与 Carinthia-S 对应材料的许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，具体改动见各项记录。OpenYield 的原表按[上游 Apache-2.0](OpenYield-LICENSE)保留。HBM-Power 和 Jing Shi 共 8 份来源 CSV 使用[固定地址下载与校验脚本](restore.py)，未打包原表。SEM-LICENSE 对应 Jing Shi 项目代码。各来源许可单独适用。

| 数据和证据 | 本地文件与派生方法 | 明确限制 |
|---|---|---|
| 严强，[YMTC 128 Layer 3D NAND Flash Single Event Effect Data](https://doi.org/10.57760/sciencedb.space.02792)，Science Data Bank V1，2025-05-12，CC BY 4.0 | [9 个图文件](../nand/README.md)及[2 个 SLC 补充文件](../nand/fullSLC/README.md)。总计 56,532,989 字节。按 FIG 嵌入数组解析图样、逐层错误数、电流随时间变化及单点错误图，核对官网 MD5，另记本地 SHA-256 | 被测器件辐照响应。两张位图的关系不能假定为时间演化。没有曝光量和位数分母时不估发生率。没有 NBS 的 125 度保持、P/E 循环或窗口电压 |
| Corinna Kofler 与 Vahidin Hasić，[Carinthia-S](https://doi.org/10.5281/zenodo.16895427)，2025-08-20，CC BY 4.0。[Jing Shi 处理数据](https://github.com/JShi12/sem-wafer-defects/tree/f47c564069af56c6e758c2927186cd904094222b/data/processed)和[仓库许可](SEM-LICENSE) | [6 个表](sem.json)，4,591 个图像 ID 的分组及分割记录。内含标签、专家掩膜量测、外部分割和分类输出。按图像 ID 对齐、过滤重复分区、生成队列和精度审计。LEAK 题故意构造待修复分区 | 复算用逐图衍生数据，不把 4,591 条记录表述为本地获取的 4,591 张原图。上游是同一生产层，类别 3 有 4,008 张。未获得长鑫电镜文件 |
| Shen 等，[ESDED](https://github.com/SJTU-YONGFU-RESEARCH-GRP/ESDED-Emerging-Semiconductor-Device-Electrical-Dataset/tree/1330af095a3ac240da9760a26cedd30acf44b798)，[数据论文](https://doi.org/10.1109/IEEEDATA.2026.3664034)，2026，[CC BY 4.0](gaa/LICENSE) | [GAA 子集](gaa.json)，核心题选用 6897955、8863391、10631393、10413891 四组共 14 条特征曲线，1,400 个点。原论文题名和 IEEE 页面逐条保留在 JSON。另两组文件未计入题量。按电压排序、对数变换、插值和取整，使用各论文原图坐标系 | 属于二次数字化。不同曲线不强行统一物理单位。芯片、晶体管、SRAM 电路三个层级分开报告 |
| [OpenYield](https://github.com/ShenShan123/OpenYield/tree/05f34cdb6840a72201be6339323ebac77c876b2d/size_optimization/openyield_v2/datasets) | [原表摘要](hardware.json)，6T 2,250 行，10T 3,701 行，valid_design 真值分别 1,946、3,190。按展示特征去重，源行号从 2 开始，sample_id 会重复。单题选择次序由散列固定 | 训练集里的仿真数据。不能声称真实 GAA SRAM 或未公开的流片留出 |
| [CMU SAFARI HBM-Power](https://github.com/CMU-SAFARI/HBM-Power/tree/4642c61f856cbd9d5d3f37d56214e5dbfa663703/data) | [原表摘要](hardware.json)，36 个芯片 ID，bank group 19,656 样本，末 60 次的 IDD 下中位数用于监测题。bank offset 表只作补充查阅 | 实测电流读数。芯片分组六个一组为题设，不能解释为厂家批次 |
| [NVIDIA CVDP](https://github.com/NVlabs/cvdp_benchmark/tree/b78edfa428e055dfd9795bb81e8e53792f603588) 1.1.0 及 SiliconBench | 原始题面、原始回执、参考摘要与既有判分归档在 [1.0 原包](../archive/XinBench-1.0.zip)。[13 个复判条目](../results/replay.csv)逐个引用证据，原始哈希见 [排除清单](../archive/exclusions.json) | 本地重放所用环境、对照与时限分开列明。商业工具无法运行时独立证据不记官方分 |

## 实测专项的原始材料

- [Bath 科研档案 00726](https://researchdata.bath.ac.uk/726/) 与 [00696](https://researchdata.bath.ac.uk/696/)，共 94 份 TIFF。专项直接用 00726 的 10 张图，提供 [归档文件、原图哈希与论文标注](../semraw/README.md)。氮化物纳米结构图版可用于测量和定位，长鑫产线的缺陷类别、设备和抽样分布不能从中推断。
- [Salami 等的 BRAM 读回](https://github.com/behzadsalami/FPGA-BRAMs-Undervoltig-Study/tree/56b34b8b25097fbe9cbcf58b279a218d37e5362c)，14 个读回文件及 2 份 ODS。[逐文件复算与限制](../sramraw/README.md)。两块可用 FPGA 的板级低压读回没有 GAA SRAM 的电路级静态噪声容限。
- [专项评分和图像加载规范](../lab/README.md) 规定 6 道图像与 4 道读回题的边界。只用题包中的输入口径做比较。

## 按指定原件核查

[长鑫 SEM](https://nbsdc.cn/general/dataDetail?id=687cedcd195d26269b0d2630&type=1)、[8 英寸 GAA SRAM](https://nbsdc.cn/general/dataDetail?id=6a15c38ef175604afc64c641&type=1)、[新结构 3D NAND 阵列](https://nbsdc.cn/general/dataDetail?id=694c0e15195d261fbbe14dd0&type=1) 的登记字段均为完全共享。访客在文件目录中分别打开 label.csv、17号die-保持噪声容限.csv、125度保持特性 ERS态.csv，页面提示“暂无权限，请先注册或登录”。每组只抽取 1 个代表文件测试访问，不能据此推断注册后一定可以取得全部数据。[现场记录](../dataset/status.json) 带访问时间、文件树和登记 ID。目录标记不构成原始数值的证明。

本地若有授权原件，先按 [清单](../dataset/manifest.json) 解包。使用 Python 3.11 与 Pillow 运行下列检查，可按需只给一个目录。SEM 目录下应有 images 和 label.csv，GAA 指向 2-原始数据，NAND 指向电学性能。脚本本地读取、比对名称与字节、检查 CSV 结构、图像有效性和重复文件。在确认第一行为表头时才加 --declare-header。上游未在文件清单中提供单件官方摘要，字节相同不证明来源。实测原件还须审查标注字典、die 与测试模式、偏置条件、单位、重复扫点或失效编码。不能把结构检查计为成功评分。

```sh
python3 -B dataset/inspect_local.py --sem /path/to/sem --gaa /path/to/gaa --nand /path/to/nand
```

导入后，SEM 依近重复图像和工艺组隔离测试，需有稀有类别、正常片与误报成本。GAA 以单个裸片的三种操作整体隔离，位线扫描不能随机拆分。仅有三个 die 时只报逐 die 表现，禁止推断量产良率。NAND 对 ERS 与 PGM 同条件配对，分别处理删失和重复观测，未取得母片或器件标识时不声称跨片泛化。以上为原件到位后的方案，本版没有生成这三组的模型请求。
