# XinBench 5.0 控制器与物理验证公开版

这里提供五道新编题的原始评测输入和公开检查器。[试卷](questions.jsonl)每行包含题号、题名、方向和题面。五个 prompt 的 UTF-8 摘要已逐题核对 5.0 冻结记录。检查器只依赖 Python 3.10 以上标准库，不运行提交者的 Python、HDL 或 Tcl，不访问网络。

## 使用

在包含 `engineering/` 的上一级目录执行。第一条列出五道题的 SHA-256，第二条显示单题，第三条把一份未完成修改的示例送入公开检查器，最后一条运行离线自测。

```bash
python3 -BS -m engineering
python3 -BS -m engineering --show LD-475
printf '%s' '{"edits":[],"reset":1}' | python3 -BS -m engineering --probe HBM-SDC
python3 -BS -m engineering --selftest
```

也可以用 `engineering.tasks()` 读取试卷，以 `engineering.grade(id, answer, public=True)` 检查一份严格 JSON 字符串。只检查公开条件，返回的 `pass` 不能计入主榜。省略 `public` 或传 `False` 时终验不可用，`pass` 一律为 `None`。这是一套离线练习工具，不限制练习次数。正式评测的闭卷禁用工具，受限 Agent 每题至多六次公开测试。对受测模型仅提供当前题面和允许的反馈。

## 来源与能力边界

| 题号 | 公开题材 | 公开检查范围 |
|---|---|---|
| LD-475 | [LiteDRAM 部分写和跨宽度转换](https://github.com/enjoy-digital/litedram/pull/475) | 命令边界、逐位合并的部分输入组合 |
| LD-491 | [LiteDRAM 写转读时序与相位](https://github.com/enjoy-digital/litedram/pull/491) | 两个时序配置下的候选计数及字段类型 |
| LD-446 | [LiteDRAM 刷新与校准](https://github.com/enjoy-digital/litedram/pull/446) | 部分待办位转移 |
| AXI-DIAG | [PULP AXI](https://github.com/pulp-platform/axi/tree/5210dd43453c63c596d5bad32c4e751dec1396e3) 及 [DRAM-Bench v18](https://github.com/tohnee/dram-bench/tree/de130699fb427a2eb811247b7fe3b8ae154b951b/tools/v18) 的读通道实验 | 三组题面给出的派生掩码与成本，检查检出、区分与诊断签名。没有最优性判定 |
| HBM-SDC | [OpenHBM 温度刷新模块](https://github.com/Netie-AI/OpenHBM/tree/edd3e975bd81dfe272f72851273e46d3671dbf31/hw/ip/hbm4_ctrl/rtl) | 使用题面给出的标定关系检查标称点与复位配置。没有多工况时序签核 |

三道 LiteDRAM 题只检查 audit 外层列表长度。终验用的完整测试、审计答案、波形、原始故障映射、工况和参考方案均不在本包。题面中的自编测例、衍生观测和标定参数供解题使用。没有打包上游 RTL、原始工程、网表或工艺库。

## 许可

保留 [LiteDRAM BSD](licenses/LiteDRAM.txt)、[OpenHBM Apache-2.0](licenses/OpenHBM.txt)及[通知](licenses/OpenHBM-NOTICE.txt)。DRAM-Bench 派生内容沿用 [DRAM-Bench 许可](licenses/DRAM-Bench.txt)，含第 2 条的排除适用范围。各上游的权利和限制分别适用。
