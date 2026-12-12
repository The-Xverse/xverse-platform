// T032: live test of SocketCanFdPort on a vcan interface (XCV_CAN_IF, default vcan0, MTU 72).
// Optional XCV_CAN_CLASSIC_IF names a classic (MTU 16) interface used for the negative FD case.
// Exits with 77 (CTest skip) when the interface does not exist in the current namespace.
#include "check.hpp"

#include "xverse/xcom_vehicle/posix/socketcan_port.hpp"

#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <net/if.h>
#include <poll.h>

namespace {

namespace posix = xverse::xcom_vehicle::posix;
namespace canfd = xverse::xcom_vehicle::codec::canfd;

bool wait_readable(int fd, int timeout_ms = 1000) {
  pollfd entry{fd, POLLIN, 0};
  return ::poll(&entry, 1, timeout_ms) == 1;
}

bool receive(posix::SocketCanFdPort& port, canfd::Frame& frame) {
  return wait_readable(port.fd()) && port.try_receive(frame);
}

canfd::Frame make_frame(std::uint32_t id, bool extended, std::uint8_t length, bool fd, bool brs) {
  canfd::Frame frame{};
  frame.id = id;
  frame.extended = extended;
  frame.fd = fd;
  frame.brs = brs;
  frame.length = length;
  for (std::uint8_t i = 0; i < length; ++i) {
    frame.data[i] = static_cast<std::uint8_t>(0x40U + i);
  }
  return frame;
}

void same_frame(const canfd::Frame& actual, const canfd::Frame& expected) {
  XCV_CHECK_EQ(actual.id, expected.id);
  XCV_CHECK_EQ(actual.extended, expected.extended);
  XCV_CHECK_EQ(actual.fd, expected.fd);
  XCV_CHECK_EQ(actual.brs, expected.brs);
  XCV_CHECK_EQ(actual.esi, expected.esi);
  XCV_CHECK_EQ(actual.length, expected.length);
  XCV_CHECK_BYTES(actual.payload(), expected.payload());
}

int run() {
  const char* ifname = std::getenv("XCV_CAN_IF");
  if (ifname == nullptr || ifname[0] == '\0') {
    ifname = "vcan0";
  }
  if (::if_nametoindex(ifname) == 0U) {
    std::printf("SKIP: CAN interface %s not present in this network namespace\n", ifname);
    return 77;
  }
  xcv_test::begin("posix.socketcan");
  std::printf("interface: %s\n", ifname);

  posix::SocketCanFdPort a;
  posix::SocketCanFdPort b;
  XCV_CHECK(a.open(ifname));
  XCV_CHECK(b.open(ifname));
  XCV_CHECK(a.fd() >= 0);

  canfd::Frame frame{};
  XCV_CHECK(!b.try_receive(frame));  // non-blocking, nothing pending

  // CAN FD, standard id, 64 bytes, BRS.
  const auto fd64 = make_frame(0x123U, false, 64U, true, true);
  XCV_CHECK(a.send(fd64));
  XCV_CHECK(receive(b, frame));
  same_frame(frame, fd64);
  XCV_CHECK(!wait_readable(a.fd(), 100));  // own frames are not echoed to the sender

  // CAN FD, extended id, 12 bytes, ESI, no BRS.
  auto fd12 = make_frame(0x18DAF110U, true, 12U, true, false);
  fd12.esi = true;
  XCV_CHECK(a.send(fd12));
  XCV_CHECK(receive(b, frame));
  same_frame(frame, fd12);

  // Every valid CAN FD length.
  for (std::uint8_t length : {0, 1, 7, 8, 12, 16, 20, 24, 32, 48, 64}) {
    const auto f = make_frame(0x200U + length, false, length, true, true);
    XCV_CHECK(b.send(f));
    XCV_CHECK(receive(a, frame));
    same_frame(frame, f);
  }

  // Classic CAN frame (fd == false) on the FD socket.
  const auto classic = make_frame(0x7FFU, false, 8U, false, false);
  XCV_CHECK(a.send(classic));
  XCV_CHECK(receive(b, frame));
  same_frame(frame, classic);

  // Invalid frames are rejected before the socket.
  XCV_CHECK(!a.send(make_frame(0x100U, false, 9U, true, false)));     // not a CAN FD length
  XCV_CHECK(!a.send(make_frame(0x800U, false, 8U, true, false)));     // 11-bit id overflow
  XCV_CHECK(!a.send(make_frame(0x100U, false, 12U, false, false)));   // classic > 8 bytes
  XCV_CHECK(!a.send(make_frame(0x100U, false, 8U, false, true)));     // BRS on classic frame
  XCV_CHECK(!wait_readable(b.fd(), 100));

  // Kernel receive filter: only the configured identifier (and format) is delivered.
  posix::SocketCanFdPort filtered;
  XCV_CHECK(filtered.open(ifname));
  XCV_CHECK(filtered.set_receive_filter(0x18DAF110U, true));
  XCV_CHECK(a.send(make_frame(0x110U, false, 8U, true, false)));   // other standard id
  XCV_CHECK(a.send(make_frame(0x18DAF111U, true, 8U, true, false)));  // other extended id
  XCV_CHECK(a.send(fd12));
  XCV_CHECK(receive(filtered, frame));
  same_frame(frame, fd12);
  XCV_CHECK(!wait_readable(filtered.fd(), 100));
  while (b.try_receive(frame)) {
  }
  filtered.close();
  XCV_CHECK(!filtered.set_receive_filter(0x1U, false));

  // Open failures.
  posix::SocketCanFdPort c;
  XCV_CHECK(!c.open("xcvnocan0"));
  XCV_CHECK_EQ(c.fd(), -1);
  XCV_CHECK(!c.open(nullptr));
  XCV_CHECK(!c.send(fd64));

  const char* classic_if = std::getenv("XCV_CAN_CLASSIC_IF");
  if (classic_if != nullptr && classic_if[0] != '\0') {
    std::printf("classic interface: %s\n", classic_if);
    posix::SocketCanFdPort d;
    XCV_CHECK(d.open(classic_if));
    XCV_CHECK(!d.send(fd64));  // MTU 16: the kernel rejects CAN FD frames
    std::printf("note: FD send on classic interface errno %d\n", d.last_error());
    XCV_CHECK(d.send(classic));
  }

  a.close();
  a.close();
  XCV_CHECK_EQ(a.fd(), -1);
  return xcv_test::end();
}

}  // namespace

XCV_TEST_MAIN(run)
