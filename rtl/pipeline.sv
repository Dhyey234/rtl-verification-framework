module pipeline #(
    parameter integer WIDTH = 8
)(
    input logic clk, rst, in_valid, out_ready,
    input logic [WIDTH-1:0] in_data,
    output wire in_ready, out_valid,
    output wire [WIDTH-1:0] out_data
);
    logic first_valid, last_valid;
    logic [WIDTH-1:0] first_data, last_data;
    wire last_ready = !last_valid || out_ready;
    assign in_ready = !first_valid || last_ready;
    assign out_valid = last_valid;
    assign out_data = last_valid ? last_data : '0;

    always @(posedge clk) begin
        if (rst) begin
            first_valid <= 0;
            last_valid <= 0;
        end else begin
            if (last_ready) begin
                last_valid <= first_valid;
                if (first_valid)
                    last_data <= first_data;
            end
            if (in_ready) begin
                first_valid <= in_valid;
                if (in_valid)
                    first_data <= in_data;
            end
        end
    end
endmodule
