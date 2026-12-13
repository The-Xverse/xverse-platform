#include <cstdint>
#include <verilated.h>

#include "Vtop.h"
#include "src/buses/apb3.h"
#include "src/renode_bus.h"

namespace {
Vtop* model = nullptr;
RenodeAgent* agent = nullptr;

void evaluate()
{
    model->eval();
    // RenodeAgent does not automatically sample registered interrupt pins.
    // Sample after every half-cycle, including MMIO-driven RTL clock progress.
    agent->handleInterrupts();
}

class ReferenceAPB3 final : public APB3 {
public:
    void write(int width, uint64_t address, uint64_t value) override
    {
        check_access(width, address);
        APB3::write(width, address, value);
    }

    uint64_t read(int width, uint64_t address) override
    {
        check_access(width, address);
        return APB3::read(width, address);
    }

private:
    static void check_access(int width, uint64_t address)
    {
        // Upstream APB3 uses an 8-bit address and 32-bit data. Reject unsupported
        // accesses before it can silently truncate addresses or alias registers.
        if (width != 4 || address > 0xfcu || (address & 3u) != 0u) {
            throw "X-Verse reference IP requires aligned 32-bit accesses within 256 bytes";
        }
    }
};
} // namespace

RenodeAgent* Init()
{
    // Construct after Verilator's own static initialization, with native-library
    // lifetime. The platform owns exactly one reference IP instance.
    static VerilatedContext context;
    static Vtop top(&context);
    static RenodeAgent native_agent;
    model = &top;
    agent = &native_agent;

    top.clk = 0;
    top.rst = 0;
    top.psel = 0;
    top.penable = 0;
    top.pwrite = 0;
    top.paddr = 0;
    top.pwdata = 0;

    agent->connectNative();
    auto* bus = new ReferenceAPB3;
    bus->pclk = &top.clk;
    bus->prst = &top.rst; // Active-high reset; no RESET_ACTIVE_LOW definition.
    bus->paddr = &top.paddr;
    bus->psel = &top.psel;
    bus->penable = &top.penable;
    bus->pwrite = &top.pwrite;
    bus->pwdata = &top.pwdata;
    bus->pready = &top.pready;
    bus->prdata = &top.prdata;
    bus->pslverr = &top.pslverr;
    bus->evaluateModel = &evaluate;
    agent->addBus(bus);
    agent->registerInterrupt(&top.irq, 0);
    return agent;
}
