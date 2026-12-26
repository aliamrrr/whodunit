module dma (
  input  logic        clk_i, rst_ni,
  input  logic        req_i, we_i,
  input  logic [4:0]  addr_i,
  input  logic [31:0] wdata_i,
  output logic [31:0] rdata_o,
  output logic        mem_we_o,
  output logic [31:0] mem_addr_o,
  output logic [3:0]  mem_be_o,
  output logic [31:0] mem_wdata_o,
  input  logic [31:0] mem_rdata_i,
  output logic        irq_o,
  output logic        job_start_o, job_done_o
);
  localparam int ChannelGrantCycles = 40;
  localparam int BeatCycles         = 6;

  typedef enum logic [1:0] {IDLE, SETUP, READ, WRITE} st_e;
  st_e st;
  logic [31:0] src, dst, len, s, d, rem, data;
  logic irq_en, done;
  logic [7:0] wait_q;

  wire word = (s[1:0] == 0) && (d[1:0] == 0) && (rem >= 4);
  wire [2:0] step = word ? 3'd4 : 3'd1;
  wire [31:0] rem_n = rem - 32'(step);
  wire last = rem_n == 0;
  wire start = req_i && we_i && addr_i == 5'h0C && wdata_i[0] && st == IDLE;
  wire [1:0] lane_dst = d[1:0];

  always_comb begin
    unique case (addr_i)
      5'h00: rdata_o = src;
      5'h04: rdata_o = dst;
      5'h08: rdata_o = len;
      5'h0C: rdata_o = {30'b0, irq_en, 1'b0};
      5'h10: rdata_o = {30'b0, done, st != IDLE};
      default: rdata_o = '0;
    endcase
  end

  assign mem_we_o    = st == WRITE && wait_q == 0;
  assign mem_addr_o  = st == WRITE ? {d[31:2], 2'b0} : {s[31:2], 2'b0};
  assign mem_be_o    = word ? 4'hF : 4'b0001 << lane_dst;
  assign mem_wdata_o = word ? data : {4{data[7:0]}};
  assign irq_o       = done && irq_en;
  assign job_start_o = start;
  assign job_done_o  = mem_we_o && last;

  always_ff @(posedge clk_i or negedge rst_ni)
    if (!rst_ni) begin
      st <= IDLE;
      src <= 0;
      dst <= 0;
      len <= 0;
      s <= 0;
      d <= 0;
      rem <= 0;
      data <= 0;
      irq_en <= 0;
      done <= 0;
      wait_q <= 0;
    end else begin
      if (req_i && we_i) unique case (addr_i)
        5'h00: src <= wdata_i;
        5'h04: dst <= wdata_i;
        5'h08: len <= wdata_i;
        5'h0C: irq_en <= wdata_i[1];
        5'h10: if (wdata_i[1]) done <= 0;
        default: ;
      endcase
      unique case (st)
        IDLE: if (start) begin
          s <= src;
          d <= dst;
          rem <= len;
          wait_q <= 8'(ChannelGrantCycles);
          st <= SETUP;
        end
        SETUP: if (wait_q != 0) wait_q <= wait_q - 1;
               else if (rem == 0) begin
                 st <= IDLE;
                 done <= 1;
               end else begin
                 st <= READ;
                 wait_q <= 8'(BeatCycles);
               end
        READ:  if (wait_q != 0) wait_q <= wait_q - 1;
               else begin
                 data <= word ? mem_rdata_i : mem_rdata_i >> (8 * s[1:0]);
                 wait_q <= 8'(BeatCycles);
                 st <= WRITE;
               end
        WRITE: if (wait_q != 0) wait_q <= wait_q - 1;
               else begin
                 s <= s + 32'(step);
                 d <= d + 32'(step);
                 rem <= rem_n;
                 if (last) begin
                   st <= IDLE;
                   done <= 1;
                 end else begin
                   st <= READ;
                   wait_q <= 8'(BeatCycles);
                 end
               end
      endcase
    end
endmodule
