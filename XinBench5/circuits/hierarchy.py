"""Public prompt for XB5-CKT-10. Its grading tests are evaluator-only."""

TITLE = "层次化双通道电流转向单元的参数提取与反标"

NET = """.subckt pair pos neg g1 g2 tail vb params: unit=1
M1 pos g1 tail vb NMOS_VTG w={unit*100n} l=100n
M2 neg g2 tail vb NMOS_VTG w={unit*100n} l=100n
.ends pair
.subckt selectcell outp outn a b bias gnd params: wg=1 wt=1
Xa outp outn a b t gnd pair unit={wg}
Xb outn outp b a t gnd pair unit={2*wg}
M3 t bias gnd gnd NMOS_VTG w={wt*100n} l=140n
.ends selectcell
.subckt bank op on ip inn bp vss params: wu=1 wv=1 wx=1
Xf op on ip inn bp vss selectcell wg={wu} wt={2*wx}
Xr on op ip inn bp vss selectcell wg={wv} wt={wx}
.ends bank
Xl l1 l2 in1 in2 b 0 bank wu={ka} wv={kb} wx={kt}
Xr r2 r1 in2 in1 b 0 bank wu={2*kb} wv={ka} wx={kt}
M0 b b 0 0 NMOS_VTG w={kt*100n} l=140n"""

PROMPT = f"""电路设计自动化，按华大九天 PyAether 竞赛公开的参数提取、器件匹配和反标思路新编。只处理下列 SPICE 层次，题目不需要安装商业软件。
{NET}
交付可随三种顶层独立尺寸变量 ka、kb、kt 改变的扁平 MOS 表。只返回一个 JSON 对象，每个键为原始器件全路径，每个值为 [D,G,S,B,变量名,整数倍数,整数沟道长度nm]。前五项用字符串。宽度=变量×倍数×100nm，不把同一网络两端的不同器件合并。层次调用按位置传参，绑定时先在父作用域求值，子电路内部节点按实例隔离。保留原有大小写，实例及器件路径用 / 分隔，不加顶层符号。内部节点为创建该节点的实例路径加 / 和局部名，端口一直替换到最外层。顶层 M0 写成 "M0":["b","b","0","0","kt",1,140]。其余器件必须齐全。禁止额外字段或任何 SPICE 文本。
公开检查所有端口、路径、长度和 ka=kb=kt=6 时的具体宽度。通过后 ngspice 47 比较扁平和原层次的工作点。终验还要求符号映射完全正确，以四组不同尺寸与偏置重跑。四个输出节点、电流镜参考节点电压绝对误差均需≤1µV，电源电流误差≤1nA。"""
