/**
 * @file someip_provider.hpp
 * @ingroup xcom_vehicle_providers
 * @brief X-COM CommunicationProvider over SOME/IP events with SOME/IP-SD (UDP/IPv4), capability 026
 * T031 (FR-009).
 * @details Each X-COM route is bound, through the binding table keyed by route identity, to one
 * SOME/IP event of one eventgroup of one service instance. Route semantics are those of
 * provider_common.hpp. The provider is one SOME/IP node:
 *  - one SD endpoint made of a unicast socket (node address : SD port; sends all SD messages) and a
 *    socket bound to the SD multicast group (receives multicast SD); every SD datagram is handed
 *    to every SD entity of the node, which share one SD transmit session table (IF-001);
 *  - one stack::SdServer per provided service instance (routes with role transmit or
 *    transmit_receive), with its own UDP event socket bound to the binding's service endpoint;
 *    submit() sends a NOTIFICATION to every subscriber of the route's eventgroup;
 *  - one stack::SdClient per consumed service instance (roles receive or transmit_receive), with
 *    its own UDP event socket bound to the binding's event endpoint; it subscribes all eventgroups
 *    of its consumed routes, and received notifications are dispatched by event identifier.
 * SD entities start when the first route that uses them is activated and stop (StopOffer /
 * StopSubscribe) when the last one is closed. SD timers advance only inside provider calls; call
 * poll() periodically (for example every 10 ms) to keep offers, subscriptions and TTLs current.
 *
 * Declared limitations (v0.1): only events (message_event, signal_state_update) are bound, methods
 * are not; E2E and SecOC protect the SOME/IP payload only (binding-table `dataScope: payload`: E2E
 * offsets are relative to the payload, the SOME/IP header is not covered, unlike the AUTOSAR
 * SOME/IP E2E header-inclusive variant). The header-inclusive (PRS) scope exists at table level
 * only: such an entry (data_length_bits including the 64 header bits) is rejected at prepare()
 * with invalid_descriptor (RF-008);
 * unicast event delivery only; IPv4/UDP only; a route of role transmit_receive with
 * activation_wait_ms > 0 waits in activate() until the node's own client is subscribed.
 * @ownership The binding table must outlive the provider. Fixed storage only (no heap).
 * @thread_safety One mutex serializes all operations including poll().
 * @failure See provider_common.hpp; socket or SD start failures at activation return
 * interrupted_resource.
 */

#ifndef XVERSE_XCOM_VEHICLE_PROVIDERS_SOMEIP_PROVIDER_HPP
#define XVERSE_XCOM_VEHICLE_PROVIDERS_SOMEIP_PROVIDER_HPP

#include "xverse/xcom_vehicle/posix/monotonic_clock.hpp"
#include "xverse/xcom_vehicle/posix/udp_datagram_port.hpp"
#include "xverse/xcom_vehicle/providers/provider_common.hpp"
#include "xverse/xcom_vehicle/stack/someip_sd_client.hpp"
#include "xverse/xcom_vehicle/stack/someip_sd_server.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <string_view>

namespace xverse::xcom_vehicle::providers {

/** @brief Binding-table entry: one X-COM route to one SOME/IP event. */
struct SomeIpRouteBinding {
  std::string_view route_id{};                   ///< X-COM route identity (key).
  RouteRole role = RouteRole::transmit_receive;  ///< transmit = offer, receive = subscribe.
  stack::ServiceIdentity service{};              ///< Service instance (receive roles: wildcards allowed).
  std::uint16_t eventgroup_id = 0;               ///< Eventgroup containing the event.
  std::uint16_t event_id = 0;                    ///< Event identifier (Method ID field).
  stack::Ipv4Endpoint service_endpoint{};        ///< Transmit roles: local service UDP endpoint.
  stack::Ipv4Endpoint event_endpoint{};          ///< Receive roles: local event UDP endpoint.
  std::uint16_t payload_length = 0;              ///< Protected SOME/IP payload length.
  stack::ProtectedPduConfig protection{};        ///< E2E (P05/P11) and SecOC Profile 1.
};

/** @brief Node-level SOME/IP-SD configuration of one provider. */
struct SomeIpNodeConfig {
  std::array<std::uint8_t, 4> unicast_address{};           ///< Node IPv4 address (SD unicast).
  stack::Ipv4Endpoint sd_multicast = stack::kDefaultSdMulticast;  ///< SD group; its port is SD_PORT.
  stack::SdTiming timing{};                                ///< SD timing.
  std::uint32_t offer_ttl_s = 3;                           ///< Offer TTL.
  std::uint32_t subscribe_ttl_s = 3;                       ///< Subscription TTL.
  std::uint8_t subscribe_retry_max = 3;                    ///< SUBSCRIBE_RETRY_MAX.
  std::uint32_t subscribe_retry_delay_ms = 200;            ///< SUBSCRIBE_RETRY_DELAY.
  bool multicast_loop = true;                              ///< Needed when peers share the host.
  const char* bind_device = nullptr;                       ///< Optional SO_BINDTODEVICE.
  std::uint32_t activation_wait_ms = 0;                    ///< transmit_receive: wait for own subscription.
};

class SomeIpProvider;

namespace detail {
using SomeIpBase = ProviderBase<SomeIpProvider, SomeIpRouteBinding, 16U, 1024U, 8U>;
}

/** @brief SOME/IP protocol provider (T031). */
class SomeIpProvider final : public detail::SomeIpBase {
 public:
  static constexpr std::string_view kRxCorrelationPrefix = "someip.rx.";
  static constexpr std::string_view kWireCausationPrefix = "someip.wire.";
  static constexpr std::size_t kMaximumServers = 4U;
  static constexpr std::size_t kMaximumClients = 4U;
  static constexpr std::size_t kMaximumEventgroups = 8U;

