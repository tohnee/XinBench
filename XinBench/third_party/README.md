# XinBench 引用的上游许可与来源

2026-12-30 核对。范围是 XinBench 1.0 中 19 道外部题和相应工具。此目录只提供许可、上游声明和来源索引，不含题目、答案、设计、工艺模型或工具二进制。各组件沿用各自许可。上层项目的许可只授予其自有部分。

[sources.json](sources.json) 对 28 份未改动的文本逐项列出相对路径、固定来源链接、字节数和 SHA-256。标为 `direct` 的 8 份直接取自固定上游版本。标为 `archive` 的 20 份来自核验用的 1.0 归档，`member` 指出归档路径，`!/` 指嵌套压缩包的内部路径。材料的发布范围应以实际发布清单为准。本目录不对未列出的数据集、第三方依赖和用户另行下载的工艺资料作授权声明。

## ICLayout-Bench 和 OpenRAM

| 本目录文件 | 来源与适用范围 |
|---|---|
| [ICLayout/LICENSE](ICLayout/LICENSE) | [数据集 f4eaa1d](https://huggingface.co/datasets/lizhangmai/ICLayout-Bench/tree/f4eaa1dbae749edfa234721822cfa184ec029f78) 的项目原创元数据与支持材料。此 MIT 文本与 [评测器 1f11ef9](https://github.com/lizhangmai/ICLayout-Bench/tree/1f11ef9109a191ef121a2a6ac168eb86b7c4fd75) 根许可逐字相同。 |
| [OpenRAM/LICENSE](ICLayout/OpenRAM/LICENSE) 和 [OpenRAM/NOTICE](ICLayout/OpenRAM/NOTICE) | [三题合集](https://huggingface.co/datasets/lizhangmai/ICLayout-Bench/tree/f4eaa1dbae749edfa234721822cfa184ec029f78/tasks/freepdk45/OpenRAM) 的完整许可与修改记录。随题发布时，保留在 `tasks/freepdk45/OpenRAM/` 层级或为读者提供指向此处的明确对应关系。 |
| [OpenRAM-1.2.50/LICENSE](ICLayout/OpenRAM-1.2.50/LICENSE) | [OpenRAM 2f7b386](https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577) 的 BSD-3-Clause 根许可，含原版权和免责声明。1.0 的 `layout/LICENSE.openram` 与之相同。 |
| [FreePDK45/LICENSE](ICLayout/FreePDK45/LICENSE) | [freepdk45-open-pdks 784b1a4](https://github.com/rjordans/freepdk45-open-pdks/tree/784b1a483a5f4de362d6f3629378de1199453f3c) 的 Apache-2.0 根许可。其 README 说明材料汇集自多个来源，各目录和原始文件声明需分别核查。 |

* `cell_6t`、`write_driver` 两个 SPICE 电路取自 [OpenRAM Release 1.0](https://github.com/VLSIDA/OpenRAM/tree/f48272bde6138945f262a11e754c6f85093edd0c)，适用 GPL-3.0。`sense_amp` 电路取自 1.2.50，适用 BSD-3-Clause。若分发前两个电路，须保留对应许可、声明、可修改源文件以及适用的修改说明。若只需结果，可让使用者按上游版本自行获取。不能只附根 MIT 或后来版本的 BSD。
* 上游参考版图也分版本。`cell_6t` 参考版图适用 GPL-3.0。`write_driver` 参考版图以 1.2.50 版本为基础更改了使能端口名，`sense_amp` 的参考版图经选取和调整，详见上游 NOTICE。这些修改由上游说明，不能据此认定 XinBench 作答生成的版图就是上游参考资产。
* XinBench 在原题之外加入 JSON 几何传输、转 GDS 和本机仿真适配，记录本地工具版本和测量。上游 NOTICE 单独排除了外部工艺资料的概括授权。本公开版已将 `layout/post/*/tech/freepdk45.tech`、`layout/post/*/rc/support/freepdk45.tech` 及 `layout/post/**/*.inc` 从直接分发范围剥离，使用 [layout/restore.py](../layout/restore.py) 按固定版本、SHA-256 和 `pdk.toml` 本地恢复。原始 Magic 文件有独立版权，适配副本还有 VTG、尺寸和层处理修改。OpenRAM 模型与本地 KLayout 规则也应逐项核对来源。仅凭顶层许可证不能推定所有外部 PDK 资源均已获许可。

## SiliconBench

[HKUST SiliconBench 00013f9](https://github.com/hkust-zhiyao/SiliconBench/tree/00013f96c553e33902b1dfb569c1933facf8bf05) 的 README 明确每题沿用其上游工程许可。以下按各题 `tests/private/provenance.json` 和文件头整理。本目录下 `SiliconBench/case_*/` 保留该题公开工程里的许可路径后缀。八题均配有 `pdk/LICENSE.IHP`，即该题随附 IHP 部分的 Apache-2.0 文本。

| 题号 | 项目与适用许可 |
|---|---|
| 2001 | [Ibex](https://github.com/lowRISC/ibex/tree/1b29dae8866e6c0f0a3cd9dead53a77b4f45e357)，[Apache-2.0](SiliconBench/case_2001/LICENSE)。Cheshire 的 `tc_sram.sv` 另有 ETH Zurich 与 University of Bologna 版权及 SHL-0.51 声明。[SHL 标准文本](SiliconBench/SHL-0.51.txt) 取自 SPDX v3.26.0。 |
| 9014 | [BlackParrot](https://github.com/black-parrot/black-parrot/tree/22548483723c98fcadcabe0dd232645876fa7dc1)，[BSD-3-Clause](SiliconBench/case_9014/LICENSE)。保留原有版权与免责声明。 |
| 23010 | [NVDLA](https://github.com/nvdla/hw/tree/8e06b1b9d85aab65b40d43d08eec5ea4681ff715)，[NVIDIA Open NVDLA License and Agreement v1.0](SiliconBench/case_23010/code/LICENSE)。再分发时提供完整协议，保留相关版权、专利、商标和归属信息，显著注明所作改动。 |
| 23013、23014 | [Vortex](https://github.com/vortexgpgpu/vortex/tree/90a626217597099e2667b1bf3395c70b1965c1e)，[23013](SiliconBench/case_23013/code/LICENSE) 及 [23014](SiliconBench/case_23014/code/LICENSE) 均为 Apache-2.0。 |
| 25010、25017 | [Snitch 0fb308e](https://github.com/pulp-platform/snitch/tree/0fb308e47fc21c72f782a95438808e68aa016c35)。原题带有 [根 Apache-2.0](SiliconBench/Snitch/LICENSE)，硬件子树另有 [hw/LICENSE](SiliconBench/Snitch/hw/LICENSE)，即 SHL-0.51。该版本允许受让人选择适用 Apache-2.0，原文件版权及许可标识仍应保留。 |
| 25018 | [Caliptra](https://github.com/chipsalliance/caliptra-rtl/tree/a2192d99327a94ade30929315a94fe28bba598df)，[Apache-2.0](SiliconBench/case_25018/code/LICENSE)。`sha512_core.v`、`sha512_h_constants.v`、`sha512_k_constants.v`、`sha512_w_mem.v` 的 BSD-2-Clause 全文和版权在各源文件头内，分发相关文件时保留。 |

XinBench 从公开工程选取文本片段并规定 JSON 交卷。原始判分脚本与仅在临时副本加长超时的运行分开记录。任何另行发布的修改版源码应在文件内显著标明具体改动。若无法把许可和来源对应到摘录或补丁，应保留题号和摘要，通过上游固定版本恢复原文。

## NVIDIA CVDP

| 本目录文件 | 固定来源与范围 |
|---|---|
| [数据集 LICENSE](CVDP/dataset/LICENSE)、[NOTICE](CVDP/dataset/NOTICE) | [v1.1.0 5b807d9](https://huggingface.co/datasets/nvidia/cvdp-benchmark-dataset/tree/5b807d945f6a99aa645f7e43a64a2115e281b4bf)。非代码适用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，原始代码适用 Apache-2.0，衍生代码逐项适用 NOTICE 及文件头。 |
| [运行器 LICENSE](CVDP/runner/LICENSE)、[NOTICE](CVDP/runner/NOTICE) | [NVlabs/cvdp_benchmark b78edfa](https://github.com/NVlabs/cvdp_benchmark/tree/b78edfa428e055dfd9795bb81e8e53792f603588)，Apache-2.0。外部 Python 依赖使用各自许可，原归档单列于 `portable/vendor/licenses/`。 |

原始数据归属 NVIDIA。XinBench 从四个 split 选取八条记录，将题面和公开上下文整理为文本输入并单列测评结果。五条 `cvdp_copilot_sram_fd`、一条 `cvdp_copilot_sdram_controller` 和两条 `cvdp_agentic_dram_controller` 在固定版 NOTICE 中没有找到列名匹配的特殊条目。此核对不能替代逐文件审查。仅适配了工程传输与本地验证环境，不主张 NVIDIA 背书。商业仿真席位、专有镜像、许可证文件及访问凭据须自行取得，不能由数据集许可代替。

## 发布边界

在本次固定版本与抽查文件中未发现适用于这 19 题的统一禁止公开条款。公开工程里的 `private`、`gold`、参考答卷和判分标签会暴露评测信息。为保留盲测能力，可仅发布独立编写的适配代码、结果、来源链接及哈希，把锁定原题、参考解、原收据和未核准的第三方材料交由用户在本地恢复。发布任何原文件时，应把对应许可和来源说明放在可一同取得的位置，并保留其文件头和修改标记。
