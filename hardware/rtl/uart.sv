module uart (
  input  logic        clk_i, rst_ni,
  input  logic        req_i, we_i,
  input  logic [4:0]  addr_i,
  input  logic [31:0] wdata_i,
  output logic [31:0] rdata_o,
  output logic        tx_o,
  output logic        push_o, frame_o
);
  logic [7:0] fifo [8];
  logic [2:0] wp, rp;
  logic [3:0] cnt, bitn;
  logic [15:0] clocks_per_bit_minus_one, tick;
  logic en, par_en, par_odd, active;
  logic [10:0] sh;

  wire full  = cnt == 8;
  wire empty = cnt == 0 && !active;
  wire wr    = req_i && we_i && addr_i == 5'h00;
  wire has_room = cnt != 8;
  wire push  = wr && has_room;
  wire pop   = en && !active && cnt != 0;
  wire [7:0] head = fifo[rp];
  wire parity = (^head) ^ par_odd;
  wire bit_elapsed = tick == clocks_per_bit_minus_one;

  assign tx_o    = active ? sh[0] : 1'b1;
  assign push_o  = wr;
  assign frame_o = pop;

  always_comb unique case (addr_i)
    5'h04: rdata_o = {30'b0, empty, full};
    5'h08: rdata_o = {16'b0, clocks_per_bit_minus_one};
    5'h0C: rdata_o = {29'b0, par_odd, par_en, en};
    default: rdata_o = '0;
  endcase

  always_ff @(posedge clk_i or negedge rst_ni)
    if (!rst_ni) begin
      wp <= 0;
      rp <= 0;
      cnt <= 0;
      bitn <= 0;
      clocks_per_bit_minus_one <= 16'd15;
      tick <= 0;
      en <= 0;
      par_en <= 0;
      par_odd <= 0;
      active <= 0;
      sh <= '1;
      for (int i = 0; i < 8; i++) fifo[i] <= 0;
    end else begin
      if (req_i && we_i) unique case (addr_i)
        5'h08: clocks_per_bit_minus_one <= wdata_i[15:0];
        5'h0C: {par_odd, par_en, en} <= wdata_i[2:0];
        default: ;
      endcase
      if (push) begin
        fifo[wp] <= wdata_i[7:0];
        wp <= wp + 1;
      end
      cnt <= cnt + 4'(push) - 4'(pop);
      if (pop) begin
        rp <= rp + 1;
        active <= 1;
        tick <= 0;
        sh   <= par_en ? {1'b1, parity, head, 1'b0} : {2'b11, head, 1'b0};
        bitn <= par_en ? 4'd11 : 4'd10;
      end else if (active) begin
        if (!en) active <= 0;
        else if (bit_elapsed) begin
          tick <= 0;
          sh <= {1'b1, sh[10:1]};
          bitn <= bitn - 1;
          if (bitn == 1) active <= 0;
        end else tick <= tick + 1;
      end
    end
endmodule
