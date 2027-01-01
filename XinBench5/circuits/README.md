# XinBench 5.0 电路设计公开包

[生成器与评分入口](__init__.py)按冻结顺序生成 10 道自编题。第 1 至 9 题支持 ngspice 重放，第 10 题只提供[层次网表和原题面](hierarchy.py)。公开版未包含第 10 题的符号映射解、工作点测试或其他题的控制答卷。它的两种评分调用均返回 `pass=None`、`status=evaluator_only`，请保留未判状态。

## 使用

以下命令在仓库的 `XinBench5` 目录运行。题面生成仅需 Python 3.12 标准库。仿真复核需在 PATH 中提供 ngspice 47。无需推理服务。

```sh
python3.12 -BS -c 'import circuits; print(circuits.tasks()[0]["prompt"])'
python3.12 -BS -m circuits.verify
python3.12 -BS -m diagnostic_pvt.verify
```

从同一目录启动 Python，下面的示例使用公开标定行，预期未达到全部指标。

```python
import json
import circuits
from circuits.contracts import trials

candidate = json.dumps(trials(1)[0])
for public in (True, False):
    result = circuits.grade("XB5-CKT-01", candidate, public)
    print(result["pass"], json.loads(result["feedback"])["violations"])
```

`public=True` 只跑题面列出的 P1 至 P3。默认评分复跑 P 并追加 H1 至 H4，所有参数在七个工况保持相同。P 与 H 的取值均属于原题面。正式考试中只向答题端提供当前题面和允许的 P 反馈。请隔离评分程序、文件系统和仿真工具，单独执行调用次数、用量和时限规则。缺工具、仿真失败及异常测量需要复核，不能按错误设计记零分。

## 题目

| 编号尾数 | 题目 | 实际测量或检查 |
|---|---|---|
| 01 | 列前置差分放大器 | 增益、带宽、共模范围、静态电流 |
| 02 | 双级全差分放大器 | 米勒补偿、串联调零、增益、单位增益频率、相位裕度、电流 |
| 03 | 参考电流镜 | 三个输出电压下的电流误差、跨度、偏置范围 |
| 04 | 双段电源门控 | 唤醒速度、带载稳态、冲击电流 |
| 05 | 动态匹配线 | 保持、失配翻转、恢复、电流 |
| 06 | 跨电压域转换 | 两个翻转方向的电平差、双电源能量与低压域限制 |
| 07 | 双分区时钟 | 上升及下降偏斜、最坏插入延迟 |
| 08 | 互连耦合 | 静默线噪声、反向跳变差分摆幅 |
| 09 | 封装及片上供电 | RLC 线性网表 10 MHz 至 8 GHz 三个频段的峰值阻抗 |
| 10 | 双通道层次网表 | 21 个器件的路径、端口、局部网络、变量及倍数，原层次和扁平网表的独立工作点比对 |

## 核验与证据边界

[题面模板](fixtures.py)、[尺寸约束](contracts.py)和[测量程序](spice.py)沿用冻结版本。引擎只将已校验的有限整数写入固定网表模板。公开版调整了 `__init__.py`、`hierarchy.py` 和 `verify.py`，使第 10 题保留输入且停用评分，并移除依赖受控材料的测试。三个公开版文件的摘要独立记录在[诊断协议](../diagnostic_pvt/protocol.py)。[历史冻结合同](../freeze/circuits.json)保留原始摘要。

[复核脚本](verify.py)逐题对照题号、题名、赛道和原题字节 SHA-256，再校验六份器件卡及两份许可。前九题的[标定表](calibration.json)有 46 行，每行分别在 3 个 P 与 4 个邻近开发工况 X 仿真，共 322 次。X 与 H 分离。测试还检查 63 份异常输入，并用每题首行标定重放两种评分方式。这些是程序自测。[扩展工况诊断](../diagnostic_pvt/README.md)独立报告，不改变正式分数。

## 来源

- [华大九天 PyAether](https://www.empyrean.com.cn/solutions/index-129.html) 和 [2025 年研究生创“芯”大赛命题](https://edaoss.icisc.cn/file/cacheFile/2025/8/8/2d3806d9ad86447590733f5d4acae3a4.pdf)提供参数化设计、尺寸优化和反标工作流程参考。本组网表、指标及评分为 XinBench 自编，未运行商业 Aether、ALPS 或原赛 PDK，未引入 Chip First Exam 的题面或答案。
- 除第 9 题无源网络外，仿真采用 [OpenRAM FreePDK45 VTG](https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/models/tran_models) 预测模型。保留[上游文件索引与摘要](models/index.json)、[Apache 2.0](models/APACHE-LICENSE-2.0.txt)和 [BSD 3-Clause](models/LICENSE) 声明。面积使用题设成本，供电积分不含激励发生器。未做完整寄生提取、商业签核、实物测量或量产验证。仿真器参见 [ngspice 手册](https://ngspice.sourceforge.io/docs.html)。
