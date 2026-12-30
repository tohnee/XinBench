# PHM 公开历史记录增补

这四道题与 `fab` 中四道按照 PHM 工程情境自编的合成题分开。新增题面只给从真实记录算出的分组汇总量。没有原始传感器行、晶圆编号、客户信息或设备标识。原始表不随附。题目考查计量和告警复核，不能据此报告原比赛预测成绩。全部记录均局限于特定工况，题目变体共享样本，不能把题目数量视作设备或晶圆数量。

| 文件 | 范围和改题方法 | 局限 |
|---|---|---|
| `items.json` | [PHM 2016](https://phmsociety.org/conference/annual-conference-of-the-phm-society/annual-conference-of-the-prognostics-and-health-management-society-2016/phm-data-challenge-4/) 的 [KGPortal 公开镜像](https://github.com/MaheshikaWalpola/KGPortal/tree/0a79c0da02bc1cc4bd29cb0bf5c54884f6c444de/data)。第 000 个训练片段 3,663 行，按晶圆和步骤联合匹配 11 个标签。第二题用 1,981 条去除率标签算各组零至二阶矩 | 原网站训练、验证和答案入口返回 404，公告中的 Dropbox 入口返回错误页。只能证明镜像内部关联，不能认定与官方原包完全相同。上游镜像无单列数据许可 |
| `ion_items.json` | [PHM 2018 官方入口](https://phmsociety.org/conference/annual-conference-of-the-phm-society/annual-conference-of-the-prognostics-and-health-management-society-2018-b/phm-data-challenge-6/) 的 [主办方 Drive 压缩包](https://drive.google.com/open?id=15Jx9Scq9FqpIGn8jbAQB_lcHSXvIoPzb)。仅流式读取压缩包字节 0–4,194,303，HTTP 206。取首个测试文件 `04_M01_DC_test.csv` 前 10,001 条的间隔统计和前 10,000 条的分窗计数 | 无原赛事隐藏 TTF 真值。未读全压缩包，无法验证全包哈希，单台设备的首段不代表总体。压力和流量用匿名数值，无原物理量假设 |

## 复算

离线用 Python 3.10+ 运行 `python3 -B check.py`，通过中央判分器做正负例并复核构题。两份聚合文件仅含充分统计量。脚本不调用模型。原始文件保留在本地缓存 `/private/tmp/xin-fab`，缓存可能被清理。

1. 在本机已有缓存时，用 `python3 -B check.py --extract` 从头重算，并直接用逐标签误差独立验证 PHM 2016 的分层结果。
2. 需要恢复原始输入时，运行 `python3 -B make.py --extract` 查询公开 Git blob 并核对哈希。PHM 2018 可用 `python3 -B ion.py --fetch`（需 requests、beautifulsoup4）从官方匿名下载页按字节范围提取。只读前 4 MiB，拒绝非 206 响应或哈希不符。不能通过时不替换为其他版本。两个脚本只读取 CSV 的文本内容，不解包到磁盘、不执行上游代码。

| 原始输入 | SHA-256 |
|---|---|
| CMP-training-000.csv | 230c447e1d5c25ab5063c97aea34059179f09084300f3d7a8c17e3d1e3e35bfb |
| CMP-training-removalrate.csv | 5b22c120de02adb950b9162a4a40d2cb14ad4458751b3f9747da708ad1c78178 |
| PHM 2018 官方压缩前 4 MiB | 2c0aec56c8f868298a8307cbf06d3ff32c7a7154d77d03a58120022dccb17f10 |
