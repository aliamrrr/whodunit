module soc import ibex_pkg::*; (
  input  logic        clk_i, rst_ni,
  output logic        uart_tx_o, spi_sck_o, spi_mosi_o, spi_cs_no,
  input  logic        spi_miso_i,
  output logic        d_req_o, d_we_o,
  output logic [31:0] d_addr_o, d_wdata_o, d_rdata_o,
  output logic        dma_we_o,
  output logic [31:0] dma_addr_o, dma_wdata_o,
  output logic [3:0]  dma_be_o,
  output logic        dma_start_o, dma_done_o, uart_push_o, uart_frame_o, spi_xfer_o, spi_sample_o, irq_o
);
  logic [31:0] mem [16384];
  logic ireq, irv, dreq, dwe, drv;
  logic [31:0] iaddr, irdata, daddr, dwdata, drdata, rd_n;
  logic [3:0] dbe;
  logic [31:0] dma_rd, uart_rd, spi_rd;
  logic dma_irq;

  wire is_ram  = daddr[31:16] == 16'h0010;
  wire is_dma  = daddr[31:12] == 20'h10000;
  wire is_uart = daddr[31:12] == 20'h10001;
  wire is_spi  = daddr[31:12] == 20'h10002;

  assign rd_n = is_ram  ? mem[daddr[15:2]]
              : is_dma  ? dma_rd
              : is_uart ? uart_rd
              : is_spi  ? spi_rd
              : 32'h0;

  always_ff @(posedge clk_i or negedge rst_ni)
    if (!rst_ni) begin
      irv <= 0;
      drv <= 0;
      irdata <= 0;
      drdata <= 0;
    end else begin
      irv <= ireq;
      drv <= dreq;
      irdata <= mem[iaddr[15:2]];
      drdata <= rd_n;
    end

  always_ff @(posedge clk_i) begin
    if (dreq && dwe && is_ram)
      for (int i = 0; i < 4; i++)
        if (dbe[i]) mem[daddr[15:2]][8*i +: 8] <= dwdata[8*i +: 8];
    if (dma_we_o)
      for (int i = 0; i < 4; i++)
        if (dma_be_o[i]) mem[dma_addr_o[15:2]][8*i +: 8] <= dma_wdata_o[8*i +: 8];
  end

  dma u_dma (
    .clk_i, .rst_ni,
    .req_i(dreq && is_dma), .we_i(dwe), .addr_i(daddr[4:0]), .wdata_i(dwdata), .rdata_o(dma_rd),
    .mem_we_o(dma_we_o), .mem_addr_o(dma_addr_o), .mem_be_o(dma_be_o), .mem_wdata_o(dma_wdata_o),
    .mem_rdata_i(mem[dma_addr_o[15:2]]),
    .irq_o(dma_irq), .job_start_o(dma_start_o), .job_done_o(dma_done_o)
  );

  uart u_uart (
    .clk_i, .rst_ni,
    .req_i(dreq && is_uart), .we_i(dwe), .addr_i(daddr[4:0]), .wdata_i(dwdata), .rdata_o(uart_rd),
    .tx_o(uart_tx_o), .push_o(uart_push_o), .frame_o(uart_frame_o)
  );

  spi u_spi (
    .clk_i, .rst_ni,
    .req_i(dreq && is_spi), .we_i(dwe), .addr_i(daddr[4:0]), .wdata_i(dwdata), .rdata_o(spi_rd),
    .sck_o(spi_sck_o), .mosi_o(spi_mosi_o), .cs_no(spi_cs_no), .miso_i(spi_miso_i),
    .xfer_o(spi_xfer_o), .sample_o(spi_sample_o)
  );

  assign {d_req_o, d_we_o, d_addr_o, d_wdata_o, d_rdata_o, irq_o} = {dreq, dwe, daddr, dwdata, rd_n, dma_irq};

  ibex_top #(.RV32M(RV32MFast), .RegFile(RegFileFF)) u_ibex (
    .clk_i, .rst_ni, .test_en_i(1'b0), .scan_rst_ni(1'b1),
    .ram_cfg_icache_tag_i('0), .ram_cfg_icache_data_i('0),
    .cheriot_enable_i(IbexMuBiOff), .cheriot_enable_shadow_i(IbexMuBiOff), .cheriot_enable_cmp_i(IbexMuBiOff),
    .hart_id_i(32'h0), .boot_addr_i(32'h0010_0000), .trvk_heap_base_addr_i('0),
    .instr_req_o(ireq), .instr_gnt_i(1'b1), .instr_rvalid_i(irv), .instr_addr_o(iaddr),
    .instr_rdata_i(irdata), .instr_rdata_intg_i('0), .instr_err_i(1'b0),
    .data_req_o(dreq), .data_gnt_i(1'b1), .data_rvalid_i(drv), .data_we_o(dwe), .data_be_o(dbe),
    .data_addr_o(daddr), .data_wdata_o(dwdata), .data_rdata_i(drdata), .data_rdata_intg_i('0),
    .data_tag_i(IbexMuBiOff), .data_err_i(1'b0),
    .trvk_revbm_gnt_i(1'b0), .trvk_revbm_rvalid_i(1'b0), .trvk_revbm_rdata_i('0),
    .trvk_revbm_rdata_intg_i('0), .trvk_revbm_err_i(1'b0),
    .irq_software_i(1'b0), .irq_timer_i(1'b0), .irq_external_i(1'b0), .irq_fast_i({14'b0, dma_irq}), .irq_nm_i(1'b0),
    .scramble_key_valid_i(1'b0), .scramble_key_i('0), .scramble_nonce_i('0), .debug_req_i(1'b0),
    .fetch_enable_i(IbexMuBiOn), .mcounteren_writable_i(IbexMuBiOff)
  );
endmodule
