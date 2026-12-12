// Linux UDP/IPv4 DatagramPort (capability 026, T032). See udp_datagram_port.hpp.
#include "xverse/xcom_vehicle/posix/udp_datagram_port.hpp"

#include <arpa/inet.h>
#include <cerrno>
#include <cstring>
#include <net/if.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

namespace xverse::xcom_vehicle::posix {
namespace {

in_addr to_in_addr(const std::array<std::uint8_t, 4>& address) noexcept {
  in_addr result{};
  std::memcpy(&result.s_addr, address.data(), 4U);  // network order already
  return result;
}

std::array<std::uint8_t, 4> from_in_addr(in_addr address) noexcept {
  std::array<std::uint8_t, 4> result{};
  std::memcpy(result.data(), &address.s_addr, 4U);
  return result;
}

bool is_multicast(in_addr address) noexcept {
  return (from_in_addr(address)[0] & 0xF0U) == 0xE0U;
}

}  // namespace

UdpDatagramPort::~UdpDatagramPort() { close(); }

bool UdpDatagramPort::fail() noexcept {
  last_error_ = errno;
  close();
  return false;
}

void UdpDatagramPort::close() noexcept {
  if (fd_ >= 0) {
    ::close(fd_);
    fd_ = -1;
  }
  local_ = {};
}

bool UdpDatagramPort::open(const UdpPortConfig& config) noexcept {
  close();
  last_error_ = 0;
  truncated_drops_ = 0;
  if (config.join_multicast && !stack::Ipv4Endpoint{config.multicast_group, 0}.is_multicast()) {
    last_error_ = EINVAL;
    return false;
  }
  fd_ = ::socket(AF_INET, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, IPPROTO_UDP);
  if (fd_ < 0) {
    return fail();
  }
  const int one = 1;
  const int zero = 0;
  if (::setsockopt(fd_, IPPROTO_IP, IP_PKTINFO, &one, sizeof(one)) != 0) {
    return fail();
  }
  unsigned interface_index = 0U;
  if (config.bind_device != nullptr && config.bind_device[0] != '\0') {
    const std::size_t length = std::strlen(config.bind_device);
    if (length >= IFNAMSIZ) {
      last_error_ = ENAMETOOLONG;
      close();
      return false;
    }
    if (::setsockopt(fd_, SOL_SOCKET, SO_BINDTODEVICE, config.bind_device,
                     static_cast<socklen_t>(length + 1U)) != 0) {
      return fail();
    }
    interface_index = ::if_nametoindex(config.bind_device);
    if (interface_index == 0U) {
      return fail();
    }
  }
  if (config.join_multicast) {
    if (::setsockopt(fd_, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one)) != 0) {
      return fail();
    }
  }
  sockaddr_in local{};
  local.sin_family = AF_INET;
  local.sin_port = htons(config.local.port);
  local.sin_addr = to_in_addr(config.local.address);
  if (::bind(fd_, reinterpret_cast<const sockaddr*>(&local), sizeof(local)) != 0) {
    return fail();
  }
  sockaddr_in bound{};
  socklen_t bound_length = sizeof(bound);
  if (::getsockname(fd_, reinterpret_cast<sockaddr*>(&bound), &bound_length) != 0) {
    return fail();
  }
  local_.address = from_in_addr(bound.sin_addr);
  local_.port = ntohs(bound.sin_port);

  ip_mreqn interface{};
  interface.imr_address = to_in_addr(config.multicast_interface_address);
  interface.imr_ifindex = static_cast<int>(interface_index);
  if (interface_index != 0U || interface.imr_address.s_addr != 0U) {
    if (::setsockopt(fd_, IPPROTO_IP, IP_MULTICAST_IF, &interface, sizeof(interface)) != 0) {
      return fail();
    }
  }
  const int loop = config.multicast_loop ? 1 : 0;
  if (::setsockopt(fd_, IPPROTO_IP, IP_MULTICAST_LOOP, &loop, sizeof(loop)) != 0) {
    return fail();
  }
  if (config.join_multicast) {
    if (::setsockopt(fd_, IPPROTO_IP, IP_MULTICAST_ALL, &zero, sizeof(zero)) != 0) {
      return fail();
    }
    ip_mreqn membership = interface;
    membership.imr_multiaddr = to_in_addr(config.multicast_group);
    if (::setsockopt(fd_, IPPROTO_IP, IP_ADD_MEMBERSHIP, &membership, sizeof(membership)) != 0) {
      return fail();
    }
  }
  return true;
}

bool UdpDatagramPort::send_to(const stack::Ipv4Endpoint& destination,
                              std::span<const std::uint8_t> payload) noexcept {
  if (fd_ < 0) {
    last_error_ = EBADF;
    return false;
  }
  sockaddr_in target{};
  target.sin_family = AF_INET;
  target.sin_port = htons(destination.port);
  target.sin_addr = to_in_addr(destination.address);
  const ssize_t sent = ::sendto(fd_, payload.data(), payload.size(), MSG_DONTWAIT | MSG_NOSIGNAL,
                                reinterpret_cast<const sockaddr*>(&target), sizeof(target));
  if (sent < 0) {
    last_error_ = errno;
    return false;
  }
  return static_cast<std::size_t>(sent) == payload.size();
}

std::optional<stack::ReceivedDatagram> UdpDatagramPort::try_receive(
    std::span<std::uint8_t> buffer) noexcept {
  if (fd_ < 0) {
    return std::nullopt;
  }
  for (;;) {
    sockaddr_in source{};
    iovec vector{buffer.data(), buffer.size()};
    alignas(cmsghdr) unsigned char control[CMSG_SPACE(sizeof(in_pktinfo))] = {};
    msghdr message{};
    message.msg_name = &source;
    message.msg_namelen = sizeof(source);
    message.msg_iov = &vector;
    message.msg_iovlen = 1;
    message.msg_control = control;
    message.msg_controllen = sizeof(control);
    const ssize_t received = ::recvmsg(fd_, &message, MSG_DONTWAIT);
    if (received < 0) {
      if (errno != EAGAIN && errno != EWOULDBLOCK) {
        last_error_ = errno;
        // ECONNREFUSED and similar ICMP-derived errors are reported once; keep polling.
        if (errno == EINTR || errno == ECONNREFUSED || errno == EHOSTUNREACH ||
            errno == ENETUNREACH) {
          continue;
        }
      }
      return std::nullopt;
    }
    if ((message.msg_flags & MSG_TRUNC) != 0) {
      ++truncated_drops_;
      continue;
    }
    stack::ReceivedDatagram result{};
    result.source.address = from_in_addr(source.sin_addr);
    result.source.port = ntohs(source.sin_port);
    result.length = static_cast<std::size_t>(received);
    for (cmsghdr* header = CMSG_FIRSTHDR(&message); header != nullptr;
         header = CMSG_NXTHDR(&message, header)) {
      if (header->cmsg_level == IPPROTO_IP && header->cmsg_type == IP_PKTINFO) {
        in_pktinfo info{};
        std::memcpy(&info, CMSG_DATA(header), sizeof(info));
        result.via_multicast = is_multicast(info.ipi_addr);
      }
    }
    return result;
  }
}

}  // namespace xverse::xcom_vehicle::posix
