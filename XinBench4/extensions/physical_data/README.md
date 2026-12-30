# 版图与静态时序

两题均为 XinBench 工程派生题，采用开源工具。终验接受结构化参数，拒绝任意 Ruby、Tcl、Verilog 或文件路径。题面、判分程序和原始数据摘要在正式提交前固定。参考解在本地生成，用于可行性检查。

## PHY-DRC

[Rule2DRC 数据](https://huggingface.co/datasets/jusjinuk/Rule2DRC/tree/2e11260a7ef9f9fc77e4f935e5d9eb1266c1dff3)与[代码](https://github.com/snu-mllab/Rule2DRC/tree/8ad1cd5553b9876e9c0ee2a527450be4bf614a74)分别保留其上游许可。题目要求由工艺卡推导四个最小尺寸，联合优化 12 根多晶硅条带和接触孔的横向位置。目标是最小化带权位移并满足掩模偏置、网格与间距约束。终验有三个部分。

1. 读取 0117、0118、0157、0161 共 12 个原始 GDS，核实逐文件 SHA-256 及 1 nm DBU。用模型提交的规则在 KLayout Region 上实际检查宽度、间距并与原标签比对。
2. 对每条规则附加阈值前后 1 nm 和等于阈值的几何探针，拒绝边界错误。
3. 由模型坐标生成 GDS，重读检查标称状态与每侧外扩 8 nm 的工艺角。公开试验只看标称几何、网格和位移。控制测试涵盖 8 个阈值变异及非法坐标。

本题仅覆盖四条单层检查，不代表 Rule2DRC 上游完整 Ruby 生成任务。尺寸偏置和带权优化约束由本项目设定。

## PHY-STA

[PlaceReasoner-Bench VeriGPU 1:1](https://huggingface.co/datasets/fenggev566/PlaceReasoner-Bench/tree/10492f7ceb75857ccfaa7a919ed60b25916d3fcc/VeriGPU) 的 12 个 small_mem 宏和两条共享网取自真实 DEF。LEF 提供宏外形及 addr[0] 引脚矩形中心。判分器回写完整 DEF，再读回检查边界、重叠、扇出跨度和加权引脚距离。有效核心区域为 667.09 × 665 µm，原点保留 ROW 定义。

**题面勘误**　英文题面误将两条共享网都称作时钟。逐网核对显示它们分别连接 clk 和 addr[9]。两者均覆盖 12 个宏，题面明示的两倍中心跨度公式与实际计算一致。此勘误不改变输入、判分、预算或模型请求。

[OpenSTA](https://github.com/The-OpenROAD-Project/OpenSTA) 3.2.0 对 12 条派生地址路径读取 [Nangate45 typical Liberty](https://github.com/fenggev56/PlaceReasoner-Beta/tree/5a0c65b88f1931a4c3efb4d9c28f81251f296449/Digital_lib/Nangate45)。两种单位距离负载分别为 0.20 和 0.25 fF/µm，验收要求两次 WNS 都非负。每个路径采用 BUF_X2，虚拟时钟周期 323 ps。上游工程数据未提供这些虚拟驱动位置、缓冲器和负载公式。它们是可复算的研究代理。距离上限较保守，时序条件与线长相关，不能据此推断完整芯片的布线后 STA、寄生提取、IR 或工艺签核。

## 离线核对

从工作区根目录执行。原件默认读取同级 dram-bench/vault。仅当本地缺文件且许可允许时，给 restore.py 增加 --download。复用上游数据时按数据卡、标准单元库和设计各自条款处理。本包不收录上游物理库和设计原件。

```bash
dram-bench/.venv/bin/python XinBench4/extensions/physical_data/restore.py
dram-bench/.venv/bin/python XinBench4/extensions/physical_data/build.py
(cd XinBench4 && ../dram-bench/.venv/bin/python -B -m unittest discover -s tests -p test_xin4.py -k Physical)
```

公开版仅附原件与布局元数据指纹。上述命令在独立工作副本中运行，build.py 从获准的原件还原 physical.json 并生成本地参考证书。工具默认位置为 dram-bench/vault/v7/OpenSTA/build/sta，也可设 XB4_STA 指向 OpenSTA。生成阶段使用 NumPy 与 SciPy，DRC 复核需要 klayout.db 和 PyArrow。
