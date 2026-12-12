// Linux SocketCAN FD CanPort (capability 026, T032). See socketcan_port.hpp.
#include "xverse/xcom_vehicle/posix/socketcan_port.hpp"

#include <cerrno>
#include <cstring>
#include <linux/can.h>
#include <linux/can/raw.h>
#include <net/if.h>
#include <sys/socket.h>
#include <unistd.h>

#ifndef CANFD_FDF
#define CANFD_FDF 0x04
#endif

namespace xverse::xcom_vehicle::posix {

namespace canfd = codec::canfd;

SocketCanFdPort::~SocketCanFdPort() { close(); }

void SocketCanFdPort::close() noexcept {
  if (fd_ >= 0) {
    ::close(fd_);
    fd_ = -1;
  }
}

bool SocketCanFdPort::open(const char* ifname) noexcept {
  close();
  last_error_ = 0;
  if (ifname == nullptr || ifname[0] == '\0' || std::strlen(ifname) >= IFNAMSIZ) {
    last_error_ = EINVAL;
    return false;
  }
  const unsigned index = ::if_nametoindex(ifname);
  if (index == 0U) {
    last_error_ = errno;
    return false;
  }
  fd_ = ::socket(PF_CAN, SOCK_RAW | SOCK_NONBLOCK | SOCK_CLOEXEC, CAN_RAW);
  if (fd_ < 0) {
    last_error_ = errno;
    return false;
  }
  const int one = 1;
  const int zero = 0;
  if (::setsockopt(fd_, SOL_CAN_RAW, CAN_RAW_FD_FRAMES, &one, sizeof(one)) != 0 ||
      ::setsockopt(fd_, SOL_CAN_RAW, CAN_RAW_RECV_OWN_MSGS, &zero, sizeof(zero)) != 0) {
    last_error_ = errno;
    close();
    return false;
  }
  sockaddr_can address{};
  address.can_family = AF_CAN;
  address.can_ifindex = static_cast<int>(index);
  if (::bind(fd_, reinterpret_cast<const sockaddr*>(&address), sizeof(address)) != 0) {
    last_error_ = errno;
    close();
    return false;
  }
  return true;
}

bool SocketCanFdPort::set_receive_filter(std::uint32_t id, bool extended) noexcept {
  if (fd_ < 0) {
    last_error_ = EBADF;
    return false;
  }
  can_filter filter{};
  if (extended) {
    filter.can_id = (id & CAN_EFF_MASK) | CAN_EFF_FLAG;
    filter.can_mask = CAN_EFF_MASK | CAN_EFF_FLAG | CAN_RTR_FLAG;
  } else {
    filter.can_id = id & CAN_SFF_MASK;
    filter.can_mask = CAN_SFF_MASK | CAN_EFF_FLAG | CAN_RTR_FLAG;
  }
  if (::setsockopt(fd_, SOL_CAN_RAW, CAN_RAW_FILTER, &filter, sizeof(filter)) != 0) {
    last_error_ = errno;
    return false;
  }
  return true;
}

bool SocketCanFdPort::send(const canfd::Frame& frame) noexcept {
  if (fd_ < 0) {
    last_error_ = EBADF;
    return false;
  }
  if (!canfd::frame_is_valid(frame) || (!frame.fd && frame.length > 8U)) {
    last_error_ = EINVAL;
    return false;
  }
  canid_t id = frame.extended ? ((frame.id & CAN_EFF_MASK) | CAN_EFF_FLAG) : (frame.id & CAN_SFF_MASK);
  ssize_t written = 0;
  std::size_t expected = 0;
  if (frame.fd) {
    canfd_frame out{};
    out.can_id = id;
    out.len = frame.length;
    out.flags = static_cast<__u8>(CANFD_FDF | (frame.brs ? CANFD_BRS : 0) | (frame.esi ? CANFD_ESI : 0));
    std::memcpy(out.data, frame.data.data(), frame.length);
    expected = CANFD_MTU;
    written = ::write(fd_, &out, CANFD_MTU);
  } else {
    can_frame out{};
    out.can_id = id;
    out.len = frame.length;
    std::memcpy(out.data, frame.data.data(), frame.length);
    expected = CAN_MTU;
    written = ::write(fd_, &out, CAN_MTU);
  }
  if (written < 0) {
    last_error_ = errno;
    return false;
  }
  return static_cast<std::size_t>(written) == expected;
}

bool SocketCanFdPort::try_receive(canfd::Frame& frame) noexcept {
  if (fd_ < 0) {
    return false;
  }
  for (;;) {
    canfd_frame in{};
    const ssize_t received = ::read(fd_, &in, sizeof(in));
    if (received < 0) {
      if (errno == EINTR) {
        continue;
      }
      if (errno != EAGAIN && errno != EWOULDBLOCK) {
        last_error_ = errno;
      }
      return false;
    }
    const bool fd_frame = received == static_cast<ssize_t>(CANFD_MTU);
    if (!fd_frame && received != static_cast<ssize_t>(CAN_MTU)) {
      continue;  // not a CAN frame structure
    }
    if ((in.can_id & (CAN_ERR_FLAG | CAN_RTR_FLAG)) != 0U) {
      continue;
    }
    const std::uint8_t length = fd_frame ? in.len : static_cast<std::uint8_t>(in.len > 8U ? 8U : in.len);
    if (!canfd::is_valid_length(length)) {
      continue;
    }
    frame = canfd::Frame{};
    frame.extended = (in.can_id & CAN_EFF_FLAG) != 0U;
    frame.id = frame.extended ? (in.can_id & CAN_EFF_MASK) : (in.can_id & CAN_SFF_MASK);
    frame.fd = fd_frame;
    frame.brs = fd_frame && (in.flags & CANFD_BRS) != 0U;
    frame.esi = fd_frame && (in.flags & CANFD_ESI) != 0U;
    frame.length = length;
    std::memcpy(frame.data.data(), in.data, length);
    return true;
  }
}

}  // namespace xverse::xcom_vehicle::posix
