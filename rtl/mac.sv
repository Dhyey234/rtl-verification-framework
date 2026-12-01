module mac #(
    parameter integer OPERAND_WIDTH = 4,
    parameter integer ACC_WIDTH = 8
)(
    input logic clk, rst, enable, clear,
    input logic [OPERAND_WIDTH-1:0] a, b,
    output logic [ACC_WIDTH-1:0] result,
    output logic overflow
);
    wire [2*OPERAND_WIDTH-1:0] product = a * b;
    localparam integer SUM_WIDTH = (ACC_WIDTH > 2*OPERAND_WIDTH ?
                                    ACC_WIDTH : 2*OPERAND_WIDTH) + 1;
    wire [SUM_WIDTH-1:0] total = SUM_WIDTH'(result) + SUM_WIDTH'(product);

    always @(posedge clk) begin
        if (rst || clear) begin
            result <= 0;
            overflow <= 0;
        end else if (enable) begin
            result <= total[ACC_WIDTH-1:0];
            overflow <= |total[SUM_WIDTH-1:ACC_WIDTH];
        end else begin
            overflow <= 0;
        end
    end
endmodule
