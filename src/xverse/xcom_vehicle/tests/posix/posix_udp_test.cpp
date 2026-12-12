// T032: live tests of the Linux UDP DatagramPort and the monotonic clock on the loopback interface.
// Unicast and multicast (IP_MULTICAST_LOOP, group joined on the interface owning 127.0.0.1).
// Exit code 77 (CTest skip) when the namespace has no usable loopback multicast route.
#include "check.hpp"

#include "xverse/xcom_vehicle/posix/monotonic_clock.hpp"
#include "xverse/xcom_vehicle/posix/udp_datagram_port.hpp"

#include <array>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <poll.h>

namespace {

namespace posix = xverse::xcom_vehicle::posix;
namespace stack = xverse::xcom_vehicle::stack;

constexpr std::array<std::uint8_t, 4> kLoopback = {127, 0, 0, 1};
constexpr std::array<std::uint8_t, 4> kGroup = {239, 255, 26, 1};

bool wait_readable(int fd, int timeout_ms = 1000) {
  pollfd entry{fd, POLLIN, 0};
  return ::poll(&entry, 1, timeout_ms) == 1;
}

std::optional<stack::ReceivedDatagram> receive(posix::UdpDatagramPort& port, std::span<std::uint8_t> buffer) {
  if (!wait_readable(port.fd())) {
    return std::nullopt;
  }
  return port.try_receive(buffer);
}

void clock_is_monotonic() {
  posix::MonotonicClock clock;
  const auto first = clock.now_ms();
  XCV_CHECK(first > 0U);
  ::poll(nullptr, 0, 20);
  const auto second = clock.now_ms();
  XCV_CHECK(second >= first + 15U);
  XCV_CHECK(second < first + 5000U);
}

void unicast() {
  posix::UdpDatagramPort a;
  posix::UdpDatagramPort b;
  posix::UdpPortConfig config{};
  config.local = {kLoopback, 0};
  XCV_CHECK(a.open(config));
  XCV_CHECK(b.open(config));
  XCV_CHECK(a.fd() >= 0);
  XCV_CHECK(a.local_endpoint().port != 0U);
  XCV_CHECK(a.local_endpoint().address == kLoopback);

  std::array<std::uint8_t, 64> buffer{};
  XCV_CHECK(!b.try_receive(buffer).has_value());  // nothing pending, non-blocking

  const std::array<std::uint8_t, 5> payload = {1, 2, 3, 4, 5};
  XCV_CHECK(a.send_to(b.local_endpoint(), payload));
  const auto received = receive(b, buffer);
  XCV_CHECK(received.has_value());
  if (received) {
    XCV_CHECK_EQ(received->length, payload.size());
    XCV_CHECK(received->source == a.local_endpoint());
    XCV_CHECK(!received->via_multicast);
    XCV_CHECK_BYTES(std::span<const std::uint8_t>(buffer.data(), received->length), payload);
  }

  // Oversized datagram is discarded and counted; the following datagram is still delivered.
  std::array<std::uint8_t, 100> large{};
  XCV_CHECK(a.send_to(b.local_endpoint(), large));
  XCV_CHECK(a.send_to(b.local_endpoint(), payload));
  std::array<std::uint8_t, 10> small{};
  XCV_CHECK(wait_readable(b.fd()));
  const auto after = b.try_receive(small);
  XCV_CHECK(after.has_value() && after->length == payload.size());
  XCV_CHECK_EQ(b.truncated_drops(), 1U);

  // Closed port.
  b.close();
  XCV_CHECK_EQ(b.fd(), -1);
  XCV_CHECK(!b.send_to(a.local_endpoint(), payload));
  XCV_CHECK(!b.try_receive(buffer).has_value());
  b.close();  // idempotent
}

void open_failures() {
  posix::UdpDatagramPort port;
  posix::UdpPortConfig config{};
  config.local = {kLoopback, 0};
  config.join_multicast = true;
  config.multicast_group = {10, 0, 0, 1};  // not multicast
  XCV_CHECK(!port.open(config));
  XCV_CHECK_EQ(port.last_error(), EINVAL);
  XCV_CHECK_EQ(port.fd(), -1);

  posix::UdpPortConfig device{};
  device.local = {kLoopback, 0};
  device.bind_device = "xcv-no-such-if0";
  XCV_CHECK(!port.open(device));
  XCV_CHECK_EQ(port.fd(), -1);

  // Address in use (no SO_REUSEADDR for unicast ports).
  posix::UdpDatagramPort first;
  posix::UdpPortConfig unicast{};
  unicast.local = {kLoopback, 0};
  XCV_CHECK(first.open(unicast));
  unicast.local = first.local_endpoint();
  XCV_CHECK(!port.open(unicast));
  XCV_CHECK_EQ(port.last_error(), EADDRINUSE);

  // bind_device on loopback works (SO_BINDTODEVICE without CAP_NET_RAW on an unbound socket).
  device.bind_device = "lo";
  const bool bound = port.open(device);
  std::printf("note: SO_BINDTODEVICE lo: %s (errno %d)\n", bound ? "ok" : "failed", port.last_error());
  XCV_CHECK(bound || port.last_error() == EPERM);
}

int multicast() {
  posix::UdpPortConfig rx_config{};
  rx_config.local = {{0, 0, 0, 0}, 0};
  rx_config.join_multicast = true;
  rx_config.multicast_group = kGroup;
  rx_config.multicast_interface_address = kLoopback;
  posix::UdpDatagramPort rx1;
  if (!rx1.open(rx_config)) {
    std::printf("SKIP: joining %u.%u.%u.%u on the loopback interface failed (errno %d)\n",
                kGroup[0], kGroup[1], kGroup[2], kGroup[3], rx1.last_error());
    return 77;
  }
  // A second participant on the same port (SO_REUSEADDR), as for SOME/IP-SD port 30490.
  rx_config.local.port = rx1.local_endpoint().port;
  posix::UdpDatagramPort rx2;
  XCV_CHECK(rx2.open(rx_config));

  posix::UdpPortConfig tx_config{};
  tx_config.local = {kLoopback, 0};
  tx_config.multicast_interface_address = kLoopback;
  tx_config.multicast_loop = true;
  posix::UdpDatagramPort tx;
  XCV_CHECK(tx.open(tx_config));

  const stack::Ipv4Endpoint group{kGroup, rx1.local_endpoint().port};
  XCV_CHECK(group.is_multicast());
  const std::array<std::uint8_t, 3> payload = {0xAA, 0xBB, 0xCC};
  if (!tx.send_to(group, payload)) {
    std::printf("SKIP: multicast send on loopback failed (errno %d)\n", tx.last_error());
    return 77;
  }
  std::array<std::uint8_t, 64> buffer{};
  for (posix::UdpDatagramPort* rx : {&rx1, &rx2}) {
    const auto received = receive(*rx, buffer);
    XCV_CHECK(received.has_value());
    if (received) {
      XCV_CHECK(received->via_multicast);
      XCV_CHECK(received->source == tx.local_endpoint());
      XCV_CHECK_BYTES(std::span<const std::uint8_t>(buffer.data(), received->length), payload);
    }
  }
  // Unicast to the same (INADDR_ANY) socket is reported as not multicast.
  XCV_CHECK(tx.send_to({kLoopback, rx1.local_endpoint().port}, payload));
  bool unicast_seen = false;
  for (posix::UdpDatagramPort* rx : {&rx1, &rx2}) {
    if (wait_readable(rx->fd(), 200)) {
      const auto received = rx->try_receive(buffer);
      if (received) {
        unicast_seen = true;
        XCV_CHECK(!received->via_multicast);
      }
    }
  }
  XCV_CHECK(unicast_seen);

  // IP_MULTICAST_LOOP = 0 is not observable here: on the loopback interface the transmitted
  // datagram itself returns through lo and is delivered regardless of the option.

  // A socket that joined another group on the same port does not receive this group
  // (IP_MULTICAST_ALL cleared).
  posix::UdpPortConfig other = rx_config;
  other.multicast_group = {239, 255, 26, 2};
  posix::UdpDatagramPort rx_other;
  XCV_CHECK(rx_other.open(other));
  XCV_CHECK(tx.send_to(group, payload));
  XCV_CHECK(wait_readable(rx1.fd()));
  XCV_CHECK(!wait_readable(rx_other.fd(), 200));
  return 0;
}

int run() {
  xcv_test::begin("posix.udp");
  clock_is_monotonic();
  unicast();
  open_failures();
  const int multicast_result = multicast();
  const int result = xcv_test::end();
  if (result == 0 && multicast_result == 77) {
    return 77;
  }
  return result;
}

}  // namespace

XCV_TEST_MAIN(run)
