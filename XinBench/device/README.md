# XinBench 存储器件与控制器分组

本目录有 17 道中文工程推理题，全部由 XinBench 设问。每题用固定顺序的一维整数数组评分，绝对容差 0。模型只接收 prompt，answer、来源、公式实现和验证日志留在评测端。输入是小型固定表或条件，评估在这些条件下分析、优化与排错的能力。工具运行发生在制题和复核环节，没有给模型执行工具的权限。

| 文件 | 阶段 | 数量 | 范围 |
|---|---|---:|---|
| items.json | P0 | 6 | HBM-Power 配对功耗、Calchas 时序事件、阿里 SSD 工单各两题 |
| items.json | P1 | 8 | OpenYield、OpenRAM、autoMBIST、MQSim 各两题 |
| extra.json | P1 | 3 | 原工具计算输出上的跨工艺角、跨拓扑、跨负载配置选择 |

## 证据和改编

每题 provenance 记录抽样方法，sources.json 与 tools_sources.json 给出完整下载地址、版本及 SHA-256。未打包外部项目代码或原始数据全集。模型 API 不在本目录调用。

* [HBM-Power](https://github.com/CMU-SAFARI/HBM-Power/tree/4642c61f856cbd9d5d3f37d56214e5dbfa663703/data) 使用 18 颗芯片、22 项负载的 396 条实测平均 VDD 功率。四任务分配及批大小异常筛查是自设规则，只使用取整字段。没有拿所有 bank 测量数充当独立芯片数。
* [Calchas](https://github.com/wrl297/Calchas/tree/9d3955cf0a1687731f35baa8e38aa7bc25108773/Data) 使用 20,391 行公开 CSV，站点、服务器、设备、Stack 和 SID 共同分组。按五元组出现顺序给组编号，按组归零时间，不给服务器标识。归并和删失由题面定义，不估计大规模数据中心事故率。
* [Han 等，FAST 2021](https://www.usenix.org/conference/fast21/presentation/han) 的[公开工单](https://github.com/alibaba-edu/dcbrain/tree/07314287ca0858b9a7d8dba951c96394487e2be2/ssd_open_data) 共 18,387 行，全部为故障盘。两题分别取同架爆发和有意偏采样的 SMART 计数。未将未来快照回填，也没有健康盘分母。
* [OpenYield](https://github.com/ShenShan123/OpenYield/tree/05f34cdb6840a72201be6339323ebac77c876b2d/size_optimization/openyield_v2) 使用 6T 及 10T 预计算数据。01、02 题采用各前16个有效且状态 ok 的点，03 题取各自第21至28个有效点。先过滤再按文件位置切片，sample_id 存在复用。01 题的 Pareto 集由原 non_dominated_mask 复核，03 题直接调用原 feasible_mask 及 pareto_front_from_evaluations，禁用额外的全字段物理有效性检查，以题设列和门限为准，再独立逐对复核。03 题将最优点再送原约束函数和前沿函数复查。训练表为既有仿真，未启动新的晶体管级 OpenYield 仿真或 Monte Carlo。
* [OpenRAM](https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577) 的01、02题使用 FreePDK45 测试目录的 TT Liberty，03题则使用真实 cell_1rw.sp 网表与 PTM 模型，独立生成激励并经 ngspice 47 仿真。两只访问管宽度一起变动，其余器件不动。21 个点覆盖 95 到 215 nm 的7个宽度、nom/1V/25℃、ss/0.9V/85℃、ff/1.05V/0℃。初态 Q=0，读期间位线都钳在 VDD，写入时 BR 拉低。测量读脉冲内 Q 峰值和写脉冲触发至 Q 越过半电源的时间，同时检查 450ps 时 Q≤0.1VDD、1050ps 时 Q≥0.9VDD。激励模板和原始输出见 evidence/openram-*.sp、*.log，驱动程序内联实际网表。03题最优标称及其两侧 ±20 nm 的共9点重新仿真，与首轮数值逐项一致。结果只用于理想位线下的单元对比，不包含布局、寄生、宏编译或工艺签核。
* [autoMBIST](https://github.com/ranaumarnadeem/autoMBIST/tree/4aa04267b894d54b10ba1c13a2f71c8726257e30/src/autombist) 的01题在自建失效图上执行原 analyze 和 verify_solution，另枚举 784 个两行两列组合证实唯一解。02题使用原 March C- 指令，独立离散仿真两种注入故障。未运行 RTL。
* [MQSim](https://github.com/CMU-SAFARI/MQSim/tree/51f0f2d3fed92d88ef4a0fa61a38024b07bf9d16) 的01、02题截取原轨迹及参数，自建页成本和单通道排队模型。03题才使用编译后的 MQSim，按原 workload.xml 最后一种负载分别替换两条自带轨迹，关闭数据缓存，每平面128块，其余按原 ssdconfig.xml，仅扫描 PCIe_Lane_Count 与 Channel_Transfer_Rate。Block_No_Per_Plane 减小后超出范围的 LBA 由原读取器取模，结果仅适用于这一组配置。两条轨迹每次完成 6,999 和 24,783 请求。统计使用 C++ 源码 Get_end_to_end_request_delay 与 Get_max_end_to_end_request_delay 输出的微秒整数，最大值不等价于 P99。

### MQSim 复现说明

本机 Apple clang 21 构建无改动版本，单场景导出 XML 后在析构阶段收到信号 5。此异常保留在 evidence/mq-stock.log，不能视为正常退出。为独立回放每个场景，单场景版只在 collect_results 返回后退出，保留完整模拟逻辑和 XML 生成过程，差异见 evidence/mq-exit.patch。每次在全新进程内执行，校验退出码、请求生成数、服务数、轨迹行数、XML 完整性。6种配置各跑两条轨迹均正常退出。基准配置（4,333）的交易轨迹、最优配置（1,500）的两条轨迹都另与未修改版本比对，解压后 XML 逐字节相同。原版三次运行都存在退出异常，不能称原版全程通过。压缩 XML、输出、编译记录及最佳配置再次回放在 evidence/ 内。没有向物理盘提交 I/O 基准。

## 复算

在本目录运行。离线检查已保存的三题原工具证据可直接执行以下命令，不需要仿真器。

```sh
python3 -B extra.py
```

从固定来源生成最初14题并逐字段比对，可用 Python 3.11 及以上版本。首次加 --fetch，已有缓存可以去掉。--write 会覆盖相应题库，只用于生成新版本。

```sh
python3 -B build.py --fetch
```

全量复现实验建议使用 Python 3.12 与独立的 --cache、--out。需要原生 g++、make、ngspice，以及 pandas 3.1.2、NumPy 2.5.5、PyYAML 6.0.5。OpenYield 只在工具复核阶段依赖这些 Python 包。脚本会加载固定摘要对应的上游 Python 源及构建 C++ 源。复算须使用常规 Python 模式，不能传入会关闭断言的 -O。

```sh
cache_dir=$(mktemp -d)
evidence_dir=$(mktemp -d)
python3 -B build.py --cache "$cache_dir" --fetch
for tool in autombist openyield openram mqsim
do
  python3 -B tools_replay.py "$tool" --cache "$cache_dir" --out "$evidence_dir" --fetch
done
python3 -B extra.py --evidence "$evidence_dir"
for tool in openyield openram mqsim
do
  python3 -B tools_replay.py "$tool" --cache "$cache_dir" --out "$evidence_dir" --confirm
done
```

比较题面和答案时使用整数化表格。模型差异、编译器差异、浮点舍入或外部下载失败需要独立排查。重新运行的原始日志可能含不同时间戳。
