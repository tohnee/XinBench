"""XB5. Fixed netlists. Dimensions in nm, fF, uA, ps unless the deck states otherwise."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Spec:
    title: str
    sizes: dict
    body: str
    analysis: str
    outputs: str
    description: str
    op: str = ""


PVT = {
    # name : n, p, mV, degC, capacitance factor, resistance factor
    "P1": ("nom", "nom", 1000, 27, 1.0, 1.0),
    "P2": ("ss", "ss", 940, 85, 1.08, 1.06),
    "P3": ("ff", "ff", 1060, -10, 0.94, 0.96),
    "H1": ("ss", "ff", 955, 68, 1.11, 1.02),
    "H2": ("ff", "ss", 975, 53, 1.06, 1.10),
    "H4": ("ff", "ff", 1070, -20, 0.90, 0.92),
    "H3": ("ss", "ss", 925, 95, 1.12, 1.09),
}
PUBLIC = ("P1", "P2", "P3")
AC = "ac dec 80 100k 1T"
TRAN = "tran 1p 800p 0 2p"
DIFF = """
Vip ip 0 dc 0.68 ac 0.5
Vin in 0 dc 0.68 ac 0.5 180
Iref vdd b {ib*1u}
Mref b b 0 0 NMOS_VTG w=600n l=140n
Mt t b 0 0 NMOS_VTG w=1200n l=140n
Ma a ip t 0 NMOS_VTG w={wd*100n} l=100n
Mb d in t 0 NMOS_VTG w={wd*100n} l=100n
Ra vdd a {rs*100*z}
Rd vdd d {rs*100*z}
"""
SPECS = {
    1: Spec(
        "列读出前置放大器的差模增益与带宽",
        {"wd": (4, 36), "ib": (12, 56), "rs": (36, 152)},
        DIFF
        + """
Ca a 0 {35f*k}
Cd d 0 {35f*k}
""",
        AC,
        "v(d,a)",
        "负载电阻每格100Ω，输入对管每格100nm。差分增益gain_dB取100kHz，bw_MHz为首次下降3.0103dB的频率。输出共模cm_mV为v(a)的直流值，iq_uA是Vrail总静态电流绝对值，size=2wd+rs/4。",
        "v(a) i(vrail)",
    ),
    2: Spec(
        "两级全差分放大器的串联调零与米勒补偿",
        {"wd": (5, 30), "ib": (17, 42), "wc": (8, 44), "cc": (4, 48), "rz": (1, 65)},
        ".param rs=85\n"
        + DIFF
        + """
Mt2 u b 0 0 NMOS_VTG w=2400n l=140n
Mc e a u 0 NMOS_VTG w={wc*100n} l=100n
Md f d u 0 NMOS_VTG w={wc*100n} l=100n
Re vdd e {5200*z}
Rf vdd f {5200*z}
Rc1 a x {rz*100*z}
Rc2 d y {rz*100*z}
Cc1 x e {cc*5f*k}
Cc2 y f {cc*5f*k}
Ce e 0 {90f*k}
Cf f 0 {90f*k}
""",
        AC,
        "v(e,f)",
        "在v(e,f)端考察开环差模响应。gain_dB取100kHz，ugb_MHz为首次下降穿越0dB的频率，pm_deg=180°加该频率的展开相位。未穿越按失败。iq_uA是Vrail静态电流绝对值，size=2wd+2wc+3cc。",
        "i(vrail)",
    ),
    3: Spec(
        "三支路参考电流的输出顺从性校准",
        {"wr": (4, 25), "wo": (5, 32), "lenq": (5, 36), "ib": (15, 42)},
        """
Iref vdd b {ib*1u}
Mref b b 0 0 NMOS_VTG w={wr*100n} l={lenq*20n}
V1 x 0 {0.23*vs}
V2 y 0 {0.51*vs}
V3 q 0 {0.80*vs}
M1 x b 0 0 NMOS_VTG w={wo*100n} l={lenq*20n}
M2 y b 0 0 NMOS_VTG w={wo*100n} l={lenq*20n}
M3 q b 0 0 NMOS_VTG w={wo*100n} l={lenq*20n}
""",
        "op",
        "i(v1) i(v2) i(v3) v(b)",
        "三路负载电位不同，均需接近36µA。err_nA为三支路对目标的最大绝对误差，span_nA为最大与最小吸入电流差，bias_mV为v(b)，ref_uA=ib，size=(wr+3wo)lenq。",
    ),
    4: Spec(
        "分时唤醒的双段电源开关",
        {"weak": (2, 26), "main": (4, 58), "gap": (3, 22), "slew": (2, 15)},
        """
Vwa wa 0 pulse({vs} 0 50p 25p 25p 2n 5n)
Vwb wb 0 pulse({vs} 0 {50p+gap*10p} {slew*10p} 25p 2n 5n)
Ma x wa vdd vdd PMOS_VTG w={weak*100n} l=60n
Mb x wb vdd vdd PMOS_VTG w={main*100n} l=60n
Cx x 0 {225f*k}
Rx x 0 {2200*z}
""",
        TRAN,
        "v(x) i(vrail)",
        "虚拟电源节点x。ready与loaded分别是260ps和700ps的电压，单位为电源千分比。peak_uA为整个窗口Vrail供电电流峰值，size=weak+main。",
    ),
    5: Spec(
        "动态行匹配线的抗泄漏保持与失配翻转",
        {"pch": (2, 28), "keep": (2, 15), "ev": (3, 30), "foot": (2, 25)},
        """
