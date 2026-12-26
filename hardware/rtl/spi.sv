module spi (
  input  logic        clk_i, rst_ni,
  input  logic        req_i, we_i,
  input  logic [4:0]  addr_i,
  input  logic [31:0] wdata_i,
  output logic [31:0] rdata_o,
  output logic        sck_o, mosi_o, cs_no,
  input  logic        miso_i,
  output logic        xfer_o, sample_o
);
  logic en, busy, rxvalid;
  logic [7:0] half_period_minus_one, tick, tx, rx;
  logic [3:0] n;

  wire busy_seen = busy;
  wire din = miso_i;
  wire half_period_elapsed = tick == half_period_minus_one;

  assign mosi_o   = tx[7];
  assign xfer_o   = req_i && we_i && addr_i == 5'h00;
  assign sample_o = busy && half_period_elapsed && !sck_o;

  always_comb unique case (addr_i)
    5'h04: rdata_o = {24'b0, rx};
    5'h08: rdata_o = {30'b0, rxvalid, busy_seen};
    5'h0C: rdata_o = {16'b0, half_period_minus_one, 7'b0, en};
    5'h10: rdata_o = {31'b0, !cs_no};
    default: rdata_o = '0;
  endcase

  always_ff @(posedge clk_i or negedge rst_ni)
    if (!rst_ni) begin
      en <= 0;
      busy <= 0;
      rxvalid <= 0;
      half_period_minus_one <= 8'd3;
      tick <= 0;
      tx <= 0;
      rx <= 0;
      n <= 0;
      sck_o <= 0;
      cs_no <= 1;
    end else begin
      if (req_i && !we_i && addr_i == 5'h04) rxvalid <= 0;
      if (req_i && we_i) unique case (addr_i)
        5'h0C: begin
          en <= wdata_i[0];
          half_period_minus_one <= wdata_i[15:8];
        end
        5'h10: cs_no <= !wdata_i[0];
        default: ;
      endcase
      if (xfer_o && en && !busy) begin
        busy <= 1;
        tx <= wdata_i[7:0];
        tick <= 0;
        n <= 4'd8;
      end else if (busy) begin
        if (half_period_elapsed) begin
          tick <= 0;
          sck_o <= !sck_o;
          if (!sck_o) rx <= {rx[6:0], din};
          else begin
            tx <= {tx[6:0], 1'b0};
            n <= n - 1;
            if (n == 1) begin
              busy <= 0;
              rxvalid <= 1;
            end
          end
        end else tick <= tick + 1;
      end
    end
endmodule
