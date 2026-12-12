/**
 * @file socketcan_fd_provider.hpp
 * @ingroup xcom_vehicle_providers
 * @brief X-COM CommunicationProvider over Linux SocketCAN (CAN FD), capability 026 T030 (FR-009).
 * @details Each X-COM route is bound, through the binding table keyed by route identity, to one CAN
 * (FD) frame on one interface. Route semantics are those of provider_common.hpp. Per active route
 * the provider opens a transmit socket (roles transmit, transmit_receive) and a receive socket with
 * a kernel filter for the frame identifier (roles receive, transmit_receive); with
 * transmit_receive the frame returns to the receive socket through SocketCAN loopback. The CAN
 * payload is the protected PDU: Authentic PDU (E2E header inside) followed by the 4-byte SecOC
 * Profile 1 trailer when configured. Received frames whose length or FD format differ from the
 * binding are counted as malformed.
 * @ownership The binding table (including interface names) must outlive the provider.
 * @thread_safety One mutex serializes all operations.
 * @failure See provider_common.hpp.
 */

#ifndef XVERSE_XCOM_VEHICLE_PROVIDERS_SOCKETCAN_FD_PROVIDER_HPP
#define XVERSE_XCOM_VEHICLE_PROVIDERS_SOCKETCAN_FD_PROVIDER_HPP

#include "xverse/xcom_vehicle/posix/socketcan_port.hpp"
#include "xverse/xcom_vehicle/providers/provider_common.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string_view>

namespace xverse::xcom_vehicle::providers {

/** @brief Binding-table entry: one X-COM route to one CAN (FD) frame. */
struct CanFdRouteBinding {
  std::string_view route_id{};                  ///< X-COM route identity (key).
  RouteRole role = RouteRole::transmit_receive; ///< Local role.
  const char* interface_name = nullptr;         ///< SocketCAN interface (e.g. "vcan0").
  std::uint32_t can_id = 0;                     ///< 11- or 29-bit identifier.
  bool extended = false;                        ///< 29-bit identifier.
  bool fd = true;                               ///< CAN FD frame format.
  bool brs = true;                              ///< Bit rate switch (FD only).
  std::uint8_t frame_length = 0;                ///< Protected PDU length = CAN payload length.
  stack::ProtectedPduConfig protection{};       ///< E2E (P05/P11) and SecOC Profile 1.
};

class SocketCanFdProvider;

namespace detail {
using CanBase = ProviderBase<SocketCanFdProvider, CanFdRouteBinding, 16U, 64U, 8U>;
}

/** @brief CAN FD protocol provider (T030). */
class SocketCanFdProvider final : public detail::CanBase {
 public:
  static constexpr std::string_view kRxCorrelationPrefix = "canfd.rx.";
  static constexpr std::string_view kWireCausationPrefix = "canfd.wire.";

  /**
   * @param descriptor Provider descriptor (see descriptor_compatible()).
   * @param bindings Binding table keyed by route identity; referenced, must outlive the provider.
   * @param options Runtime options.
   */
  SocketCanFdProvider(const xcom::ProviderDescriptor& descriptor, std::span<const CanFdRouteBinding> bindings,
                      const ProviderRuntimeOptions& options = {}) noexcept;
  ~SocketCanFdProvider() override;

  /** @return Number of open SocketCAN sockets (observability of resource release). */
  [[nodiscard]] std::size_t open_socket_count() const noexcept;

 private:
  friend detail::CanBase;

  [[nodiscard]] bool validate_entry(const CanFdRouteBinding& entry, std::size_t& authentic_length,
                                    std::size_t& pdu_length) const noexcept;
  [[nodiscard]] bool open_route(std::size_t index) noexcept;
  void close_route(std::size_t index) noexcept;
  [[nodiscard]] detail::TxStatus transmit(std::size_t index, std::span<const std::uint8_t> pdu) noexcept;
  void pump() noexcept;
  void wait_readable(std::size_t index, int timeout_ms) noexcept;
  [[nodiscard]] std::uint32_t wire_id(std::size_t index) const noexcept;

  struct Sockets {
    posix::SocketCanFdPort tx;
    posix::SocketCanFdPort rx;
  };
  std::array<Sockets, kMaximumRoutes> sockets_{};
};

}  // namespace xverse::xcom_vehicle::providers

#endif  // XVERSE_XCOM_VEHICLE_PROVIDERS_SOCKETCAN_FD_PROVIDER_HPP
