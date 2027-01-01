# DRAM 器件、测试及非易失存储
八道可公开的题面提供约束与目标复算。满分须达到多个目标的全局最优，公开检查仅能判可行性。其他四题只保留任务约束、目录与指纹，不提供输入记录、终验目标或参考实现。

- D-BIN、D-PAT、CP-SEQ 使用 [CMU SAFARI，2016](https://github.com/CMU-SAFARI/DRAM-Latency-Variation-Study/tree/1eabc9b13501cd046364b6600d23a1b52d6be250) A、B 组的派生整数统计量，见 [BSD-3-Clause](LICENSE-latency)。未分发原始扫描。
- N-LAYER、N-STRIPE、SSD-GC 来源为严强，[YMTC 128 Layer 3D NAND Flash Single Event Effect Data](https://doi.org/10.57760/sciencedb.space.02792)，Science Data Bank，2025，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。从 Cl_TLC 位图及层曲线聚合、折算评分输入。调度、GC 资源与时延约束由本题设定。
- D-ACT、D-SENSE 使用事件重放和电荷共享代理。CP 与 FT 所需测试是基于研究数据的工程决策，不能直接估计出货风险。
