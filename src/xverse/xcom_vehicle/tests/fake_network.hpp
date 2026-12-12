/**
 * @file fake_network.hpp
 * @brief In-memory datagram network, ports and clock for stack tests (no heap, no OS calls).
 * @details Multicast datagrams are delivered to every other port that joined the group;
 * unicast datagrams to the port bound to the destination endpoint. A drop filter allows fault
 * injection, and every datagram is recorded in a bounded log for wire-level assertions.
 */

#ifndef XVERSE_XCOM_VEHICLE_TESTS_FAKE_NETWORK_HPP
#define XVERSE_XCOM_VEHICLE_TESTS_FAKE_NETWORK_HPP

#include "xverse/xcom_vehicle/stack/io_port.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xcv_test {

using xverse::xcom_vehicle::stack::Clock;
using xverse::xcom_vehicle::stack::DatagramPort;
using xverse::xcom_vehicle::stack::Ipv4Endpoint;
using xverse::xcom_vehicle::stack::ReceivedDatagram;

inline constexpr std::size_t kFakeDatagramBytes = 512U;

struct FakeDatagram {
  Ipv4Endpoint source{};
  Ipv4Endpoint destination{};
  bool via_multicast = false;
  std::uint64_t time_ms = 0;
  std::size_t length = 0;
  std::array<std::uint8_t, kFakeDatagramBytes> data{};

  [[nodiscard]] std::span<const std::uint8_t> bytes() const noexcept { return {data.data(), length}; }
};

class FakeClock final : public Clock {
 public:
  [[nodiscard]] std::uint64_t now_ms() const noexcept override { return now_; }
  void advance(std::uint64_t ms) noexcept { now_ += ms; }
  void set(std::uint64_t ms) noexcept { now_ = ms; }

 private:
  std::uint64_t now_ = 0;
};

class FakeNetwork;

class FakePort final : public DatagramPort {
 public:
  FakePort(FakeNetwork& network, Ipv4Endpoint local, std::optional<Ipv4Endpoint> group = std::nullopt) noexcept;
  ~FakePort();
  FakePort(const FakePort&) = delete;
  FakePort& operator=(const FakePort&) = delete;

  bool send_to(const Ipv4Endpoint& destination, std::span<const std::uint8_t> payload) noexcept override;
  std::optional<ReceivedDatagram> try_receive(std::span<std::uint8_t> buffer) noexcept override;

  void push(const FakeDatagram& datagram) noexcept {
    if (count_ == queue_.size()) {
      ++overflows;
      return;
    }
    queue_[(head_ + count_) % queue_.size()] = datagram;
    ++count_;
  }

  [[nodiscard]] const Ipv4Endpoint& local() const noexcept { return local_; }
  [[nodiscard]] const std::optional<Ipv4Endpoint>& group() const noexcept { return group_; }
  void clear() noexcept { head_ = count_ = 0; }

  unsigned overflows = 0;

 private:
  FakeNetwork& network_;
  Ipv4Endpoint local_;
  std::optional<Ipv4Endpoint> group_;
  std::array<FakeDatagram, 16> queue_{};
  std::size_t head_ = 0;
  std::size_t count_ = 0;
};

class FakeNetwork final {
 public:
  explicit FakeNetwork(const FakeClock& clock) noexcept : clock_(clock) {}

  void attach(FakePort& port) noexcept {
    if (port_count_ < ports_.size()) {
      ports_[port_count_++] = &port;
    }
  }

  void detach(FakePort& port) noexcept {
    for (std::size_t i = 0; i < port_count_; ++i) {
      if (ports_[i] == &port) {
        ports_[i] = ports_[--port_count_];
        return;
      }
    }
  }

  /** Drop filter: return true to drop. */
  bool (*drop)(const FakeDatagram&) noexcept = nullptr;

  void deliver(const Ipv4Endpoint& source, const Ipv4Endpoint& destination,
               std::span<const std::uint8_t> payload) noexcept {
    FakeDatagram datagram{};
    datagram.source = source;
    datagram.destination = destination;
    datagram.via_multicast = destination.is_multicast();
    datagram.time_ms = clock_.now_ms();
    datagram.length = payload.size() < kFakeDatagramBytes ? payload.size() : kFakeDatagramBytes;
    for (std::size_t i = 0; i < datagram.length; ++i) {
      datagram.data[i] = payload[i];
    }
    log_[log_count_ % log_.size()] = datagram;
    ++log_count_;
    if (drop != nullptr && drop(datagram)) {
      ++dropped;
      return;
    }
    for (std::size_t i = 0; i < port_count_; ++i) {
      FakePort& port = *ports_[i];
      if (datagram.via_multicast) {
        if (port.group() && *port.group() == destination && !(port.local() == source)) {
          port.push(datagram);
        }
      } else if (port.local() == destination) {
        port.push(datagram);
      }
    }
  }

  [[nodiscard]] std::size_t log_count() const noexcept { return log_count_; }
  /** @return Datagram number @p index (0-based, only the last 64 are retained). */
  [[nodiscard]] const FakeDatagram& log(std::size_t index) const noexcept { return log_[index % log_.size()]; }
  void clear_log() noexcept { log_count_ = 0; }

  unsigned dropped = 0;

 private:
  const FakeClock& clock_;
  std::array<FakePort*, 8> ports_{};
  std::size_t port_count_ = 0;
  std::array<FakeDatagram, 64> log_{};
  std::size_t log_count_ = 0;
};

inline FakePort::FakePort(FakeNetwork& network, Ipv4Endpoint local,
                          std::optional<Ipv4Endpoint> group) noexcept
    : network_(network), local_(local), group_(group) {
  network_.attach(*this);
}

inline FakePort::~FakePort() { network_.detach(*this); }

inline bool FakePort::send_to(const Ipv4Endpoint& destination,
                              std::span<const std::uint8_t> payload) noexcept {
  network_.deliver(local_, destination, payload);
  return true;
}

inline std::optional<ReceivedDatagram> FakePort::try_receive(std::span<std::uint8_t> buffer) noexcept {
  while (count_ > 0U) {
    const FakeDatagram& datagram = queue_[head_];
    head_ = (head_ + 1U) % queue_.size();
    --count_;
    if (datagram.length > buffer.size()) {
      continue;  // truncated datagrams are discarded
    }
    for (std::size_t i = 0; i < datagram.length; ++i) {
      buffer[i] = datagram.data[i];
    }
    return ReceivedDatagram{datagram.source, datagram.length, datagram.via_multicast};
  }
  return std::nullopt;
}

}  // namespace xcv_test

#endif  // XVERSE_XCOM_VEHICLE_TESTS_FAKE_NETWORK_HPP