  using Server = stack::SdServer<16U>;
  using Client = stack::SdClient<kMaximumEventgroups>;

  /**
   * @param descriptor Provider descriptor.
   * @param node Node configuration (copied).
   * @param bindings Binding table keyed by route identity; referenced, must outlive the provider.
   * @param options Runtime options.
   */
  SomeIpProvider(const xcom::ProviderDescriptor& descriptor, const SomeIpNodeConfig& node,
                 std::span<const SomeIpRouteBinding> bindings, const ProviderRuntimeOptions& options = {}) noexcept;
  ~SomeIpProvider() override;

  /** @brief Advance SD state machines and read pending datagrams. */
  void poll() noexcept;

  /** @return Number of open UDP sockets. */
  [[nodiscard]] std::size_t open_socket_count() const noexcept;

  /** @return SD server counters of the provided service, if it is running. */
  [[nodiscard]] std::optional<stack::SdServerCounters> server_counters(std::uint16_t service_id,
                                                                       std::uint16_t instance_id) const noexcept;
  /** @return SD client counters of the consumed service, if it is running. */
  [[nodiscard]] std::optional<stack::SdClientCounters> client_counters(std::uint16_t service_id,
                                                                       std::uint16_t instance_id) const noexcept;
  /** @return Subscription state of a consumed eventgroup (not_subscribed when not running). */
  [[nodiscard]] stack::SubscriptionState subscription(std::uint16_t service_id, std::uint16_t instance_id,
                                                      std::uint16_t eventgroup_id) const noexcept;

 private:
  friend detail::SomeIpBase;

  /** @brief SD endpoint: unicast socket (send, unicast receive) + multicast group socket. */
  class SdNodePort final : public stack::DatagramPort {
   public:
    bool open(const SomeIpNodeConfig& node) noexcept;
    void close() noexcept;
    [[nodiscard]] bool is_open() const noexcept { return unicast_.fd() >= 0; }
    [[nodiscard]] int unicast_fd() const noexcept { return unicast_.fd(); }
    [[nodiscard]] int multicast_fd() const noexcept { return multicast_.fd(); }
    bool send_to(const stack::Ipv4Endpoint& destination, std::span<const std::uint8_t> payload) noexcept override;
    std::optional<stack::ReceivedDatagram> try_receive(std::span<std::uint8_t> buffer) noexcept override;

   private:
    posix::UdpDatagramPort unicast_;
    posix::UdpDatagramPort multicast_;
  };

  struct ServerEntity {
    bool planned = false;
    bool consistent = true;
    stack::ServiceIdentity service{};
    stack::Ipv4Endpoint endpoint{};
    std::array<std::uint16_t, kMaximumEventgroups> eventgroups{};
    std::size_t eventgroup_count = 0;
    std::size_t active_routes = 0;
    posix::UdpDatagramPort port;
    std::optional<Server> server;
  };
  struct ClientEntity {
    bool planned = false;
    bool consistent = true;
    stack::ServiceIdentity service{};
    stack::Ipv4Endpoint endpoint{};
    std::array<std::uint16_t, kMaximumEventgroups> eventgroups{};
    std::size_t eventgroup_count = 0;
    std::size_t active_routes = 0;
    posix::UdpDatagramPort port;
    std::optional<Client> client;
  };
  struct RouteResources {
    bool sd = false;
    std::size_t server = kNone;
    std::size_t client = kNone;
  };
  static constexpr std::size_t kNone = ~std::size_t{0};

  void plan_entities() noexcept;
  [[nodiscard]] std::size_t find_server(const SomeIpRouteBinding& entry) const noexcept;
  [[nodiscard]] std::size_t find_client(const SomeIpRouteBinding& entry) const noexcept;
  [[nodiscard]] bool acquire_sd() noexcept;
  void release_sd() noexcept;

  [[nodiscard]] bool validate_entry(const SomeIpRouteBinding& entry, std::size_t& authentic_length,
                                    std::size_t& pdu_length) const noexcept;
  [[nodiscard]] bool open_route(std::size_t index) noexcept;
  void close_route(std::size_t index) noexcept;
  [[nodiscard]] detail::TxStatus transmit(std::size_t index, std::span<const std::uint8_t> pdu) noexcept;
  void pump() noexcept;
  void wait_readable(std::size_t index, int timeout_ms) noexcept;
  [[nodiscard]] std::uint32_t wire_id(std::size_t index) const noexcept;

  SomeIpNodeConfig node_;
  bool node_valid_ = false;
  posix::MonotonicClock clock_;
  SdNodePort sd_port_;
  std::size_t sd_users_ = 0;
  stack::SdTxSessionTable<8> sd_sessions_{};
  std::array<ServerEntity, kMaximumServers> servers_{};
  std::array<ClientEntity, kMaximumClients> clients_{};
  std::array<RouteResources, kMaximumRoutes> resources_{};
  std::array<std::uint8_t, stack::kSdBufferBytes> sd_buffer_{};
  std::array<std::uint8_t, stack::kSdBufferBytes> event_buffer_{};
};

}  // namespace xverse::xcom_vehicle::providers

#endif  // XVERSE_XCOM_VEHICLE_PROVIDERS_SOMEIP_PROVIDER_HPP
