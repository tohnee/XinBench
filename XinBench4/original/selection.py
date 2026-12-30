"""Manual coverage specification. No model output or verdict enters selection."""

CORE = {
    "verified/chipbench/dataset_debug_zero_shot_timing/Prob030_simple_implementation_RAM": "RAM 时序缺陷修复",
    "verified/rtllm/asyn_fifo": "异步 FIFO 跨时钟域实现",
    "verified/cvdp_copilot_sdram_controller_0001": "SDRAM 自动刷新与读写，Verified 题面",
    "cvdp/cvdp_copilot_sdram_controller_0001": "SDRAM 自动刷新与读写，原始题面，3.0 前已收录",
    "verified/cvdp_agentic_dual_port_memory_0004": "双端口存储器 ECC 修改",
    "verified/cvdp_copilot_write_through_data_direct_mapped_cache_0012": "直写缓存 Lint 修复",
    "extension/cvdp_agentic_heavy_async-fifo_0001": "异步 FIFO 工程调试",
    "extension/cvdp_agentic_heavy_ddr4_controller_0009": "DDR4 项目索引仲裁局部逻辑，非时序签核",
    "silicon/case_7004": "DCCM SECDED 与原子读改写",
    "silicon/case_21021": "外存虚拟 FIFO 与 AXI 写提交顺序",
    "verified/cvdp_copilot_scrambler_0024": "数据通路扰码器面积优化，PPA 代理，非存储器件指标",
}
