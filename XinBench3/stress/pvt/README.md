# 跨条件压力组 / Coupled PVT stress tests

**本组单独封存、单独计分。** 2026-12-30 在本机完成两道补充题的 ngspice 验收。两题用新电路考察跨档共享尺寸、时序和参考电压校准。主榜模型卡和公共网表构造函数仅作只读依赖，未修改主榜材料、既有判分或结果。

**Separate supplemental track.** The two new transient fixtures test shared sizing, timing and reference calibration across three column bins. The main track contributes read-only model cards and netlist helpers. These controls are engineering checks and have no model score.

## 依据与判定 / Basis and acceptance

[OpenRAM FreePDK45 VTG](https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/models/tran_models) 的 45 nm 预测器件卡来自固定提交。保留[逐件 SHA-256 清单](../../analog/models/index.json)、[模型 Apache 2.0](../../analog/models/APACHE-LICENSE-2.0.txt) 和 [OpenRAM BSD 3-Clause](../../analog/models/LICENSE)。[ngspice 47 手册](https://ngspice.sourceforge.io/docs.html) 说明批处理、瞬态分析、测量和控制命令。实际环境见 [environment.json](evidence/environment.json)。[circuits.py](circuits.py) 核对 [analog/sim.py](../../analog/sim.py) 固定哈希后，仅复用 BSIM4 器件卡、基本器件与测量生成方法。每个设计、每个工况在独立临时目录运行 ngspice -n -b，使用 UIC 初值、Gear 积分，最大时间步 2 ps。MOS 长 50 nm，宽度量子 40 nm。

The cited FreePDK45 BSIM4 cards are predictive models. Device dimensions, capacitor values, bias offsets and stress levels are benchmark settings. The solver directly measures voltages, extrema and integrated supply current. Each bin runs a separate circuit at the specified condition. Supply energy equals minus the integral of current through Vrail multiplied by the rail voltage. It excludes clock, reference and boost generation. Charge injection can raise the observed precharge voltage above VDD.

| 工况 / condition | A | B | C | K | Z |
|---|---|---|---|---:|---:|
| 工艺卡 NMOS/PMOS | 标称/标称 | 慢/标称 | 慢/慢 | | |
| 公开 P，电压 mV / 温度 ℃ | 1000/40 | 980/60 | 960/70 | 1.00 | 1.00 |
| 邻近标定 X | 995/45 | 975/65 | 955/75 | 1.03 | 1.02 |
| 终验增加 H | 996/44 | 976/64 | 956/74 | 1.03 | 1.01 |

K 为线电容倍率。Z 在 EQ 中调整两个 SRAM 存储节点的附加电容，在 SA 中调整初始电压退化。每题给出完整 P、H 数值条件和门槛，同时给出 [P 标定表与 X−P 增量中位数](training.json)。逐档 H 测量只进入终验。X 的漂移量略大，不能把中位数近似当作确定上下界。公开反馈包括逐档电压量、逐档能量、总能量、宽度成本和违规项。盲测时仅可提供 cases() 的题面及单次公开返回，勿公开题库源码、此说明、校验文件或对照参数。

The prompt specifies all public and final operating conditions. It supplies eight EQ and nine SA calibration designs, public measurements and median shifts from a nearby development stress. None of these 17 rows directly passes the final specifications. Public feedback includes additional per-bin energy measurements. Final acceptance reruns the three public bins plus three shifted bins. This is a disclosed robustness test, not a secret answer lookup.

### XB3-PVT-EQ · SRAM 位线恢复 / SRAM precharge recovery

三个 PMOS 构成双边预充及均衡器，再连接一个 6T SRAM 单元。每个工况共 9 管。三档共用 pre 和 eq，平台时长按 base、base+step、base+2×step 排列。延长预充有助于提高就绪电平并降低残余位线差，却压缩了固定采样点之前的有效读时间。计入仿射时序上限后有 61,290 个合法输入向量，尚未应用宽度和波形门槛。

The reference [public C netlist](evidence/EQ-gold-PC.cir) and [shifted C netlist](evidence/EQ-gold-HC.cir) implement a write-to-read turnaround test. A fixed 300 ps observation time couples precharge quality to the next read. The width cost counts the two precharge devices and one equalizer. An independent timing choice also passes.

### XB3-PVT-SA · 再生读放 / Regenerative sensing

两套独立的 1T1C 副本分别模拟低态和高态，数据电容接入后，交叉耦合 CMOS 读放先开启下拉尾管，再开启上拉顶管。每个工况共 14 管。三档共用 n、p、fire，三个偏置补偿值最多使用两种 DAC 码。偏置位置改变两个读方向的初始差分。过早触发会减小种子差分，过迟则缩短再生时间。仅按输入范围和双码限制计算，合法向量共 36,065,568 个。这里没有穷举完整模拟空间。

The [public C](evidence/SA-gold-PC.cir) and [shifted C](evidence/SA-gold-HC.cir) decks contain the full cross-coupled latch, NMOS access device, head and tail enables and two storage polarities. Signed differences are measured just before enable and again at 440 ps. Both polarities must meet their own limits. The 600 ps cell observation also checks restoration.

## 控制证据 / Controls

| 题目 | 两种可行参数，按题目字段顺序 | 公开总能量 fJ | 应力总能量 fJ | 仅过公开的反例失效项 |
|---|---|---|---|---|
| EQ | (11,9,65,40) 与 (11,9,70,35) | 58.349、58.292 | 58.563、58.512 | B、C 档下一次读信号 |
| SA | (32,36,105,−15,−15,15) 与 (34,36,120,−15,−15,20) | 303.536、302.691 | 308.408、307.355 | C 档读 0 差分 |

[控制记录](evidence/controls.json) 包含每题两组可行解、一组公开不达标和一组公开达标但终验不达标的参数、测量和日志哈希。每档测量保留三位小数后求和判定。全部门槛通过才记 100 分。否则对每个越界项计算超差与门槛绝对值之比 g，未越界为 0，辅助分为 95×exp(−5×max(g)−2×sum(g))，保留三位小数。非法输入得 0 分。仿真器错误或非有限结果抛 RuntimeError，不给设计定性。

The independent replay re-parses raw ngspice outputs and recomputes gate violations. Its 16 evaluations require 72 simulations. There are 48 archived final-stage logs, 148 malformed-input rejection tests and six infrastructure controls for missing solver results, NaN and infinity. On the recording host the public median was 0.099 s and the six-bin median was 0.198 s over eight evaluations each. The largest recorded duration was 0.360 s. Timing depends on host load.

[开发扫描](scan.ndjson) 在 P、X 两套工况下采样 96 组参数，来自 [scan.py](scan.py)。[边界检查](extremes.log) 额外验证了每个参数各取两端时符合输入限制的 76 组设计，共 456 次 P/X 仿真。完整题面没有引用 H 的测量值。[标定行终验审计](evidence/anchor_check.json) 列明每个锚点未达的终验项。设计阶段查看了仿真结果以挑选可达阈值和控制解。相邻角共享模型，不能据此估计批次出现概率、真实保持时间、失效率或量产良率。解析过程和模型门槛对工程任务有效，不含厂家签核、硅上表征或实际模型得分。

## 离线复验 / Reproduce offline

在本目录使用 Python 3.11 及 ngspice 47。保留相对位置的 ../../analog/ 和 models/。无需联网或模型服务。

```sh
shasum -a 256 -c track.freeze
python3 -B evidence/verify.py --anchors
python3 -B calibrate.py
ngspice -n -b evidence/SA-gold-HC.cir
```

Optional boundary replay uses python3 -B calibrate.py --extreme. The --record and --write switches are only for rebuilding evidence or calibration data in a separate copy. The [frozen manifest](track.freeze) covers suite.py, circuits.py and training.json. Keep supplementary results separate from the main benchmark.
