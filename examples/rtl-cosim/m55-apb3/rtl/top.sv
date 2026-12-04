// Original X-Verse reference IP. Register contract: contracts/reference-platform.md.
module top (
    input  logic        clk,
    input  logic        rst,
    input  logic [7:0]  paddr,
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] pwdata,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr,
    output logic        irq
);
    logic [31:0] operand_a;
    logic [31:0] operand_b;
    logic [31:0] operation_result;
    logic [31:0] result;
    logic [3:0] remaining;
    logic done;
    logic pending;
    logic irq_enable;
    logic busy;

    assign busy = (remaining != 4'd0);
    assign irq = pending && irq_enable;
    assign pready = 1'b1;
    assign pslverr = 1'b0;

    always_comb begin
        case (paddr)
            8'h00: prdata = 32'h58565254;
            8'h04: prdata = operand_a;
            8'h08: prdata = operand_b;
            8'h0c: prdata = {30'd0, irq_enable, 1'b0};
            8'h10: prdata = {30'd0, done, busy};
            8'h14: prdata = result;
            8'h18: prdata = {31'd0, pending};
            default: prdata = 32'd0;
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            operand_a <= 32'd0;
            operand_b <= 32'd0;
            operation_result <= 32'd0;
            result <= 32'd0;
            remaining <= 4'd0;
            done <= 1'b0;
            pending <= 1'b0;
            irq_enable <= 1'b0;
        end else begin
            if (psel && penable && pwrite) begin
                case (paddr)
                    8'h04: operand_a <= pwdata;
                    8'h08: operand_b <= pwdata;
                    8'h0c: begin
                        irq_enable <= pwdata[1];
                        if (pwdata[0] && !busy) begin
                            // Snapshot the operation; later operand writes do not affect it.
                            operation_result <= operand_a + operand_b;
                            remaining <= 4'd8;
                            done <= 1'b0;
                            pending <= 1'b0;
                        end
                    end
                    8'h18: if (pwdata[0]) pending <= 1'b0;
                    default: begin end
                endcase
            end

            if (busy) begin
                remaining <= remaining - 4'd1;
                if (remaining == 4'd1) begin
                    result <= operation_result;
                    done <= 1'b1;
                    // A new completion wins over a coincident W1C acknowledgement.
                    pending <= 1'b1;
                end
            end
        end
    end
endmodule
