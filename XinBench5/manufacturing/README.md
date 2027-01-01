# 器件与制造

公开六道任务和训练、公开反馈用的派生数据。终验必须另备与承诺摘要一致的本地材料，未配置时返回空判决。原始扫描、SECOM 原始文件、私有分组及重建脚本不随附。

## 数据与修改

- Google LLC、SkyWater Technology Foundry、CoolCAD Electronics LLC，[SKY130 原始测试片测量，固定提交 1f7214f](https://github.com/google/skywater-pdk-sky130-raw-data/tree/1f7214f2f81a0629303947a07e1ec00a28ae8a33)，附 [Apache-2.0](LICENSE-SKY130.txt)。仅取标识以 8 开头的四位测试结构、单管 m1 和规定尺寸。按列名解析，电流换算为 μA，p 管反号，偏压按绝对值表示，自行插值、归一化、汇总。128 对原始扫描，每对 222+444 点。DEV-PAIR 的错接是对真实测量人为置换。DEV-IV 仅外推宽度和体偏压，L 固定。阈值和紧凑模型由本题定义，不是工艺签核模型，不能用于 DRAM 良率推断。
- Michael McCann、Adrian Johnston，[SECOM，UCI，2008](https://doi.org/10.24432/C54305)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。原表实际有 590 列测量，另表给 −1 通过、+1 失败及时间戳。使用所有 1,567 行，按 7–8 月、9 月、10 月划分，标准化仅拟合训练期。自编任务进行了分组、裁剪或二阶矩汇总。旧版 1.0 曾使用该来源第 1、73 列的 34 行，均落在本次训练期。新题不使用那两列。复核实验基率先验为设定的情景条件，匿名信号不能证实在实际换批时已可见。
