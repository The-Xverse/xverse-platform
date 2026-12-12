/**
 * @file socketcan_port.hpp
 * @ingroup xcom_vehicle_posix
 * @brief Linux SocketCAN (CAN_RAW, CAN_RAW_FD_FRAMES) implementation of stack::CanPort (T032).
 * @details Host adapter, not part of the freestanding libraries. The socket is non-blocking.
 * CAN_RAW_RECV_OWN_MSGS is cleared, so frames sent through this port are not received by it;
 * CAN_RAW_LOOPBACK keeps its default (on), so other sockets on the same interface, including
 * other processes on a vcan interface, receive them. FD frames carry CANFD_FDF plus CANFD_BRS /
 * CANFD_ESI from the codec frame; frames with fd == false are sent as classic CAN frames
 * (length <= 8). Error frames and RTR frames are skipped on reception.
 * @ownership The port owns its file descriptor.
 * @thread_safety One thread at a time.
 * @failure open() returns false and leaves the port closed (last_error() holds errno). send()
 * returns false for invalid frames (codec::canfd::frame_is_valid) or write errors.
 */

#ifndef XVERSE_XCOM_VEHICLE_POSIX_SOCKETCAN_PORT_HPP
#define XVERSE_XCOM_VEHICLE_POSIX_SOCKETCAN_PORT_HPP

#include "xverse/xcom_vehicle/stack/io_port.hpp"

#include <cstdint>

namespace xverse::xcom_vehicle::posix {

/** @brief Non-blocking SocketCAN raw socket with CAN FD frames enabled. */
class SocketCanFdPort final : public stack::CanPort {
 public:
  SocketCanFdPort() noexcept = default;
  ~SocketCanFdPort();
  SocketCanFdPort(const SocketCanFdPort&) = delete;
  SocketCanFdPort& operator=(const SocketCanFdPort&) = delete;
  SocketCanFdPort(SocketCanFdPort&&) = delete;
  SocketCanFdPort& operator=(SocketCanFdPort&&) = delete;

  /**
   * @brief Open and bind a raw CAN socket on @p ifname (closes a previous socket first).
   * @return true on success. Fails when the interface does not exist or its MTU does not allow
   * CAN FD frames (setsockopt CAN_RAW_FD_FRAMES succeeds, but writes of FD frames then fail).
   */
  bool open(const char* ifname) noexcept;

  /** @brief Close the socket; idempotent. */
  void close() noexcept;

  /**
   * @brief Install a kernel receive filter (CAN_RAW_FILTER) accepting exactly one identifier.
   * @param id 11- or 29-bit identifier.
   * @param extended true for a 29-bit identifier.
   * @return false when the socket is closed or setsockopt fails.
   */
  bool set_receive_filter(std::uint32_t id, bool extended) noexcept;

  /** @return The socket descriptor, or -1 when closed. */
  [[nodiscard]] int fd() const noexcept { return fd_; }

  /** @return errno of the last failed system call, 0 when none. */
  [[nodiscard]] int last_error() const noexcept { return last_error_; }

  bool send(const codec::canfd::Frame& frame) noexcept override;
  bool try_receive(codec::canfd::Frame& frame) noexcept override;

 private:
  int fd_ = -1;
  int last_error_ = 0;
};

}  // namespace xverse::xcom_vehicle::posix

#endif  // XVERSE_XCOM_VEHICLE_POSIX_SOCKETCAN_PORT_HPP
