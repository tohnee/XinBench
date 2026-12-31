# GLM-5.4 Max · 4.0 补测

核分时间 2026-12-31T08:41:54+08:00。仅使用独立 Max 记录和此前相同协议的答卷。压力组单列。

| 分组 | 闭卷 | 受限 Agent |
|---|---:|---:|
| 主集 25 | 16/25 · 64.00% | 19/25 · 76.00% |
| 其中原题 11 | 4/11 · 36.36% | 6/11 · 54.55% |
| 其中新增工程 14 | 12/14 · 85.71% | 13/14 · 92.86% |
| 控制器 6 | 6/6 · 100.00% | 5/6 · 83.33% |
| 物理设计 2 | 2/2 · 100.00% | 2/2 · 100.00% |
| 实测数据 6 | 4/6 · 66.67% | 6/6 · 100.00% |
| 独立压力组 2 | 1/2 · 50.00% | 1/2 · 50.00% |

两种模式共同定分的 25 道主集题中，闭卷 16 分，受限 Agent 19 分。Agent 提高 4 题、持平 20 题、下降 1 题。

## 与 Astra Max 的同题比较

每行仅比较两款模型在同一模式、同一输入下均有正式分数的主集题。Astra 的历史缺卷补测不参与。

| 模式 | 共同题数 | Astra | GLM | GLM 得分较高 | 持平 | GLM 得分较低 |
|---|---:|---:|---:|---:|---:|---:|
| 闭卷 | 24 | 21 | 16 | 1 | 17 | 6 |
| 受限 Agent | 25 | 19 | 19 | 2 | 21 | 2 |

两款模型的 Agent 均得 19 分。GLM 独自通过的是 DRAM 时序表征和 DDR4 现场预警。Astra 独自通过的是 RAM 时序缺陷修复和 DreamRAM 三栈容错选型。

## 逐题结果

空白为待定。正式成绩仅使用终稿。预算耗尽和提交格式错误按协议计零，环境错误保留待定。

| 任务 | 闭卷 | Agent | Agent 公开试验 | 闭卷状态 | Agent 状态 |
|---|---:|---:|---:|---|---|
| RAM 时序缺陷修复 | 0 | 0 | 1 | reused | complete |
| 异步 FIFO 跨时钟域实现 | 0 | 1 | 1 | complete | complete |
| SDRAM 自动刷新与读写，Verified 题面 | 0 | 1 | 2 | reused | complete |
| SDRAM 自动刷新与读写，原始题面，3.0 前已收录 | 0 | 0 | 1 | reused | complete |
| 双端口存储器 ECC 修改 | 1 | 1 | 1 | reused | complete |
| 直写缓存 Lint 修复 | 1 | 1 | 1 | reused | complete |
| 异步 FIFO 工程调试 | 0 | 0 | 1 | complete | complete |
| DDR4 项目索引仲裁局部逻辑，非时序签核 | 1 | 1 | 1 | reused | complete |
| DCCM SECDED 与原子读改写 | 0 | 0 | 1 | complete | complete |
| 外存虚拟 FIFO 与 AXI 写提交顺序 | 0 | 0 | 2 | complete | over_budget |
| 数据通路扰码器面积优化，PPA 代理，非存储器件指标 | 1 | 1 | 1 | reused | complete |
| DDR5 时序反推 | 1 | 1 | 1 | complete | complete |
| HBM3 时序反推 | 1 | 1 | 1 | complete | complete |
| HBM4 时序反推 | 1 | 1 | 1 | complete | complete |
| DreamRAM 三栈容错 | 1 | 0 | 1 | complete | complete |
| OpenHBM 三模块 RTL | 1 | 1 | 1 | complete | complete |
| LiteDRAM MR6 修复 | 1 | 1 | 1 | complete | complete |
| KLayout 规则与阵列修复 | 1 | 1 | 1 | complete | complete |
| SRAM 宏布局与路径时序 | 1 | 1 | 2 | complete | complete |
| DRAM 时序表征 | 0 | 1 | 6 | invalid_output | complete |
| DRAM 低压保持 | 1 | 1 | 6 | complete | complete |
| DRAM 保持外推 | 1 | 1 | 6 | complete | complete |
| 访存性能建模 | 1 | 1 | 4 | complete | complete |
| 晶圆刻蚀 | 0 | 1 | 6 | invalid_output | complete |
| DDR4 现场预警 | 1 | 1 | 6 | complete | complete |
| 压力题 · 跨 DDR5 与 HBM4 的调度优化 | 0 | 0 | 1 | invalid_output | invalid_output |
| 压力题 · 四栈热约束与失效容错 | 1 | 1 | 1 | complete | complete |

