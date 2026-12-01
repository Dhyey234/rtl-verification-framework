module fifo #(
    parameter integer WIDTH = 8,
    parameter integer DEPTH = 4
)(
    input logic clk, rst, push, pop,
    input logic [WIDTH-1:0] data_in,
    output wire empty, full,
    output wire [WIDTH-1:0] data_out
);
    integer count, head, tail;
    logic [WIDTH-1:0] storage [0:DEPTH-1];
    wire take = pop && count != 0;
    wire put = push && (count < DEPTH || take);
    assign empty = count == 0;
    assign full = count == DEPTH;
    assign data_out = empty ? '0 : storage[head];

    always @(posedge clk) begin
        if (rst) begin
            head <= 0;
            tail <= 0;
            count <= 0;
        end else begin
            if (put) begin
                storage[tail] <= data_in;
                tail <= tail == DEPTH-1 ? 0 : tail+1;
            end
            if (take)
                head <= head == DEPTH-1 ? 0 : head+1;
            case ({put, take})
                2'b10: count <= count+1;
                2'b01: count <= count-1;
                default: count <= count;
            endcase
        end
    end
endmodule