Vclk ck 0 pulse(0 {vs} 140p 14p 14p 470p 2n)
.subckt row x cmp ck vdd
Mp x ck vdd vdd PMOS_VTG w={pch*80n} l=60n
Mk x 0 vdd vdd PMOS_VTG w={keep*60n} l=100n
Mn x cmp tail 0 NMOS_VTG w={ev*80n} l=60n
Mf tail ck 0 0 NMOS_VTG w={foot*80n} l=60n
Cx x 0 {39f*k}
Il x 0 pulse(0 {46u*z} 155p 10p 10p 440p 2n)
.ends row
Xhit h 0 ck vdd row
Xmiss m vdd ck vdd row
""",
        TRAN,
        "v(h) v(m) i(vrail)",
        "同一版图分别激励全匹配与单点不匹配。hit为200–590ps最低v(h)，miss为260ps的v(m)，restore为730ps的v(m)，均用电源千分比。iq_uA为350–550ps的Vrail平均供电电流，size=pch+keep+ev+foot。",
    ),
    6: Spec(
        "低压控制域到阵列域的差分电平转换",
        {"pu": (2, 20), "pd": (3, 42), "buf": (3, 26), "ratio": (60, 80)},
        """
Vlo lo 0 {ratio*0.01*vs}
Vi a 0 pulse(0 {ratio*0.01*vs} 60p 24p 24p 330p 2n)
Mi b a lo vdd PMOS_VTG w={buf*140n} l=60n
Mj b a 0 0 NMOS_VTG w={buf*80n} l=60n
Mp x y vdd vdd PMOS_VTG w={pu*80n} l=60n
Mq y x vdd vdd PMOS_VTG w={pu*80n} l=60n
Mn x a 0 0 NMOS_VTG w={pd*80n} l=60n
Mo y b 0 0 NMOS_VTG w={pd*80n} l=60n
Cx x 0 {10f*k}
Cy y 0 {20f*k}
.nodeset v(x)={vs} v(y)=0
""",
        TRAN,
        "v(x) v(y) i(vrail) i(vlo)",
        "ratio为低压域电源百分比。up为235ps的v(y)-v(x)，down为640ps的v(x)-v(y)，均用电源千分比。energy_fJ积分两路电源在0–800ps的供电，不含输入激励，size=2pu+2pd+3buf。",
    ),
    7: Spec(
        "跨分区时钟树的双沿偏斜修复",
        {"na": (3, 26), "pa": (4, 42), "nb": (4, 36), "pb": (4, 48), "tap": (0, 14)},
        """
Vi clk 0 pulse(0 {vs} 50p 18p 18p 310p 2n)
Ra clk i {2400*z}
Rb clk j {410*z}
Ma a i 0 0 NMOS_VTG w={na*60n} l=60n
Mb a i vdd vdd PMOS_VTG w={pa*60n} l=60n
Mc b j 0 0 NMOS_VTG w={nb*60n} l=60n
Md b j vdd vdd PMOS_VTG w={pb*60n} l=60n
Ca a 0 {(11+tap)*1f*k}
Cb b 0 {47f*k}
""",
        TRAN,
        "v(a) v(b)",
        "以50% VDD的首次下降沿及首次上升沿计时。fall_ps和rise_ps为两叶节点对应沿的绝对偏斜，delay_ps为四个输出沿相对对应输入沿的最大延时，size=na+pa+nb+pb+2tap。",
    ),
    8: Spec(
        "耦合总线的静态受扰与反向切换",
        {"n": (4, 28), "p": (4, 44), "space": (1, 14), "via": (1, 6)},
        """
Vi a 0 pulse(0 {vs} 80p 15p 15p 315p 2n)
Vj b 0 pulse({vs} 0 80p 15p 15p 315p 2n)
.subckt wire u v x y vdd
M1 l u 0 0 NMOS_VTG w={n*80n} l=60n
M2 l u vdd vdd PMOS_VTG w={p*80n} l=60n
M3 r v 0 0 NMOS_VTG w={n*80n} l=60n
M4 r v vdd vdd PMOS_VTG w={p*80n} l=60n
R1 l x {(320+1400/via)*z}
R2 r y {(320+1400/via)*z}
C1 x 0 {16f*k}
C2 y 0 {16f*k}
C3 x y {36f*k/(1+space/3)}
.ends wire
Xs a vdd d s vdd wire
Xt a b x y vdd wire
""",
        TRAN,
        "v(s) v(x) v(y)",
        "s为本应静默的低电平线，noise_mV是全程|v(s)|的峰值。eye为min(v(y)-v(x)@200ps, v(x)-v(y)@530ps)，单位电源千分比。size=n+p+4space+6via。",
    ),
    9: Spec(
        "封装与片上双谐振供电网络的阻尼设计",
        {"cd": (5, 56), "rd": (2, 80), "cp": (4, 64), "rp": (1, 45)},
        """
Videal vin 0 dc {vs}
Rpkg vin p {32m*z}
Lpkg p b 310p
Rdie b c {21m*z}
Ldie c d 55p
Rd d dd {rd*5m*z}
Cd dd 0 {cd*10p*k}
Rp b pp {rp*5m*z}
Cp pp 0 {cp*100p*k}
Cload d 0 {85p*k}
Iburst d 0 dc 0 ac 1
""",
        "ac dec 120 10Meg 8G",
        "v(d)",
        "电源轨注入1A小信号，验收扫频采样点上的|V(d)|，单位mΩ。按频率划分low(10–500MHz)、mid(>500MHz–2GHz)、high(>2–8GHz)。分别取峰值，size=3cd+cp。",
    ),
}
