# XinBench 制造与生产题组

这里有 16 道自编题，均要求回答一维 JSON。公开题面只读取 `items.json` 的 `id` 和 `prompt`。答案、说明、构题程序和自检仅用于判分侧。冻结的文件 SHA-256 为 `c4a68cd27a41a8779cd2327169db40cbf085b8e4d2e3226f9582debf657b63be`。

| 阶段 | 标识前缀 | 题数及性质 | 取材和可验证范围 |
|---|---|---|---|
| P0 | FAB-SEM | 2 合成 | DRAM 复查，跨批近重复与冲突标签分组、漏检成本。不能评价图像识别 |
| P0 | FAB-GAA | 2 合成 | SRAM 简化离散裕量、全局辅助约束。未使用实际蝶形曲线 |
| P0 | FAB-NAND | 2 合成 | 双状态非同步采样、缺测和退役。未用商业 NAND 电测 |
| P1 | FAB-AMR | 2 合成 | 跨班重叠状态与单车调度。未用真实 SQL |
| P1 | FAB-SECOM | 2 实测节选 | [原数据](https://archive.ics.uci.edu/dataset/179/secom) 的匿名信号及终检标签，验证冻结阈值和限额复核。产品未披露 |
| P1 | FAB-SMAT | 2 仿真参数 | [SMAT2022](https://github.com/kwoo-lee/SMAT2022/tree/6b61c7f9c38c8894f57bacc5e83d119711b6e1e6) 的 HVLM 车型数值和 A10 局部有向图，使用本题简化的制动与路径规则。未运行全厂仿真 |
| P1 | FAB-PHM16 / FAB-PHM18 | 各 2 合成 | [2016 规则](https://phmsociety.org/wp-content/uploads/2016/05/PHM16DataChallengeCFP.pdf) 与 [2018 规则](https://phmsociety.org/wp-content/uploads/2018/05/PHM-Data-Challenge-2018-vFinal-v2_0.pdf) 提供工程场景和部分计分规则。各题使用独立构造的短表，不可与赛事得分比较 |

所有合成数据在题面上显式标出。实测题只有 2 道，题量和取样策略不支持产品总体估计。仿真题仅使用数值参数和局部连接事实，不随包分发工作簿。实测、仿真、合成建议分别报告。当前 16 题中每个题目簇只有两个变体，统计时需避免把它们当完全独立样本。

## 本地复算

Python 3.10+ 标准库即可。在本目录执行以下命令。

```bash
python3 -B generate.py --verify
python3 -B check.py
```

第一条从固定的 `facts.json` 和独立构造的表重算并逐字节验证 `items.json`。第二条检查文件指纹、数据性质和题面长度，另用枚举和松弛法交叉检查电压及路径。若同级工程的 engine 存在，还会运行中央判分器的 16 个正例和 492 个负例。不请求模型。不带 --verify 的 generate.py 会重新生成答案文件，请在独立工作副本使用。

需要校验原始快照时运行 `python3 -B extract.py /private/tmp/xin-fab`。若缓存缺失则按固定 URL 下载 SECOM 和 SMAT 两个公开源，校验 SHA-256 后提取数值并与 `facts.json` 比较。SMAT 的固定 Git blob 为 `573a1f1349f4977956eacbed4af98827a243f6b0`，曾通过 GitHub 公共 blob 接口取得。SECOM 用原始文件行号和从 1 开始的列号，选取 1–16 与 227–244 行的第 1 或第 73 列及标签。题面未拟合或声称验证一种真实生产预测模型。

SECOM 原始数据由 M. McCann 和 A. Johnston 于 2008 年发布，UCI Machine Learning Repository，[DOI 10.24432/C54305](https://doi.org/10.24432/C54305)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本题取其子集，添加行号、重排显示并自定义判断规则。

## 原始材料状态

`blocked.json` 记录本题组未使用的原始材料。国家基础学科公共科学数据中心的四项仅查阅公开目录，下载须登录，未登录也未申请。目录共享标识不保证第三方模型处理权限。不能将这些记录补填为零分、实测题或模型能力证据。另有 [PHM 历史记录增补](../phm/README.md) 使用 2016 第三方训练镜像与 2018 官方传感器片段。增补组不会覆盖本题组的四道合成题。

| 材料 | SHA-256 |
|---|---|
| UCI SECOM zip | eea568baf3c2229096d7d294cf0b096b5502bd96d92c0b80a65b84714059be8e |
| SMAT2022 HVLM xlsx | 59080d429a104a615229ef0824ce08b89ac4680fa5725ac4743f56ded92812a5 |
| PHM 2016 公告 PDF | 9b7b6e89ad047d2e26aab9a06d15a530ce57f64298924b72e5941c61ab3e1314 |
| PHM 2018 公告 PDF | 55ab1d88202f3b6cf42bde18795eb17100d39a89af4f4892b98fe53cb32304ff |
