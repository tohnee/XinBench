# 补取 SLC 后的全量快照

本目录补齐初始 9 份快照以外的两份 SLC 位图。原八道任务及已冻结的输入、答案、原始九件、版本清单均未改动。新增图只作资料扩展和交叉核验。原目录 README 与 evidence.json 的 9/11 反映出题当时的取样范围，当前本数据集的核验范围为 **11/11，56,532,989 字节**。这是 ScienceDB 这份辐照数据的全量，NBS 的另一套阵列数据不在此内。

严强，*YMTC 128 Layer 3D NAND Flash Single Event Effect Data*，Science Data Bank，V1，2025-05-12。[官方数据页](https://www.scidb.cn/detail?dataSetId=69ddb9b76fd14b20a5e3740a7b37190b) · [DOI](https://doi.org/10.57760/sciencedb.space.02792) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。2026-12-30 从公开网页下载，保留原始 FIG。衍生内容包括数值提取、稀疏化、按层计数及共同窗口集合比较。

| 文件 | 字节 | 层 × 列 | 实际列范围，含两端 | 有限标记数 |
|---|---:|---:|---:|---:|
| Bit_Error_Map_Cl_SLC.fig | 14,151,472 | 128 × 40,001 | 10000–50000 | 502 |
| Bit_Error_Map_Cl_SLC_1.fig | 13,311,104 | 128 × 37,457 | 10000–47456 | 452 |

两图横轴覆盖范围不同。限定共同窗口后，第一图有 481 处，第二图有 452 处，交集 245 处，分别独有 236、207 处。交集只代表同坐标标记。文件未提供足以认定同芯片、同单元或同剂量重复测试的完整实验身份信息。未标点是原图 NaN，不能直接解释为实测无错。

## 文件与复算

* `manifest.json` 以相对于本目录的路径为键，含 11 件的官网 MD5、自算 SHA-256、字节数。新增两件在本目录 `raw/`，其他九件在 `../raw/`。
* `observed.json` 是单独两图的完整稀疏表示。每图 `shape` 规定矩阵维度，层号从 128 递减到 1，列号从 `column_first` 连续递增到 `column_last`。横坐标就是列号。纵坐标矩阵默认 NaN，`points` 中每对 [层号,列号] 对应的纵坐标为该层号。`counts_layer_1_to_128` 按层号升序另存计数。
* `evidence.json` 汇总来源与交集。`checked.log` 为独立复核结果。

在本目录运行。已有原件时不需要重新下载。缺少补充文件时可用 `python3 -B fetch_slc.py` 通过 ScienceDB 公共下载按钮取得。提取器仅用 SciPy 读取嵌入矩阵；复核器以 Python 标准库独立解压与逐点核对，不执行原图代码。

```sh
python3 -B extract_slc.py
python3 -B verify_slc.py
```
