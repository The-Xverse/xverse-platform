// SocketCanFdProvider (capability 026, T030). See socketcan_fd_provider.hpp.
#include "xverse/xcom_vehicle/providers/socketcan_fd_provider.hpp"

#include "xverse/xcom_vehicle/codec/canfd.hpp"

#include <cerrno>
#include <cstring>
#include <net/if.h>
#include <poll.h>

namespace xverse::xcom_vehicle::providers {

namespace canfd = codec::canfd;

SocketCanFdProvider::SocketCanFdProvider(const xcom::ProviderDescriptor& descriptor,
                                         std::span<const CanFdRouteBinding> bindings,
                                         const ProviderRuntimeOptions& options) noexcept
    : detail::CanBase(descriptor, bindings, options) {}

SocketCanFdProvider::~SocketCanFdProvider() { release_all(); }

std::size_t SocketCanFdProvider::open_socket_count() const noexcept {
  const std::lock_guard lock(mutex());
  std::size_t count = 0;
  for (const auto& sockets : sockets_) {
    count += (sockets.tx.fd() >= 0 ? 1U : 0U) + (sockets.rx.fd() >= 0 ? 1U : 0U);
  }
  return count;
}

bool SocketCanFdProvider::validate_entry(const CanFdRouteBinding& entry, std::size_t& authentic_length,
                                         std::size_t& pdu_length) const noexcept {
  if (entry.interface_name == nullptr || entry.interface_name[0] == '\0' ||
      std::strlen(entry.interface_name) >= IFNAMSIZ) {
    return false;
  }
  canfd::Frame probe{};
  probe.id = entry.can_id;
  probe.extended = entry.extended;
  probe.fd = entry.fd;
  probe.brs = entry.brs;
  probe.length = entry.frame_length;
  if (!canfd::frame_is_valid(probe) || (!entry.fd && entry.frame_length > 8U) || entry.frame_length == 0U) {
    return false;
  }
  const std::size_t trailer = entry.protection.secoc ? codec::kSecOcP1OverheadBytes : 0U;
  if (entry.frame_length <= trailer) {
    return false;
  }
  pdu_length = entry.frame_length;
  authentic_length = entry.frame_length - trailer;
  return true;
}

bool SocketCanFdProvider::open_route(std::size_t index) noexcept {
  const Route& route = route_at(index);
  Sockets& sockets = sockets_[index];
  const CanFdRouteBinding& entry = *route.entry;
  if (route.transmits() && !sockets.tx.open(entry.interface_name)) {
    return false;
  }
  if (route.receives() &&
      (!sockets.rx.open(entry.interface_name) || !sockets.rx.set_receive_filter(entry.can_id, entry.extended))) {
    return false;
  }
  return true;
}

void SocketCanFdProvider::close_route(std::size_t index) noexcept {
  sockets_[index].tx.close();
  sockets_[index].rx.close();
}

detail::TxStatus SocketCanFdProvider::transmit(std::size_t index, std::span<const std::uint8_t> pdu) noexcept {
  const Route& route = route_at(index);
  const CanFdRouteBinding& entry = *route.entry;
  canfd::Frame frame{};
  frame.id = entry.can_id;
  frame.extended = entry.extended;
  frame.fd = entry.fd;
  frame.brs = entry.fd && entry.brs;
  frame.length = static_cast<std::uint8_t>(pdu.size());
  std::copy(pdu.begin(), pdu.end(), frame.data.begin());
  posix::SocketCanFdPort& port = sockets_[index].tx;
  if (!port.send(frame)) {
    return port.last_error() == ENOBUFS || port.last_error() == EAGAIN ? detail::TxStatus::saturated
                                                                       : detail::TxStatus::failed;
  }
  return route.receives() ? detail::TxStatus::sent : detail::TxStatus::sent_no_loop;
}

void SocketCanFdProvider::pump() noexcept {
  for (std::size_t index = 0; index < kMaximumRoutes; ++index) {
    Route& route = route_at(index);
    posix::SocketCanFdPort& port = sockets_[index].rx;
    if (port.fd() < 0 || route.entry == nullptr) {
      continue;
    }
    canfd::Frame frame{};
    while (port.try_receive(frame)) {
      if (frame.id != route.entry->can_id || frame.extended != route.entry->extended ||
          frame.fd != route.entry->fd) {
        ++route.counters.rx_pdus;
        ++route.counters.rx_malformed;
        continue;
      }
      deliver(index, frame.payload());
    }
  }
}

void SocketCanFdProvider::wait_readable(std::size_t index, int timeout_ms) noexcept {
  const int fd = sockets_[index].rx.fd();
  if (fd < 0) {
    return;
  }
  pollfd entry{fd, POLLIN, 0};
  static_cast<void>(::poll(&entry, 1, timeout_ms));
}

std::uint32_t SocketCanFdProvider::wire_id(std::size_t index) const noexcept {
  return route_at(index).entry->can_id;
}

}  // namespace xverse::xcom_vehicle::providers
