/**
 * @file io_port.hpp
 * @ingroup xcom_vehicle_stack
 * @brief Abstract, allocation-free I/O ports used by the portable protocol stack.
 * @details Platform adapters (Linux sockets, Zephyr sockets, SocketCAN, Zephyr CAN, test fakes)
 * implement these interfaces. All calls are non-blocking and poll-driven; the stack never
 * creates threads, timers or OS objects. Destructors are protected and non-virtual: the stack
 * never deletes a port through these interfaces, and no operator delete is referenced.
 * @ownership The stack references ports that the integrator owns.
 * @lifetime Ports must outlive every stack object that references them.
 * @thread_safety Implementations decide; the stack calls a port from one thread at a time.
 * @failure Send failures return false; receive returns std::nullopt/false when nothing is pending.
 */

#ifndef XVERSE_XCOM_VEHICLE_STACK_IO_PORT_HPP
#define XVERSE_XCOM_VEHICLE_STACK_IO_PORT_HPP

#include "xverse/xcom_vehicle/codec/canfd.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xverse::xcom_vehicle::stack {

/** @brief IPv4 address and UDP port. */
struct Ipv4Endpoint {
  std::array<std::uint8_t, 4> address{};  ///< Address in network order.
  std::uint16_t port = 0;                 ///< UDP port.

  /** @return true when address and port are equal. */
  [[nodiscard]] constexpr bool operator==(const Ipv4Endpoint&) const noexcept = default;
  /** @return true for 224.0.0.0/4. */
  [[nodiscard]] constexpr bool is_multicast() const noexcept {
    return (address[0] & 0xF0U) == 0xE0U;
  }
};

/** @brief Metadata of one received datagram. */
struct ReceivedDatagram {
  Ipv4Endpoint source{};       ///< Sender address and port.
  std::size_t length = 0;      ///< Bytes written into the caller buffer.
  bool via_multicast = false;  ///< true when addressed to a multicast group.
};

/** @brief Non-blocking UDP datagram port bound to one local endpoint. */
class DatagramPort {
 public:
  /**
   * @brief Send one datagram.
   * @param destination Unicast or multicast destination.
   * @param payload Datagram payload.
   * @return true when the datagram was handed to the network.
   */
  virtual bool send_to(const Ipv4Endpoint& destination,
                       std::span<const std::uint8_t> payload) noexcept = 0;

  /**
   * @brief Receive one pending datagram, if any.
   * @param buffer Destination; longer datagrams are truncated and must be discarded by the
   * implementation (it returns std::nullopt for them).
   * @return Metadata, or std::nullopt when nothing is pending.
   */
  virtual std::optional<ReceivedDatagram> try_receive(std::span<std::uint8_t> buffer) noexcept = 0;

 protected:
  DatagramPort() = default;
  DatagramPort(const DatagramPort&) = default;
  DatagramPort& operator=(const DatagramPort&) = default;
  ~DatagramPort() = default;
};

/** @brief Non-blocking CAN FD port. */
class CanPort {
 public:
  /**
   * @brief Send one frame.
   * @return true when queued for transmission.
   */
  virtual bool send(const codec::canfd::Frame& frame) noexcept = 0;

  /**
   * @brief Receive one pending frame, if any.
   * @param frame Output frame.
   * @return true when a frame was received.
   */
  virtual bool try_receive(codec::canfd::Frame& frame) noexcept = 0;

 protected:
  CanPort() = default;
  CanPort(const CanPort&) = default;
  CanPort& operator=(const CanPort&) = default;
  ~CanPort() = default;
};

/** @brief Monotonic millisecond clock. */
class Clock {
 public:
  /** @return Milliseconds since an arbitrary fixed origin; never decreases. */
  [[nodiscard]] virtual std::uint64_t now_ms() const noexcept = 0;

 protected:
  Clock() = default;
  Clock(const Clock&) = default;
  Clock& operator=(const Clock&) = default;
  ~Clock() = default;
};

/**
 * @brief Small deterministic pseudo-random generator (xorshift32) for SD delays.
 * @details Not cryptographic; only used to spread INITIAL_DELAY and REQUEST_RESPONSE_DELAY.
 */
class DelayRandom final {
 public:
  /** @param seed Non-zero seed (0 is replaced by a fixed constant). */
  explicit constexpr DelayRandom(std::uint32_t seed) noexcept : state_(seed == 0U ? 0x9E3779B9U : seed) {}

  /**
   * @brief Uniform-ish value in [min, max].
   * @return @p min when max <= min.
   */
  [[nodiscard]] constexpr std::uint32_t between(std::uint32_t min, std::uint32_t max) noexcept {
    if (max <= min) {
      return min;
    }
    state_ ^= state_ << 13U;
    state_ ^= state_ >> 17U;
    state_ ^= state_ << 5U;
    const std::uint32_t range = max - min;
    return range == 0xFFFFFFFFU ? state_ : min + state_ % (range + 1U);
  }

 private:
  std::uint32_t state_;
};

}  // namespace xverse::xcom_vehicle::stack

#endif  // XVERSE_XCOM_VEHICLE_STACK_IO_PORT_HPP
