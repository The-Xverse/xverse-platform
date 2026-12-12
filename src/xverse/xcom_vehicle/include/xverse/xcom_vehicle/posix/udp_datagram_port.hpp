/**
 * @file udp_datagram_port.hpp
 * @ingroup xcom_vehicle_posix
 * @brief Linux UDP/IPv4 implementation of stack::DatagramPort (capability 026, T032).
 * @details Host adapter, not part of the freestanding codec/stack libraries. The socket is
 * non-blocking (SOCK_NONBLOCK); IP_PKTINFO is enabled so that try_receive() can report whether a
 * datagram was addressed to a multicast group (ReceivedDatagram::via_multicast). When
 * join_multicast is set the socket uses SO_REUSEADDR (several SOME/IP-SD participants may share
 * port 30490 inside one network namespace) and IP_MULTICAST_ALL is cleared so that only the
 * group joined by this socket is delivered.
 * @ownership The port owns its file descriptor and closes it in close() and the destructor.
 * @thread_safety One thread at a time.
 * @failure open() returns false and leaves the port closed; last_error() holds the errno value.
 * send_to() returns false on any error (including EAGAIN). try_receive() returns std::nullopt
 * when nothing is pending; truncated datagrams are discarded and counted (truncated_drops()).
 */

#ifndef XVERSE_XCOM_VEHICLE_POSIX_UDP_DATAGRAM_PORT_HPP
#define XVERSE_XCOM_VEHICLE_POSIX_UDP_DATAGRAM_PORT_HPP

#include "xverse/xcom_vehicle/stack/io_port.hpp"

#include <array>
#include <cstdint>
#include <optional>
#include <span>

namespace xverse::xcom_vehicle::posix {

/** @brief Configuration of one UDP port. */
struct UdpPortConfig {
  stack::Ipv4Endpoint local{};  ///< Bind address and port; address 0.0.0.0 = INADDR_ANY.
  bool join_multicast = false;  ///< Join multicast_group on open().
  std::array<std::uint8_t, 4> multicast_group{};  ///< Group to join (224.0.0.0/4).
  /// Address of the interface used for IP_ADD_MEMBERSHIP and IP_MULTICAST_IF; 0 = default.
  std::array<std::uint8_t, 4> multicast_interface_address{};
  const char* bind_device = nullptr;  ///< Optional SO_BINDTODEVICE interface name.
  bool multicast_loop = false;        ///< IP_MULTICAST_LOOP.
};

/** @brief Non-blocking UDP/IPv4 socket implementing stack::DatagramPort. */
class UdpDatagramPort final : public stack::DatagramPort {
 public:
  UdpDatagramPort() noexcept = default;
  ~UdpDatagramPort();
  UdpDatagramPort(const UdpDatagramPort&) = delete;
  UdpDatagramPort& operator=(const UdpDatagramPort&) = delete;
  UdpDatagramPort(UdpDatagramPort&&) = delete;
  UdpDatagramPort& operator=(UdpDatagramPort&&) = delete;

  /**
   * @brief Create, configure and bind the socket (closes a previously open socket first).
   * @return true on success; false leaves the port closed and sets last_error().
   */
  bool open(const UdpPortConfig& config) noexcept;

  /** @brief Close the socket; idempotent. */
  void close() noexcept;

  /** @return The socket descriptor (for poll/epoll), or -1 when closed. */
  [[nodiscard]] int fd() const noexcept { return fd_; }

  /** @return The bound local endpoint (port resolved when 0 was requested). */
  [[nodiscard]] stack::Ipv4Endpoint local_endpoint() const noexcept { return local_; }

  /** @return errno of the last failed system call, 0 when none. */
  [[nodiscard]] int last_error() const noexcept { return last_error_; }

  /** @return Number of received datagrams discarded because they exceeded the buffer. */
  [[nodiscard]] std::uint64_t truncated_drops() const noexcept { return truncated_drops_; }

  bool send_to(const stack::Ipv4Endpoint& destination,
               std::span<const std::uint8_t> payload) noexcept override;

  std::optional<stack::ReceivedDatagram> try_receive(std::span<std::uint8_t> buffer) noexcept override;

 private:
  bool fail() noexcept;

  int fd_ = -1;
  int last_error_ = 0;
  std::uint64_t truncated_drops_ = 0;
  stack::Ipv4Endpoint local_{};
};

}  // namespace xverse::xcom_vehicle::posix

#endif  // XVERSE_XCOM_VEHICLE_POSIX_UDP_DATAGRAM_PORT_HPP
