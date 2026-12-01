module arbiter (
    input logic clk, rst,
    input logic [3:0] req,
    output logic [3:0] grant
);
    logic [1:0] cursor;
    integer offset, index;
    always @* begin
        grant = 0;
        for (offset = 0; offset < 4; offset = offset+1) begin
            index = (int'(cursor)+offset) % 4;
            if (grant == 0 && req[index])
                grant[index] = 1'b1;
        end
    end

    always @(posedge clk) begin
        if (rst)
            cursor <= 0;
        else begin
            case (grant)
                4'b0001: cursor <= 1;
                4'b0010: cursor <= 2;
                4'b0100: cursor <= 3;
                4'b1000: cursor <= 0;
                default: cursor <= cursor;
            endcase
        end
    end
endmodule
