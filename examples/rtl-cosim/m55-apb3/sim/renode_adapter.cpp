#include <cstdint>
#include <verilated.h>

#include "Vtop.h"
#include "src/buses/apb3.h"
#include "src/renode_bus.h"

#if VM_TRACE
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <climits>
#include <cstring>
#include <string>

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <verilated_vcd_c.h>
#endif

// Trace capability of this exact build, readable from the model bytes by the
// native qualifier and packager (feature 024, RV-T005). The trace-disabled
// recipe contains no trace code at all.
#if VM_TRACE
extern "C" __attribute__((used)) const char xverse_trace_capability[] = "xverse-trace-capability:vcd";
#else
extern "C" __attribute__((used)) const char xverse_trace_capability[] = "xverse-trace-capability:none";
#endif

namespace {
Vtop* model = nullptr;
RenodeAgent* agent = nullptr;

#if VM_TRACE
// Opt-in bounded VCD trace (runtime-and-evidence.md "M2 native trace
// configuration and closure"). Every limit, name and path below is a source
// constant; only the mode, run ID and capture nonce come from the closed child
// environment, and they are grammar-checked before any use.
namespace trace {

constexpr uint64_t kMaxBytes = 8388608;  // 8 MiB file cap
constexpr uint64_t kMaxCycles = 110000;  // completed rising edges
constexpr uint64_t kHalfPeriodNs = 500;  // local timestamp step per clock transition
constexpr uint64_t kCloseOffset = 0xfc;  // reference-wrapper sideband, not a DUT register
constexpr uint64_t kCloseValue = 0x58565443;
constexpr const char* kTraceTemporary = "trace.vcd.tmp";
constexpr const char* kTraceFinal = "trace.vcd";
constexpr const char* kStatusTemporary = "trace-status.json.tmp";
constexpr const char* kStatusFinal = "trace-status.json";
// Signal set reference-public-v1: the 20 leaf names of the owned rtl/top.sv.
constexpr const char* kSignals[] = {
    "clk", "rst", "paddr", "psel", "penable", "pwrite", "pwdata", "prdata", "pready", "pslverr",
    "irq", "operand_a", "operand_b", "operation_result", "result", "remaining", "done", "pending",
    "irq_enable", "busy",
};

struct Config {
    bool vcd = false;
    std::string run_id;
    std::string nonce;
};

bool portable_path(const std::string& path)
{
    if (path.empty() || path.size() > 4096 || path[0] != '/') return false;
    for (const char c : path) {
        const bool alnum = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
        if (!alnum && c != '_' && c != '-' && c != '.' && c != '/') return false;
    }
    return path.find("//") == std::string::npos && path.find("/./") == std::string::npos
        && path.find("/../") == std::string::npos;
}

bool regular_member(int directory, const char* name)
{
    struct stat info;
    return ::fstatat(directory, name, &info, AT_SYMLINK_NOFOLLOW) == 0 && S_ISREG(info.st_mode);
}

// The private command directory. The pinned Renode apphost changes its process
// working directory to its own runtime root before any script or native
// library runs, so the launch cwd is not the process cwd here. Both launchers
// (native harness and Studio) render run.resc into the private command
// directory, use that directory as the launch cwd and pass the absolute
// run.resc as the fixed final argument. Locate it from that argument only,
// fail closed, and return a directory descriptor (-1 disables tracing):
// absolute portable path ending in /run.resc whose directory has no symlink
// component (its realpath is itself), is not the Renode runtime root and is
// not inside it, is a real directory owned by this user, and holds regular
// run.resc and capture.py. The runtime root is derived independently of the
// working directory: the directory of realpath(/proc/self/exe), the apphost.
std::string runtime_root()
{
    char resolved[PATH_MAX];
    if (::realpath("/proc/self/exe", resolved) == nullptr) return std::string();
    std::string executable(resolved);
    const size_t slash = executable.rfind('/');
    if (slash == std::string::npos || slash == 0) return std::string();
    return executable.substr(0, slash);
}

bool inside_or_equal(const std::string& path, const std::string& root)
{
    return path == root || (path.size() > root.size() && path.compare(0, root.size(), root) == 0
                            && path[root.size()] == '/');
}

int open_command_directory()
{
    const int cmdline = ::open("/proc/self/cmdline", O_RDONLY | O_CLOEXEC);
    if (cmdline < 0) return -1;
    std::string bytes;
    char block[4096];
    while (bytes.size() <= 65536) {
        const ssize_t got = ::read(cmdline, block, sizeof block);
        if (got > 0) {
            bytes.append(block, static_cast<size_t>(got));
        } else if (!(got < 0 && errno == EINTR)) {
            break;
        }
    }
    ::close(cmdline);
    if (bytes.size() > 65536 || bytes.empty() || bytes.back() != '\0') return -1;
    bytes.pop_back();
    const size_t start = bytes.rfind('\0');
    const std::string last = start == std::string::npos ? bytes : bytes.substr(start + 1);
    const std::string suffix = "/run.resc";
    if (!portable_path(last) || last.size() <= suffix.size()
        || last.compare(last.size() - suffix.size(), suffix.size(), suffix) != 0) {
        return -1;
    }
    const std::string directory = last.substr(0, last.size() - suffix.size());
    char resolved[PATH_MAX];
    if (::realpath(directory.c_str(), resolved) == nullptr || directory != resolved) return -1;  // symlink component
    const std::string root = runtime_root();
    if (root.empty() || inside_or_equal(directory, root)) return -1;
    const int fd = ::open(directory.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return -1;
    struct stat info;
    struct stat rootInfo;
    const bool ok = ::fstat(fd, &info) == 0 && S_ISDIR(info.st_mode) && info.st_uid == ::geteuid()
        && regular_member(fd, "run.resc") && regular_member(fd, "capture.py")
        && ::stat(root.c_str(), &rootInfo) == 0 && !(rootInfo.st_dev == info.st_dev && rootInfo.st_ino == info.st_ino);
    if (!ok) {
        ::close(fd);
        return -1;
    }
    return fd;
}

bool valid_run_id(const char* value)
{
    // Existing runId grammar: [A-Za-z0-9][A-Za-z0-9._-]*, 1-128 characters.
    if (value == nullptr) return false;
    const size_t length = std::strlen(value);
    if (length < 1 || length > 128) return false;
    for (size_t i = 0; i < length; ++i) {
        const char c = value[i];
        const bool alnum = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
        if (!alnum && (i == 0 || (c != '.' && c != '_' && c != '-'))) return false;
    }
    return true;
}

bool valid_nonce(const char* value)
{
    if (value == nullptr || std::strlen(value) != 32) return false;
    for (size_t i = 0; i < 32; ++i) {
        const char c = value[i];
        if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
    }
    return true;
}

// Absent or "none" mode is trace-off (the retained standalone reference);
// an invalid mode or invalid metadata also disables native tracing, so no
// trace or status file is ever created for it.
Config read_config()
{
    Config config;
    const char* mode = std::getenv("XVERSE_TRACE_MODE");
    if (mode == nullptr || std::strcmp(mode, "vcd") != 0) return config;
    const char* run_id = std::getenv("XVERSE_TRACE_RUN_ID");
    const char* nonce = std::getenv("XVERSE_TRACE_NONCE");
    if (!valid_run_id(run_id) || !valid_nonce(nonce)) return config;
    config.vcd = true;
    config.run_id = run_id;
    config.nonce = nonce;
    return config;
}

enum class Reason { None, ByteCap, CycleCap, IoError, MissingSignals, CloseIncomplete };

const char* reason_name(Reason reason)
{
    switch (reason) {
    case Reason::ByteCap: return "byte-cap";
    case Reason::CycleCap: return "cycle-cap";
    case Reason::IoError: return "io-error";
    case Reason::MissingSignals: return "missing-signals";
    case Reason::CloseIncomplete: return "close-incomplete";
    default: return nullptr;
    }
}

// Bounded VerilatedVcdFile sink. Each header or dump/flush operation is one
// transaction: bytes are staged (never more than the remaining capacity) and
// reach the file only through commit(), so the cap is enforced before a write.
// write() always reports the full input length as consumed: returning 0 would
// make the pinned bufferFlush loop spin and a negative value would invoke its
// fatal handler. A discarded transaction or a write error disables the sink.
class BoundedVcdFile final : public VerilatedVcdFile {
public:
    BoundedVcdFile(int directory, uint64_t capacity) : m_directory(directory), m_capacity(capacity) {}
    ~BoundedVcdFile() override { close(); }

    bool open(const std::string& name) override
    {
        if (m_fd >= 0 || m_opened) return false;
        m_fd = ::openat(m_directory, name.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
        if (m_fd < 0) {
            fail(Reason::IoError);
            return false;
        }
        m_opened = true;
        return true;
    }

    void close() override
    {
        if (m_fd < 0) return;
        commit();  // any bytes the writer flushed while closing, if they fit
        struct stat info;
        if (::fstat(m_fd, &info) == 0) {
            m_diskBytes = static_cast<uint64_t>(info.st_size);
        } else {
            fail(Reason::IoError);
        }
        ::close(m_fd);
        m_fd = -1;
    }

    ssize_t write(const char* data, ssize_t length) override
    {
        if (length <= 0) return 0;
        if (m_fd < 0 || m_failure != Reason::None) return length;  // consumed and dropped
        const uint64_t room = m_capacity - m_committed - m_staged.size();
        if (static_cast<uint64_t>(length) > room) {
            m_staged.clear();
            fail(Reason::ByteCap);
            return length;
        }
        m_staged.append(data, static_cast<size_t>(length));
        return length;
    }

    // Write the staged transaction completely, or keep the file at the last
    // committed transaction boundary and disable the sink.
    bool commit()
    {
        if (m_fd < 0 || m_failure != Reason::None) {
            m_staged.clear();
            return false;
        }
        size_t done = 0;
        while (done < m_staged.size()) {
            const ssize_t got = ::write(m_fd, m_staged.data() + done, m_staged.size() - done);
            if (got > 0) {
                done += static_cast<size_t>(got);
            } else if (got < 0 && errno == EINTR) {
                continue;
            } else {
                fail(Reason::IoError);
                if (::ftruncate(m_fd, static_cast<off_t>(m_committed)) != 0) {
                    // The size on disk is measured at close either way.
                }
                m_staged.clear();
                return false;
            }
        }
        m_committed += done;
        m_staged.clear();
        return true;
    }

    const std::string& staged() const { return m_staged; }
    Reason failure() const { return m_failure; }
    bool opened() const { return m_opened; }
    uint64_t committed() const { return m_committed; }
    uint64_t diskBytes() const { return m_diskBytes; }

private:
    void fail(Reason reason)
    {
        if (m_failure == Reason::None) m_failure = reason;
    }

    int m_directory;
    uint64_t m_capacity;
    uint64_t m_committed = 0;
    uint64_t m_diskBytes = 0;
    std::string m_staged;
    int m_fd = -1;
    bool m_opened = false;
    Reason m_failure = Reason::None;
};

bool write_new(int directory, const char* name, const std::string& text)
{
    const int fd = ::openat(directory, name, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (fd < 0) return false;
    size_t done = 0;
    bool ok = true;
    while (done < text.size()) {
        const ssize_t got = ::write(fd, text.data() + done, text.size() - done);
        if (got > 0) {
            done += static_cast<size_t>(got);
        } else if (!(got < 0 && errno == EINTR)) {
            ok = false;
            break;
        }
    }
    if (::close(fd) != 0) ok = false;
    return ok;
}

bool publish(int directory, const char* temporary, const char* final_name)
{
    return ::renameat2(directory, temporary, directory, final_name, RENAME_NOREPLACE) == 0;
}

std::string decimal_or_null(bool present, uint64_t value)
{
    return present ? "\"" + std::to_string(value) + "\"" : std::string("null");
}

// One trace session per model, from local model construction to the sideband
// close. Time is local: timestamp 0 holds the constructed values before the
// first reset tick, and each clock transition advances 500 ns. Rising edges
// are counted from 0 before reset, including reset and bus-driven ticks.
class Session {
public:
    // directory: an owned descriptor of the private command directory, or -1.
    Session(const Config& config, int directory, uint64_t maxBytes, uint64_t maxCycles)
        : m_config(config), m_directory(directory), m_maxCycles(maxCycles), m_sink(directory, maxBytes),
          m_vcd(&m_sink)
    {
    }

    ~Session();

    void start(Vtop* top)
    {
        if (m_started) return;  // one header per session; a repeated call changes nothing
        m_started = true;
        m_lastClock = top->clk;
        top->trace(&m_vcd, 99);
        m_vcd.set_time_unit("1ns");
        m_vcd.set_time_resolution("1ns");
        m_vcd.open(kTraceTemporary);
        if (!m_vcd.isOpen()) {
            stop(Reason::IoError);
            return;
        }
        m_vcd.flush();  // header transaction
        const bool headerComplete = m_sink.failure() == Reason::None && header_has_signals(m_sink.staged());
        if (!m_sink.commit()) {
            stop(m_sink.failure());
            return;
        }
        m_header = true;
        if (!headerComplete) {
            stop(Reason::MissingSignals);
            return;
        }
        m_active = true;
        commit_dump(0);  // initial values at timestamp 0, cycle 0
    }

    // Called after every model evaluation with the clock value it evaluated.
    void after_evaluate(uint8_t clock)
    {
        const bool transition = clock != m_lastClock;
        if (transition) {
            m_lastClock = clock;
            if (clock) ++m_observed;
        }
        if (m_closed) return;
        if (m_active && m_capReached) {
            // Coverage ended at the falling edge of the last admitted cycle.
            stop(Reason::CycleCap);
            return;
        }
        if (!transition) return;  // no additional sample without a clock transition
        ++m_transitions;
        if (!m_active) return;
        commit_dump(m_transitions * kHalfPeriodNs);
        if (m_active && m_transitions >= 2 * m_maxCycles) m_capReached = true;
    }

    // Sideband close: idempotent; publishes the waveform, then the status.
    void close()
    {
        if (m_closed) return;
        m_closed = true;
        const uint64_t observedAtClose = m_observed;
        m_vcd.close();  // flushes nothing pending and closes the sink
        m_sink.close();
        Reason reason = m_reason;
        if (reason == Reason::None && m_sink.failure() != Reason::None) reason = m_sink.failure();
        const char* status = "complete";
        if (reason == Reason::MissingSignals || !m_dumped) {
            status = "unavailable";
        } else if (reason != Reason::None) {
            status = "partial";
        }
        const uint64_t size = m_sink.opened() ? m_sink.diskBytes() : 0;
        const char* reasonText = reason_name(reason);
        // Sorted-key compact JSON; every string value is grammar-checked ASCII.
        std::string json = "{\"captureNonce\":\"" + m_config.nonce + "\""
            + ",\"clockDomain\":\"rtl-reference-rising-edges\",\"includesReset\":true"
            + ",\"lastCycle\":" + decimal_or_null(m_dumped, m_committedCycles)
            + ",\"lastObservedCycle\":" + decimal_or_null(true, observedAtClose)
            + ",\"origin\":\"before-first-reset-tick\""
            + ",\"reason\":" + (reasonText ? "\"" + std::string(reasonText) + "\"" : std::string("null"))
            + ",\"runId\":\"" + m_config.run_id + "\""
            + ",\"schemaVersion\":\"xverse.hardware-trace/1.0\",\"signalSet\":\"reference-public-v1\""
            + ",\"sizeBytes\":" + std::to_string(size)
            + ",\"status\":\"" + status + "\""
            + ",\"tickMeaning\":\"completed-rising-edge\""
            + ",\"vcdTimescale\":" + (m_header ? std::string("\"1ns\"") : std::string("null")) + "}";
        // Status temporary after the stream is closed, then waveform, then status.
        if (!write_new(m_directory, kStatusTemporary, json)) return;
        if (m_sink.opened() && !publish(m_directory, kTraceTemporary, kTraceFinal)) return;
        publish(m_directory, kStatusTemporary, kStatusFinal);
    }

    uint64_t observed() const { return m_observed; }

private:
    static bool header_has_signals(const std::string& header)
    {
        // Leaf names of "$var <type> <bits> <code> <name> [range] $end" lines.
        for (const char* wanted : kSignals) {
            bool found = false;
            size_t position = 0;
            while (!found && (position = header.find("$var ", position)) != std::string::npos) {
                const size_t end = header.find('\n', position);
                const std::string line = header.substr(position, end == std::string::npos ? std::string::npos
                                                                                            : end - position);
                position = end == std::string::npos ? header.size() : end;
                size_t start = 0;
                std::string token;
                for (int field = 0; field < 5; ++field) {
                    while (start < line.size() && line[start] == ' ') ++start;
                    const size_t stop = line.find(' ', start);
                    token = line.substr(start, stop == std::string::npos ? std::string::npos : stop - start);
                    start = stop == std::string::npos ? line.size() : stop;
                }
                found = token == wanted;
            }
            if (!found) return false;
        }
        return true;
    }

    void commit_dump(uint64_t timestamp)
    {
        m_vcd.dump(timestamp);
        m_vcd.flush();
        if (m_sink.commit()) {
            m_dumped = true;
            m_committedCycles = m_observed;
        } else {
            stop(m_sink.failure());
        }
    }

    void stop(Reason reason)
    {
        if (m_reason == Reason::None) m_reason = reason;
        m_active = false;
    }

    Config m_config;
    int m_directory;
    uint64_t m_maxCycles;
    BoundedVcdFile m_sink;
    VerilatedVcdC m_vcd;
    uint8_t m_lastClock = 0;
    uint64_t m_transitions = 0;
    uint64_t m_observed = 0;
    uint64_t m_committedCycles = 0;
    bool m_started = false;
    bool m_dumped = false;
    bool m_header = false;
    bool m_active = false;
    bool m_capReached = false;
    bool m_closed = false;
    Reason m_reason = Reason::None;
};

} // namespace trace

trace::Session* session = nullptr;

// The global hook never outlives the session it names (static destruction).
trace::Session::~Session()
{
    if (session == this) session = nullptr;
}
#endif

void evaluate()
{
#if VM_TRACE
    const uint8_t clock = model->clk;
#endif
    model->eval();
    // RenodeAgent does not automatically sample registered interrupt pins.
    // Sample after every half-cycle, including MMIO-driven RTL clock progress.
    if (agent != nullptr) agent->handleInterrupts();
#if VM_TRACE
    if (session != nullptr) session->after_evaluate(clock);
#endif
}

class ReferenceAPB3 final : public APB3 {
public:
    void write(int width, uint64_t address, uint64_t value) override
    {
#if VM_TRACE
        // The exact trace-close sideband, only in vcd mode: no RTL tick and no
        // forwarding to top.sv. Any other access keeps the original behavior.
        if (session != nullptr && width == 4 && address == trace::kCloseOffset && value == trace::kCloseValue) {
            session->close();
            return;
        }
#endif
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

void reset_inputs(Vtop& top)
{
    top.clk = 0;
    top.rst = 0;
    top.psel = 0;
    top.penable = 0;
    top.pwrite = 0;
    top.paddr = 0;
    top.pwdata = 0;
}

void connect_bus(ReferenceAPB3& bus, Vtop& top)
{
    bus.pclk = &top.clk;
    bus.prst = &top.rst; // Active-high reset; no RESET_ACTIVE_LOW definition.
    bus.paddr = &top.paddr;
    bus.psel = &top.psel;
    bus.penable = &top.penable;
    bus.pwrite = &top.pwrite;
    bus.pwdata = &top.pwdata;
    bus.pready = &top.pready;
    bus.prdata = &top.prdata;
    bus.pslverr = &top.pslverr;
    bus.evaluateModel = &evaluate;
}
} // namespace

RenodeAgent* Init()
{
    // Construct after Verilator's own static initialization, with native-library
    // lifetime. The platform owns exactly one reference IP instance.
#if VM_TRACE
    static const trace::Config config = trace::read_config();
#endif
    static VerilatedContext context;
#if VM_TRACE
    if (config.vcd) context.traceEverOn(true);
#endif
    static Vtop top(&context);
    static RenodeAgent native_agent;
    model = &top;
    agent = &native_agent;
    reset_inputs(top);
#if VM_TRACE
    // A repeated Init() neither opens another directory nor restarts the trace.
    const int directory = config.vcd && session == nullptr ? trace::open_command_directory() : -1;
    if (directory >= 0) {
        // Constructed after the model, so it is destroyed first at exit; an
        // unclosed trace then leaves only its temporary file, never a status.
        // Without a verified command directory no trace file is created at
        // all and the sideband stays an ordinary reserved write.
        static trace::Session native_session(config, directory, trace::kMaxBytes, trace::kMaxCycles);
        session = &native_session;
        session->start(&top);
    }
#endif

    agent->connectNative();
    auto* bus = new ReferenceAPB3;
    connect_bus(*bus, top);
    agent->addBus(bus);
    agent->registerInterrupt(&top.irq, 0);
    return agent;
}

#if VM_TRACE
// Native trace-bounds probe for tests/test_trace_bounds.py only; Renode never
// calls it. It runs the same Session, sink, evaluate hook and ReferenceAPB3
// sideband against a private model in a process that never called Init(),
// with caller-selected caps so byte/cycle boundaries can be exercised exactly.
// It refuses (creating nothing) unless XVERSE_TRACE_PROBE=1, a name the A-001
// closed child environment never contains, so a Renode run cannot trigger it.
// Its trace directory is located exactly as in Init(): from the probe
// process's last argument, which must be <command directory>/run.resc.
// out (8 words): finalObservedCycles, ipResult, refusedAccesses,
// statusPublishedBeforeClose, reservedReadValue, 0, 0, 0.
extern "C" __attribute__((visibility("default"))) int xverse_trace_probe(
    uint64_t maxBytes, uint64_t maxCycles, uint64_t ticks, uint32_t closeWrites, uint32_t malformed,
    uint64_t* out, size_t outWords)
{
    if (out == nullptr || outWords < 8) return 4;
    for (size_t i = 0; i < outWords; ++i) out[i] = 0;
    const char* enabled = std::getenv("XVERSE_TRACE_PROBE");
    if (enabled == nullptr || std::strcmp(enabled, "1") != 0) return 6;
    if (model != nullptr || session != nullptr) return 3;
    const trace::Config config = trace::read_config();
    if (!config.vcd) return 2;
    VerilatedContext context;
    context.traceEverOn(true);
    Vtop top(&context);
    reset_inputs(top);
    const int directory = trace::open_command_directory();
    if (directory < 0) return 5;
    trace::Session probeSession(config, directory, maxBytes, maxCycles);
    model = &top;
    session = &probeSession;
    probeSession.start(&top);
    ReferenceAPB3 bus;
    connect_bus(bus, top);
    bus.reset();
    bus.write(4, 0x04, 0x12345678u);
    bus.write(4, 0x08, 0x11111111u);
    bus.write(4, 0x0c, 0x3u);  // irq_enable | start
    bus.tick(true, ticks);
    if (malformed != 0) {
        uint64_t refused = 0;
        const int widths[] = {2, 4, 4};
        const uint64_t addresses[] = {trace::kCloseOffset, 0x100u, 0xfeu};
        for (int i = 0; i < 3; ++i) {
            try {
                bus.write(widths[i], addresses[i], trace::kCloseValue);
            } catch (const char*) {
                ++refused;
            }
        }
        try {
            bus.read(2, trace::kCloseOffset);
        } catch (const char*) {
            ++refused;
        }
        // Well-formed accesses that are not the exact close pair are forwarded.
        bus.write(4, 0xf8u, trace::kCloseValue);
        bus.write(4, trace::kCloseOffset, trace::kCloseValue ^ 1u);
        out[2] = refused;
        out[3] = ::access(trace::kStatusFinal, F_OK) == 0 ? 1 : 0;
        out[4] = bus.read(4, trace::kCloseOffset);
    }
    out[1] = bus.read(4, 0x14);
    for (uint32_t i = 0; i < closeWrites; ++i) bus.write(4, trace::kCloseOffset, trace::kCloseValue);
    out[0] = probeSession.observed();
    session = nullptr;
    model = nullptr;
    ::close(directory);
    return 0;
}
#endif