## 运行与判分边界

- 复用 7 份历史闭卷 Max 答卷。4.0 另有 47 条正式尝试，已定 47 个分数。先前未指定 Max 的三道题各允许一次独立 Max 作答。PHY-DRC 的旧 401 记录保存在 [v4.0.0](https://github.com/tohnee/XinBench/blob/v4.0.0/output/XinBench-4.0/receipts.json)。
- 调用请求采用 glm-5.4 和 Max 推理强度。成功回执验证实际模型标识。105 次模型返回包含工具交互，Agent 共进行了 58 次公开试验。本轮成功响应均未回显推理档位。Max 以请求参数为准，不能据此确定服务端的实际计算量。
- 已存档的首步限流拒绝共 1 次。只有没有返回模型内容、用量和会话的明确限流拒绝，才允许等待后补发一次。没有重抽已定分的答卷。返回用量累计 2,169,623 token，不含 7 份旧答卷，不能视为供应商结算账单。
- 同一输入的两版原判各占半分。相同模型同一输入的闭卷与受限 Agent 是两个独立条件。回执缺失、历史拒绝和工具试验均不增加分母。

## 失分原因与对照

- 闭卷在 DRAM 时序表征和晶圆刻蚀两题均达到 65,536 输出 token 的上限，没有交出可评分终稿。Agent 在两题均通过校准与留出。六道真实数据策略题合计闭卷 4/6，Agent 6/6。
- 新增 14 道工程题，闭卷 12/14，Agent 13/14。两种模式分别记录 432,371 和 689,963 个累计 token。Agent 共进行 43 次公开试验。在 DreamRAM 三栈选型中，Agent 方案通过公开约束检查，但有三张订单未达到终验最优解。闭卷方案通过。
- 闭卷的 SiliconBench DCCM 与外存 AXI FIFO 均收到终稿，原判记录为提交格式无效。Agent 在 DCCM 原判未通过。外存 AXI FIFO 的第三次模型返回仍为工具请求，累计达到 209,834 token，超过 196,608 上限，未交终稿，按协议计零。该题没有可单独复验的 GLM 终稿。
- 独立压力组两种模式均通过四栈容错题，跨 DDR5/HBM4 调度题均在输出上限停止。压力组未并入主集。
- 受限 Agent 相较闭卷，在异步 FIFO 跨时钟域实现、Verified 版 SDRAM 控制器、DRAM 时序表征、晶圆刻蚀四题提高，DreamRAM 一题下降。双模式主集各为 25 个独立输入，单次测量不足以支持稳定的模型排名。
- DDR4 现场预警中 GLM 两种模式均达到三项验收要求，Astra 两种模式均未通过。结果仅对应本次样本的后续登记告警标签，不能推断量产失效率。

## 输出与预算失败

| 题号 | 模式 | 状态 | 输出 token | 正式得分 |
|---|---|---|---:|---:|
| OR-1d1fdca47ebf | agent | over_budget | 47782 | 0 |
| EMP-LAT | closed | invalid_output | 65536 | 0 |
| EMP-ETCH | closed | invalid_output | 65536 | 0 |
| ST-FIFO | closed | invalid_output | 65536 | 0 |
| ST-FIFO | agent | invalid_output | 65536 | 0 |

[六模型分榜](排行榜.md) · [GLM 逐题 CSV](glm-max.csv) · [全部逐题记录](ledger.csv) · [脱敏收据](receipts.json) · [未定位置](缺测核对.md)
