#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <string>

#include <verilated.h>
#include "Vtop.h"

namespace {
constexpr uint8_t ID = 0x00;
constexpr uint8_t A = 0x04;
constexpr uint8_t B = 0x08;
constexpr uint8_t CONTROL = 0x0c;
constexpr uint8_t STATUS = 0x10;
constexpr uint8_t RESULT = 0x14;
constexpr uint8_t PENDING = 0x18;

void require(bool condition, const std::string& message)
{
    if (!condition) {
        throw std::runtime_error(message);
    }
}

class Fixture {
public:
    Fixture() : top(&context)
    {
        top.clk = 0;
        top.rst = 0;
        top.psel = 0;
        top.penable = 0;
        top.pwrite = 0;
        top.paddr = 0;
        top.pwdata = 0;
        reset();
    }

    void tick(unsigned count = 1)
    {
        for (unsigned i = 0; i < count; ++i) {
            top.clk = 0;
            top.eval();
            top.clk = 1;
            top.eval();
            top.clk = 0;
            top.eval();
        }
    }

    void reset()
    {
        top.psel = 0;
        top.penable = 0;
        top.rst = 1;
        tick();
        top.rst = 0;
        tick();
    }

    void write(uint8_t address, uint32_t value)
    {
        setup(address, true, value);
        top.penable = 1;
        top.eval();
        require(top.pready && !top.pslverr, "APB write response");
        tick();
        finish();
    }

    uint32_t read(uint8_t address)
    {
        setup(address, false, 0);
        top.penable = 1;
        top.eval();
        require(top.pready && !top.pslverr, "APB read response");
        const uint32_t value = top.prdata;
        tick();
        finish();
        return value;
    }

    // Observe the decoded STATUS combinational output without advancing time.
    // Normal reads/writes above remain APB setup/access transactions.
    uint32_t observe_status()
    {
        top.paddr = STATUS;
        top.eval();
        return top.prdata;
    }

    bool irq() const { return top.irq != 0; }

private:
    void setup(uint8_t address, bool write_access, uint32_t value)
    {
        top.paddr = address;
        top.pwrite = write_access;
        top.pwdata = value;
        top.psel = 1;
        top.penable = 0;
        tick();
    }

    void finish()
    {
        top.psel = 0;
        top.penable = 0;
        top.eval();
    }

    VerilatedContext context;
    Vtop top;
};

void reset_and_reserved_registers()
{
    Fixture f;
    require(f.read(ID) == 0x58565254u, "identity");
    for (uint8_t address : {A, B, CONTROL, STATUS, RESULT, PENDING}) {
        require(f.read(address) == 0, "mutable register reset");
    }
    require(!f.irq(), "IRQ reset");
    f.write(ID, 0);
    f.write(0xfc, 0xffffffffu);
    require(f.read(ID) == 0x58565254u, "identity is read-only");
    require(f.read(0xfc) == 0, "reserved register reads zero");
}

void completion_latency_and_overflow()
{
    Fixture f;
    f.write(A, 0xffffffffu);
    f.write(B, 2);
    f.write(CONTROL, 1);
    require(f.observe_status() == 1, "START makes BUSY immediately");
    for (unsigned cycle = 1; cycle < 8; ++cycle) {
        f.tick();
        require(f.observe_status() == 1, "operation completes too early");
    }
    f.tick();
    require(f.observe_status() == 2, "operation completes on eighth edge");
    require(f.read(RESULT) == 1, "32-bit modulo arithmetic");
    require(f.read(PENDING) == 1, "completion remains pending while masked");
    require(!f.irq(), "masked completion does not assert IRQ");
}

void busy_start_and_operand_snapshot()
{
    Fixture f;
    f.write(A, 7);
    f.write(B, 11);
    f.write(CONTROL, 1);
    f.write(A, 100);
    f.write(B, 200);
    f.write(CONTROL, 1); // Still busy; must not restart the original operation.
    f.tick(2);
    require(f.observe_status() == 2, "busy START does not postpone completion");
    require(f.read(RESULT) == 18, "busy operand writes do not affect snapshot");
    f.write(CONTROL, 1);
    require(f.observe_status() == 1, "accepted START clears old DONE");
    require(f.read(PENDING) == 0, "accepted START clears old pending");
    f.tick(8);
    require(f.read(RESULT) == 300, "next operation uses updated operands");
}

void interrupt_mask_and_acknowledge()
{
    Fixture f;
    f.write(A, 0x12345678u);
    f.write(B, 0x11111111u);
    f.write(CONTROL, 1);
    f.tick(8);
    f.write(CONTROL, 2);
    require(f.irq(), "enabling IRQ exposes pending completion");
    f.write(CONTROL, 0);
    require(!f.irq() && f.read(PENDING) == 1, "masking preserves pending");
    f.write(CONTROL, 2);
    f.write(PENDING, 0);
    require(f.irq(), "zero acknowledgement preserves pending");
    f.write(PENDING, 1);
    require(!f.irq(), "W1C lowers level IRQ");
    require(f.read(PENDING) == 0 && f.read(STATUS) == 2, "W1C does not clear DONE");
    require(f.read(RESULT) == 0x23456789u, "interrupt operation arithmetic");
}

void completion_wins_over_w1c()
{
    Fixture f;
    f.write(A, 20);
    f.write(B, 22);
    f.write(CONTROL, 3);
    f.tick(6);
    // Setup is edge seven; the W1C write is accepted at completion edge eight.
    f.write(PENDING, 1);
    require(f.irq() && f.read(PENDING) == 1, "new completion wins simultaneous W1C");
    require(f.read(RESULT) == 42, "coincident W1C keeps completed result");
    f.write(CONTROL, 3);
    require(!f.irq(), "new START clears prior pending IRQ");
}

void reset_aborts_operation()
{
    Fixture f;
    f.write(A, 1);
    f.write(B, 2);
    f.write(CONTROL, 3);
    f.tick(3);
    f.reset();
    f.tick(10);
    require(f.read(RESULT) == 0 && f.read(STATUS) == 0 && f.read(PENDING) == 0,
            "reset aborts in-flight operation");
    require(f.read(CONTROL) == 0 && !f.irq(), "reset clears interrupt mask and level");
}
} // namespace

int main()
{
    try {
        reset_and_reserved_registers();
        completion_latency_and_overflow();
        busy_start_and_operand_snapshot();
        interrupt_mask_and_acknowledge();
        completion_wins_over_w1c();
        reset_aborts_operation();
        std::cout << "PASS: six RTL contract scenarios (reset, APB, arithmetic, busy, IRQ, W1C)\n";
        return EXIT_SUCCESS;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return EXIT_FAILURE;
    }
}
