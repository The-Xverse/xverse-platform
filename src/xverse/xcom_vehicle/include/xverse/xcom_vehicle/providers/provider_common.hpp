/**
 * @file provider_common.hpp
 * @ingroup xcom_vehicle_providers
 * @brief Shared route mechanics of the capability-026 X-COM providers (T030, T031).
 * @details Implements the unmodified xverse::xcom::CommunicationProvider contract once for the
 * protocol providers SocketCanFdProvider and SomeIpProvider (ADR-0022 §2). The protocol binding
 * of each X-COM route (CAN identifier or SOME/IP event, E2E and SecOC parameters, local role) is
 * looked up in a caller-supplied binding table keyed by route identity; the provider contract
 * itself stays protocol-neutral.
 *
 * Route semantics (documented interpretation of the provider contract for a network provider):
 *  - prepare(): validates the binding entry; no socket is opened. Unknown route -> route_mismatch,
 *    interaction kinds other than message_event/signal_state_update -> unsupported_interaction,
 *    reliable delivery -> unsupported_delivery, queue capacity above the fixed bound ->
 *    queue_limit_exceeded, invalid protocol/protection parameters -> invalid_descriptor, a route
 *    payload bound above the binding's authentic PDU length -> payload_limit_exceeded.
 *  - activate(): opens the protocol resources; failure -> interrupted_resource (state unchanged).
 *  - submit(): role transmit or transmit_receive only (receive-only -> unsupported_interaction).
 *    The item payload is the Authentic PDU and must have exactly the binding's authentic length
 *    (longer -> payload_limit_exceeded, shorter -> item_mismatch). E2E header fields inside it are
 *    provider-owned: overwritten by protect. The PDU is E2E-protected, SecOC-secured and sent.
 *    A SOME/IP event submitted while the eventgroup has no subscriber is accepted (events are
 *    fire-and-forget) but counted in tx_no_subscribers, not in transmitted (RF-012); its E2E
 *    counter and SecOC freshness value are consumed, as on a real sender.
 *  - receive(): role receive or transmit_receive. Received PDUs are SecOC-verified and E2E-checked
 *    (stack::ProtectedPduRx); only valid PDUs become items, rejected PDUs are counted and never
 *    delivered (FR-011). E2E header fields of a delivered payload are cleared to zero.
 *  - Queue accounting: queued_items = received-not-consumed items + locally looped items still in
 *    flight (transmit_receive role). Submit returns queue_saturated when that sum reaches the
 *    route's queue capacity; items arriving at a full queue are dropped (reject-new) and counted.
 *  - Item metadata: a PDU received back on the local loop (transmit_receive role, byte-identical
 *    to an in-flight PDU) is delivered with the submitted item's metadata, so the item equals the
 *    submitted one. Items from other senders carry origin provider_generated, the local monotonic
 *    time, the configured clock domain, correlation "<protocol>.rx.<sequence>" and causation
 *    "<protocol>.wire.<wire id>"; contract, endpoint (route source), route and provider identities
 *    come from the route. Metadata does not travel on the wire.
 *  - receive() waits at most ProviderRuntimeOptions::loop_wait_ms when looped items are in flight
 *    and nothing is queued; items still missing after the wait are counted as loop_lost.
 *  - drain/close/state/reconcile and lifecycle authority checks follow the accepted loopback
 *    provider; close() releases the protocol resources.
 * Protocol progress (socket reads, SD timers) happens only inside provider calls; no thread is
 * created.
 * @ownership The provider references the binding table (string views and pointers inside it);
 * the table must outlive the provider. Queues are fixed arrays inside the provider object (no
 * heap use).
 * @thread_safety One mutex serializes every provider operation.
 * @failure Every rejected operation leaves other routes unchanged.
 */

#ifndef XVERSE_XCOM_VEHICLE_PROVIDERS_PROVIDER_COMMON_HPP
#define XVERSE_XCOM_VEHICLE_PROVIDERS_PROVIDER_COMMON_HPP

#include "xverse/xcom/provider.hpp"
#include "xverse/xcom_vehicle/stack/protected_pdu.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <ctime>
#include <limits>
#include <mutex>
#include <optional>
#include <span>
#include <string_view>

namespace xverse::xcom_vehicle::providers {

/** @brief Role of the local node on one route. */
enum class RouteRole : std::uint8_t {
  transmit,          ///< submit() sends; receive() is unsupported.
  receive,           ///< receive() delivers; submit() is unsupported.
  transmit_receive,  ///< Both; own PDUs return through the network (local loop).
};

/** @brief Provider runtime options. */
struct ProviderRuntimeOptions {
  /// Clock-domain identity stamped on items received from other senders.
  std::string_view clock_domain = "clock.xcom-vehicle.monotonic";
  /// Bounded wait in receive() for locally looped items still in flight.
  std::uint32_t loop_wait_ms = 50;
};

/** @brief Observable per-route counters (FR-011). */
struct RouteCounters {
  std::uint64_t submitted = 0;          ///< Items accepted by submit().
  std::uint64_t transmitted = 0;        ///< PDUs handed to the network.
  std::uint64_t tx_failures = 0;        ///< Protection or network send failures.
  std::uint64_t tx_saturated = 0;       ///< submit() rejected with queue_saturated.
  std::uint64_t rx_pdus = 0;            ///< PDUs read from the network for this route.
  std::uint64_t rx_malformed = 0;       ///< PDUs with a wrong length or frame format.
  std::uint64_t rx_rejected = 0;        ///< PDUs rejected by SecOC or E2E.
  std::uint64_t rx_queue_overflow = 0;  ///< Valid PDUs dropped at a full queue.
  std::uint64_t loop_matched = 0;       ///< Valid PDUs matched to an in-flight local item.
  std::uint64_t loop_lost = 0;          ///< In-flight local items that never returned.
  std::uint64_t items_received = 0;     ///< Items returned by receive().
  std::uint64_t items_invalid = 0;      ///< Received payloads that failed item construction.
  stack::ProtectedPduCounters tx_protection{};  ///< Transmit pipeline counters.
  stack::ProtectedPduCounters rx_protection{};  ///< Receive pipeline counters (statuses).
  std::uint64_t tx_no_subscribers = 0;  ///< Accepted items sent to zero subscribers (RF-012).
};

namespace detail {

/** @brief Fixed-capacity text copy (no heap). */
template <std::size_t Capacity>
struct Text {
  std::array<char, Capacity> bytes{};
  std::size_t size = 0;
  bool assign(std::string_view text) noexcept {
    if (text.size() > Capacity) {
      return false;
    }
    for (std::size_t i = 0; i < text.size(); ++i) {
      bytes[i] = text[i];
    }
    size = text.size();
    return true;
  }
  [[nodiscard]] std::string_view view() const noexcept { return {bytes.data(), size}; }
};

/** @return CLOCK_MONOTONIC in nanoseconds. */
inline std::int64_t monotonic_ns() noexcept {
  timespec now{};
  if (::clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
    return 0;
  }
  return static_cast<std::int64_t>(now.tv_sec) * 1000000000LL + now.tv_nsec;
}

/** @brief Format "<prefix><decimal>" into @p out. */
template <std::size_t Capacity>
void format_decimal(Text<Capacity>& out, std::string_view prefix, std::uint64_t value) noexcept {
  std::array<char, 20> digits{};
  std::size_t count = 0;
  do {
    digits[count++] = static_cast<char>('0' + value % 10U);
    value /= 10U;
  } while (value != 0U && count < digits.size());
  out.size = 0;
  for (char c : prefix) {
    if (out.size < Capacity) out.bytes[out.size++] = c;
  }
  while (count > 0U && out.size < Capacity) {
    out.bytes[out.size++] = digits[--count];
  }
}

/** @brief Format "<prefix>0x<hex>" into @p out. */
template <std::size_t Capacity>
void format_hex(Text<Capacity>& out, std::string_view prefix, std::uint32_t value) noexcept {
  constexpr char kHex[] = "0123456789abcdef";
  out.size = 0;
  for (char c : prefix) {
    if (out.size < Capacity) out.bytes[out.size++] = c;
  }
  const std::string_view lead = "0x";
  for (char c : lead) {
    if (out.size < Capacity) out.bytes[out.size++] = c;
  }
  bool started = false;
  for (int shift = 28; shift >= 0; shift -= 4) {
    const auto nibble = static_cast<std::uint32_t>((value >> static_cast<unsigned>(shift)) & 0xFU);
    if (nibble != 0U || started || shift == 0) {
      started = true;
      if (out.size < Capacity) out.bytes[out.size++] = kHex[nibble];
    }
  }
}

/** @brief Clear the E2E header fields of an Authentic PDU (provider-owned bytes). */
inline void clear_e2e_header(const stack::ProtectedPduConfig& config, std::span<std::uint8_t> pdu) noexcept {
  const auto clear_byte = [&pdu](std::size_t index) {
    if (index < pdu.size()) pdu[index] = 0U;
  };
  const auto clear_nibble = [&pdu](std::uint32_t bit_offset) {
    const std::size_t index = bit_offset / 8U;
    if (index < pdu.size()) {
      pdu[index] = static_cast<std::uint8_t>(pdu[index] & ~(0x0FU << (bit_offset % 8U)));
    }
  };
  if (config.e2e == stack::E2EProfile::p05) {
    const std::size_t base = config.p05.offset_bits / 8U;
    for (std::size_t i = 0; i < codec::kP05HeaderBytes; ++i) clear_byte(base + i);
  } else if (config.e2e == stack::E2EProfile::p11) {
    clear_byte(config.p11.crc_offset_bits / 8U);
    clear_nibble(config.p11.counter_offset_bits);
    if (config.p11.data_id_mode == codec::P11DataIdMode::nibble) {
      clear_nibble(config.p11.data_id_nibble_offset_bits);
    }
  }
}

/**
 * @brief Validate protection parameters against an Authentic PDU length.
 * @details The E2E data length must equal the Authentic PDU, so the E2E offsets are relative to
 * the PDU the provider protects. For SOME/IP this is the payload (`dataScope: payload`); a
 * header-inclusive (PRS-scope) table entry, whose data_length_bits include the 64 SOME/IP header
 * bits, is therefore rejected at prepare() with invalid_descriptor (RF-008).
 */
inline bool protection_matches(const stack::ProtectedPduConfig& config, std::size_t authentic_length,
                               std::size_t pdu_length) noexcept {
  if (!stack::protected_pdu_config_is_valid(config) ||
      stack::protected_pdu_length(config, authentic_length) != pdu_length) {
    return false;
  }
  if (config.e2e == stack::E2EProfile::p05) {
    return config.p05.data_length_bits == authentic_length * 8U;
  }
  if (config.e2e == stack::E2EProfile::p11) {
    return config.p11.data_length_bits == authentic_length * 8U;
  }
  return true;
}

/** @brief Result of a derived transmit hook. */
enum class TxStatus : std::uint8_t {
  sent,          ///< Handed to the network; the local loop will return it.
  sent_no_loop,  ///< Handed to the network; no local loop expected.
  no_subscribers,  ///< Protected but sent to nobody (SOME/IP eventgroup without subscribers).
  saturated,     ///< Network transmit queue full.
  failed,        ///< Other send failure.
};

/**
 * @brief CRTP base implementing the CommunicationProvider route mechanics.
 * @tparam Derived Provider class with the hooks validate_entry(), open_route(), close_route(),
 *         transmit(), pump(), wait_readable(), wire_id(), kRxCorrelationPrefix and
 *         kWireCausationPrefix (called with the provider mutex held).
 * @tparam Binding Binding-table entry type with members route_id, role and protection.
 * @tparam MaxRoutes Route capacity; @tparam MaxPdu protected PDU capacity in bytes;
 * @tparam MaxQueue per-route queue capacity.
 */
template <typename Derived, typename Binding, std::size_t MaxRoutes, std::size_t MaxPdu,
          std::size_t MaxQueue>
class ProviderBase : public xcom::CommunicationProvider {
 public:
  static constexpr std::size_t kMaximumRoutes = MaxRoutes;
  static constexpr std::size_t kMaximumPduBytes = MaxPdu;
  static constexpr std::size_t kMaximumQueueItems = MaxQueue;

  ProviderBase(const ProviderBase&) = delete;
  ProviderBase& operator=(const ProviderBase&) = delete;

  [[nodiscard]] const xcom::ProviderDescriptor& descriptor() const noexcept override { return descriptor_; }
  [[nodiscard]] std::uint64_t instance_id() const noexcept override { return instance_id_; }

  /**
   * @return true when the descriptor claims only what the provider implements: message_event and/or
   * signal_state_update, best-effort delivery, unordered and/or per-route FIFO ordering, and bounds
   * within the fixed capacities.
   */
  [[nodiscard]] bool descriptor_compatible() const noexcept override {
    constexpr std::uint8_t kInteractions =
        xcom::interaction_capability_bit(xcom::InteractionKind::message_event) |
        xcom::interaction_capability_bit(xcom::InteractionKind::signal_state_update);
    constexpr std::uint8_t kOrdering =
        xcom::ordering_capability_bit(xcom::OrderingCapability::unordered) |
        xcom::ordering_capability_bit(xcom::OrderingCapability::per_route_fifo);
    return descriptor_.interaction_mask() != 0U && (descriptor_.interaction_mask() & ~kInteractions) == 0U &&
           descriptor_.delivery_mask() ==
               xcom::delivery_capability_bit(xcom::DeliveryCapability::best_effort) &&
           descriptor_.ordering_mask() != 0U && (descriptor_.ordering_mask() & ~kOrdering) == 0U &&
           descriptor_.maximum_routes() <= MaxRoutes && descriptor_.maximum_queue_items() <= MaxQueue &&
           descriptor_.maximum_payload_bytes() <= MaxPdu;
  }

  /** @return Counters of the most recent route prepared for @p route_id, if any. */
  [[nodiscard]] std::optional<RouteCounters> counters(std::string_view route_id) const noexcept {
    const std::lock_guard lock(mutex_);
    for (const auto& route : routes_) {
      if (route.binding.has_value() && route.binding->route_spec().route_id().value() == route_id) {
        RouteCounters copy = route.counters;
        if (route.tx) copy.tx_protection = route.tx->counters();
        if (route.rx) copy.rx_protection = route.rx->counters();
        return copy;
      }
    }
    return std::nullopt;
  }

 protected:
  struct Meta {
    xcom::OriginKind origin = xcom::OriginKind::component;
    std::int64_t timestamp_ns = 0;
    Text<xcom::kMaximumIdentityBytes> clock_domain{};
    Text<xcom::kMaximumIdentityBytes> correlation{};
    Text<xcom::kMaximumIdentityBytes> causation{};
  };
  struct QueueEntry {
    std::array<std::uint8_t, MaxPdu> payload{};
    std::size_t length = 0;
    bool has_meta = false;
    Meta meta{};
    std::int64_t received_ns = 0;
    std::uint64_t sequence = 0;
  };
  struct InFlight {
    std::array<std::uint8_t, MaxPdu> pdu{};
    std::size_t length = 0;
    Meta meta{};
  };
  struct Route {
    std::optional<xcom::ProviderRouteBinding> binding{};
    std::optional<xcom::ProviderRouteToken> token{};
    xcom::ProviderRouteState state = xcom::ProviderRouteState::closed;
    const Binding* entry = nullptr;
    std::size_t authentic_length = 0;
    std::size_t pdu_length = 0;
    std::size_t capacity = 0;
    std::array<QueueEntry, MaxQueue> queue{};
    std::size_t head = 0;
    std::size_t size = 0;
    std::array<InFlight, MaxQueue> in_flight{};
    std::size_t flight_head = 0;
    std::size_t flight_size = 0;
    std::optional<stack::ProtectedPduTx> tx{};
    std::optional<stack::ProtectedPduRx> rx{};
    RouteCounters counters{};
    bool resources_open = false;

    [[nodiscard]] bool transmits() const noexcept { return entry->role != RouteRole::receive; }
    [[nodiscard]] bool receives() const noexcept { return entry->role != RouteRole::transmit; }
  };

  ProviderBase(const xcom::ProviderDescriptor& descriptor, std::span<const Binding> bindings,
               const ProviderRuntimeOptions& options) noexcept
      : descriptor_(descriptor), bindings_(bindings), options_(options) {
    static std::atomic<std::uint64_t> next_instance{1U};
    instance_id_ = next_instance.fetch_add(1U);
    if (instance_id_ == 0U) {
      instance_id_ = next_instance.fetch_add(1U);
    }
  }
  ~ProviderBase() override = default;

  /** @brief Deliver one PDU read from the network to route @p index (called from pump()). */
  void deliver(std::size_t index, std::span<const std::uint8_t> pdu) noexcept {
    Route& route = routes_[index];
    if (!route.binding || !route.rx ||
        (route.state != xcom::ProviderRouteState::active && route.state != xcom::ProviderRouteState::draining)) {
      return;
    }
    ++route.counters.rx_pdus;
    if (pdu.size() != route.pdu_length) {
      ++route.counters.rx_malformed;
      return;
    }
    const stack::PduRxResult result = route.rx->receive(pdu);
    if (!result.delivered) {
      ++route.counters.rx_rejected;
      return;
    }
    // Local-loop provenance: a byte-identical in-flight PDU (oldest first; skipped ones are lost).
    const Meta* meta = nullptr;
    Meta matched{};
    for (std::size_t i = 0; i < route.flight_size; ++i) {
      const InFlight& flight = route.in_flight[(route.flight_head + i) % MaxQueue];
      if (flight.length == pdu.size() && std::equal(pdu.begin(), pdu.end(), flight.pdu.begin())) {
        matched = flight.meta;
        meta = &matched;
        route.counters.loop_lost += i;
        route.flight_head = (route.flight_head + i + 1U) % MaxQueue;
        route.flight_size -= i + 1U;
        ++route.counters.loop_matched;
        break;
      }
    }
    if (route.size + route.flight_size >= route.capacity) {
      ++route.counters.rx_queue_overflow;
      return;
    }
    QueueEntry& slot = route.queue[(route.head + route.size) % MaxQueue];
    slot.length = result.authentic.size();
    std::copy(result.authentic.begin(), result.authentic.end(), slot.payload.begin());
    clear_e2e_header(route.entry->protection, std::span<std::uint8_t>(slot.payload.data(), slot.length));
    slot.has_meta = meta != nullptr;
    if (meta != nullptr) {
      slot.meta = *meta;
    }
    slot.received_ns = monotonic_ns();
    slot.sequence = ++rx_sequence_;
    ++route.size;
  }

  [[nodiscard]] Route& route_at(std::size_t index) noexcept { return routes_[index]; }
  [[nodiscard]] const Route& route_at(std::size_t index) const noexcept { return routes_[index]; }
  [[nodiscard]] std::span<const Binding> bindings() const noexcept { return bindings_; }
  [[nodiscard]] const ProviderRuntimeOptions& options() const noexcept { return options_; }
  [[nodiscard]] std::mutex& mutex() const noexcept { return mutex_; }

  /** @brief Release the protocol resources of every route (derived destructors call this). */
  void release_all() noexcept {
    const std::lock_guard lock(mutex_);
    for (auto& route : routes_) {
      release(route);
    }
  }

 private:
  friend class xcom::ProviderComposition;

  Derived& self() noexcept { return static_cast<Derived&>(*this); }

  [[nodiscard]] Route* authenticate(const xcom::ProviderRouteToken& token) noexcept {
    for (auto& route : routes_) {
      if (route.token.has_value() && *route.token == token) {
        return &route;
      }
    }
    return nullptr;
  }
  [[nodiscard]] const Route* authenticate(const xcom::ProviderRouteToken& token) const noexcept {
    return const_cast<ProviderBase*>(this)->authenticate(token);
  }
  [[nodiscard]] std::size_t index_of(const Route& route) const noexcept {
    return static_cast<std::size_t>(&route - routes_.data());
  }

  // Same lifecycle authority rules as the accepted LoopbackProvider.
  [[nodiscard]] static bool lifecycle_matches(const Route& record, const xcom::LifecycleController& lifecycle,
                                              bool allow_draining) noexcept {
    using xcom::LifecycleState;
    const auto& binding = *record.binding;
    const auto route = lifecycle.route_snapshot(binding.route_handle());
    const auto source = lifecycle.endpoint_snapshot(binding.source_handle());
    const auto destination = lifecycle.endpoint_snapshot(binding.destination_handle());
    if (!route.has_value() || !source.has_value() || !destination.has_value() ||
        route.value()->generation() != binding.route_handle().generation() ||
        source.value()->generation() != binding.source_handle().generation() ||
        destination.value()->generation() != binding.destination_handle().generation() ||
        route.value()->plan_digest() != binding.route_spec().plan_digest() ||
        source.value()->plan_digest() != binding.route_spec().plan_digest() ||
        destination.value()->plan_digest() != binding.route_spec().plan_digest()) {
      return false;
    }
    if (record.state == xcom::ProviderRouteState::prepared) {
      return route.value()->state() == LifecycleState::validated &&
             (source.value()->state() == LifecycleState::validated ||
              source.value()->state() == LifecycleState::active) &&
             (destination.value()->state() == LifecycleState::validated ||
              destination.value()->state() == LifecycleState::active);
    }
    if (record.state == xcom::ProviderRouteState::active) {
      return route.value()->state() == LifecycleState::active &&
             source.value()->state() == LifecycleState::active &&
             destination.value()->state() == LifecycleState::active;
    }
    if (record.state == xcom::ProviderRouteState::draining) {
      return allow_draining && route.value()->state() == LifecycleState::draining &&
             source.value()->state() == LifecycleState::active &&
             destination.value()->state() == LifecycleState::active;
    }
    return route.value()->state() == LifecycleState::closed;
  }

  [[nodiscard]] static std::optional<xcom::ProviderRouteStateValue> state_value(const Route& record) noexcept {
    return xcom::ProviderRouteStateValue::create(*record.token, record.state, record.size + record.flight_size,
                                                 record.capacity);
  }

  void release(Route& route) noexcept {
    if (route.resources_open) {
      self().close_route(index_of(route));
      route.resources_open = false;
    }
  }

  [[nodiscard]] xcom::ProviderResult<xcom::ProviderRouteToken> prepare(
      const xcom::ProviderRouteBinding& binding) noexcept override {
    using Out = xcom::ProviderResult<xcom::ProviderRouteToken>;
    const std::lock_guard lock(mutex_);
    const std::string_view route_id = binding.route_spec().route_id().value();
    const Binding* entry = nullptr;
    for (const Binding& candidate : bindings_) {
      if (candidate.route_id == route_id) {
        entry = &candidate;
        break;
      }
    }
    if (entry == nullptr) {
      return Out::without_value(xcom::ProviderOutcome::route_mismatch);
    }
    if (binding.interaction_kind() != xcom::InteractionKind::message_event &&
        binding.interaction_kind() != xcom::InteractionKind::signal_state_update) {
      return Out::without_value(xcom::ProviderOutcome::unsupported_interaction);
    }
    if (binding.delivery() != xcom::DeliveryCapability::best_effort) {
      return Out::without_value(xcom::ProviderOutcome::unsupported_delivery);
    }
    if (binding.queue_capacity() == 0U || binding.queue_capacity() > MaxQueue) {
      return Out::without_value(xcom::ProviderOutcome::queue_limit_exceeded);
    }
    std::size_t authentic_length = 0;
    std::size_t pdu_length = 0;
    if (!self().validate_entry(*entry, authentic_length, pdu_length) || pdu_length > MaxPdu ||
        !protection_matches(entry->protection, authentic_length, pdu_length)) {
      return Out::without_value(xcom::ProviderOutcome::invalid_descriptor);
    }
    if (binding.maximum_payload_bytes() > authentic_length) {
      return Out::without_value(xcom::ProviderOutcome::payload_limit_exceeded);
    }
    const std::size_t configured = descriptor_.maximum_routes() < MaxRoutes ? descriptor_.maximum_routes() : MaxRoutes;
    std::size_t reusable = configured;
    for (std::size_t index = 0; index < configured; ++index) {
      Route& route = routes_[index];
      if (!route.binding.has_value()) {
        if (reusable == configured) reusable = index;
        continue;
      }
      if (route.state != xcom::ProviderRouteState::closed &&
          route.binding->route_spec().route_id() == binding.route_spec().route_id()) {
        return Out::without_value(xcom::ProviderOutcome::route_mismatch);
      }
      if (route.state == xcom::ProviderRouteState::closed &&
          (reusable == configured || route.binding->route_spec().route_id() == binding.route_spec().route_id())) {
        reusable = index;
      }
    }
    if (reusable == configured || next_generation_ == std::numeric_limits<std::uint64_t>::max()) {
      return Out::without_value(xcom::ProviderOutcome::route_capacity_exhausted);
    }
    const auto token = xcom::ProviderRouteToken::create(next_generation_);
    if (!token.has_value()) {
      return Out::without_value(xcom::ProviderOutcome::route_capacity_exhausted);
    }
    ++next_generation_;
    Route& route = routes_[reusable];
    release(route);
    route.binding.reset();
    route.binding.emplace(binding);
    route.token.reset();
    route.token.emplace(*token);
    route.state = xcom::ProviderRouteState::prepared;
    route.entry = entry;
    route.authentic_length = authentic_length;
    route.pdu_length = pdu_length;
    route.capacity = binding.queue_capacity();
    route.head = route.size = route.flight_head = route.flight_size = 0;
    route.counters = RouteCounters{};
    route.tx.reset();
    route.rx.reset();
    if (route.transmits()) route.tx.emplace(entry->protection);
    if (route.receives()) route.rx.emplace(entry->protection);
    return Out::with_value(xcom::ProviderOutcome::prepared, *token);
  }

  [[nodiscard]] xcom::ProviderStatus activate(const xcom::ProviderRouteToken& token,
                                              const xcom::LifecycleController& lifecycle) noexcept override {
    using xcom::ProviderOutcome;
    using xcom::ProviderStatus;
    const std::lock_guard lock(mutex_);
    Route* record = authenticate(token);
    if (record == nullptr) {
      return ProviderStatus(ProviderOutcome::invalid_provider_route_handle);
    }
    if (record->state == xcom::ProviderRouteState::active) {
      const auto route = lifecycle.route_snapshot(record->binding->route_handle());
      return route.has_value() && (route.value()->state() == xcom::LifecycleState::validated ||
                                   lifecycle_matches(*record, lifecycle, false))
                 ? ProviderStatus(ProviderOutcome::activated)
                 : ProviderStatus(ProviderOutcome::lifecycle_mismatch);
    }
    if (record->state != xcom::ProviderRouteState::prepared || !lifecycle_matches(*record, lifecycle, false)) {
      return ProviderStatus(ProviderOutcome::lifecycle_mismatch);
    }
    const std::size_t index = index_of(*record);
    if (!self().open_route(index)) {
      self().close_route(index);
      return ProviderStatus(ProviderOutcome::interrupted_resource);
    }
    record->resources_open = true;
    record->state = xcom::ProviderRouteState::active;
    return ProviderStatus(ProviderOutcome::activated);
  }

  [[nodiscard]] xcom::ProviderStatus submit(const xcom::ProviderRouteToken& token, const xcom::CommunicationItem& item,
                                            const xcom::LifecycleController& lifecycle) noexcept override {
    using xcom::ProviderOutcome;
    using xcom::ProviderStatus;
    const std::lock_guard lock(mutex_);
    Route* record = authenticate(token);
    if (record == nullptr) {
      return ProviderStatus(ProviderOutcome::invalid_provider_route_handle);
    }
    if (record->state != xcom::ProviderRouteState::active) {
      return ProviderStatus(ProviderOutcome::inactive_route);
    }
    if (!lifecycle_matches(*record, lifecycle, false)) {
      return ProviderStatus(ProviderOutcome::lifecycle_mismatch);
    }
    const xcom::RouteSpec& route = record->binding->route_spec();
    const xcom::CommunicationContract& contract = route.contract();
    if (item.contract_id() != contract.contract_id() || item.contract_version() != contract.contract_version() ||
        item.interface_id() != contract.interface_id() || item.schema_id() != contract.schema_id() ||
        item.schema_version() != contract.schema_version() ||
        item.interaction_kind() != contract.interaction_kind() ||
        item.endpoint_id() != route.source_endpoint_id() || item.route_id() != route.route_id() ||
        item.provider_id() != route.provider_id()) {
      return ProviderStatus(ProviderOutcome::item_mismatch);
    }
    if (!record->transmits()) {
      return ProviderStatus(ProviderOutcome::unsupported_interaction);
    }
    const auto payload = item.payload().bytes();
    if (payload.size() > record->binding->maximum_payload_bytes() || payload.size() > record->authentic_length) {
      return ProviderStatus(ProviderOutcome::payload_limit_exceeded);
    }
    if (payload.size() != record->authentic_length) {
      return ProviderStatus(ProviderOutcome::item_mismatch);
    }
    const std::size_t index = index_of(*record);
    self().pump();  // account for returned loop items before the saturation check
    if (record->size + record->flight_size >= record->capacity) {
      ++record->counters.tx_saturated;
      return ProviderStatus(ProviderOutcome::queue_saturated);
    }
    std::array<std::uint8_t, MaxPdu> authentic{};
    for (std::size_t i = 0; i < payload.size(); ++i) {
      authentic[i] = std::to_integer<std::uint8_t>(payload[i]);
    }
    std::array<std::uint8_t, MaxPdu> pdu{};
    const stack::PduTxResult protected_pdu =
        record->tx->protect(std::span<const std::uint8_t>(authentic.data(), payload.size()), pdu);
    if (!protected_pdu.ok || protected_pdu.length != record->pdu_length) {
      ++record->counters.tx_failures;
      return ProviderStatus(ProviderOutcome::interrupted_resource);
    }
    const std::span<const std::uint8_t> wire(pdu.data(), protected_pdu.length);
    const TxStatus status = self().transmit(index, wire);
    if (status == TxStatus::saturated) {
      ++record->counters.tx_saturated;
      return ProviderStatus(ProviderOutcome::queue_saturated);
    }
    if (status == TxStatus::failed) {
      ++record->counters.tx_failures;
      return ProviderStatus(ProviderOutcome::interrupted_resource);
    }
    if (status == TxStatus::no_subscribers) {
      ++record->counters.tx_no_subscribers;  // RF-012: accepted, but nothing was handed to the network
      ++record->counters.submitted;
      return ProviderStatus(ProviderOutcome::accepted);
    }
    ++record->counters.transmitted;
    ++record->counters.submitted;
    if (status == TxStatus::sent && record->receives()) {
      InFlight& flight = record->in_flight[(record->flight_head + record->flight_size) % MaxQueue];
      std::copy(wire.begin(), wire.end(), flight.pdu.begin());
      flight.length = wire.size();
      flight.meta.origin = item.origin();
      flight.meta.timestamp_ns = item.timestamp().nanoseconds();
      flight.meta.clock_domain.assign(item.clock_domain().value());
      flight.meta.correlation.assign(item.correlation_id().value());
      flight.meta.causation.assign(item.causation_id().value());
      ++record->flight_size;
    }
    return ProviderStatus(ProviderOutcome::accepted);
  }

  [[nodiscard]] xcom::ProviderResult<xcom::CommunicationItem> receive(
      const xcom::ProviderRouteToken& token, const xcom::LifecycleController& lifecycle) noexcept override {
    using Out = xcom::ProviderResult<xcom::CommunicationItem>;
    using xcom::ProviderOutcome;
    const std::lock_guard lock(mutex_);
    Route* record = authenticate(token);
    if (record == nullptr) {
      return Out::without_value(ProviderOutcome::invalid_provider_route_handle);
    }
    if (record->state != xcom::ProviderRouteState::active && record->state != xcom::ProviderRouteState::draining) {
      return Out::without_value(ProviderOutcome::inactive_route);
    }
    if (!lifecycle_matches(*record, lifecycle, true)) {
      return Out::without_value(ProviderOutcome::lifecycle_mismatch);
    }
    if (!record->receives()) {
      return Out::without_value(ProviderOutcome::unsupported_interaction);
    }
    const std::size_t index = index_of(*record);
    self().pump();
    if (record->size == 0U && record->flight_size > 0U) {
      const std::int64_t deadline = monotonic_ns() + static_cast<std::int64_t>(options_.loop_wait_ms) * 1000000LL;
      for (;;) {
        const std::int64_t now = monotonic_ns();
        if (record->size != 0U || record->flight_size == 0U || now >= deadline) {
          break;
        }
        const int remaining_ms = static_cast<int>((deadline - now + 999999LL) / 1000000LL);
        self().wait_readable(index, remaining_ms < 1 ? 1 : remaining_ms);
        self().pump();
      }
      if (record->size == 0U && record->flight_size > 0U) {
        record->counters.loop_lost += record->flight_size;
        record->flight_size = 0;
      }
    }
    while (record->size > 0U) {
      const QueueEntry& entry = record->queue[record->head];
      record->head = (record->head + 1U) % MaxQueue;
      --record->size;
      const xcom::RouteSpec& route = record->binding->route_spec();
      const xcom::CommunicationContract& contract = route.contract();
      Text<xcom::kMaximumIdentityBytes> correlation{};
      Text<xcom::kMaximumIdentityBytes> causation{};
      std::string_view clock_domain = options_.clock_domain;
      xcom::OriginKind origin = xcom::OriginKind::provider_generated;
      std::int64_t timestamp = entry.received_ns;
      if (entry.has_meta) {
        origin = entry.meta.origin;
        timestamp = entry.meta.timestamp_ns;
        clock_domain = entry.meta.clock_domain.view();
        correlation = entry.meta.correlation;
        causation = entry.meta.causation;
      } else {
        format_decimal(correlation, std::string_view(Derived::kRxCorrelationPrefix), entry.sequence);
        format_hex(causation, std::string_view(Derived::kWireCausationPrefix), self().wire_id(index));
      }
      std::array<std::byte, MaxPdu> bytes{};
      for (std::size_t i = 0; i < entry.length; ++i) {
        bytes[i] = std::byte{entry.payload[i]};
      }
      const xcom::CommunicationItemInput input{
          contract.contract_id().value(), contract.contract_version().value(), contract.interface_id().value(),
          route.source_endpoint_id().value(), contract.schema_id().value(), contract.schema_version().value(),
          contract.interaction_kind(), origin, xcom::Timestamp(timestamp), clock_domain, correlation.view(),
          causation.view(), route.route_id().value(), route.provider_id().value(),
          std::span<const std::byte>(bytes.data(), entry.length)};
      const auto item = xcom::CommunicationItem::create(input, contract);
      if (!item.has_value()) {
        ++record->counters.items_invalid;
        continue;
      }
      ++record->counters.items_received;
      return Out::with_value(ProviderOutcome::received, *item.value());
    }
    return Out::without_value(ProviderOutcome::queue_empty);
  }

  [[nodiscard]] xcom::ProviderStatus drain(const xcom::ProviderRouteToken& token,
                                           const xcom::LifecycleController& lifecycle) noexcept override {
    using xcom::ProviderOutcome;
    using xcom::ProviderStatus;
    const std::lock_guard lock(mutex_);
    Route* record = authenticate(token);
    if (record == nullptr) {
      return ProviderStatus(ProviderOutcome::invalid_provider_route_handle);
    }
    if (record->state == xcom::ProviderRouteState::draining) {
      return lifecycle_matches(*record, lifecycle, true) ? ProviderStatus(ProviderOutcome::draining)
                                                         : ProviderStatus(ProviderOutcome::lifecycle_mismatch);
    }
    if (record->state != xcom::ProviderRouteState::active || !lifecycle_matches(*record, lifecycle, false)) {
      return ProviderStatus(ProviderOutcome::inactive_route);
    }
    record->state = xcom::ProviderRouteState::draining;
    return ProviderStatus(ProviderOutcome::draining);
  }

  [[nodiscard]] xcom::ProviderStatus close(const xcom::ProviderRouteToken& token,
                                           const xcom::LifecycleController& lifecycle) noexcept override {
    using xcom::ProviderOutcome;
    using xcom::ProviderStatus;
    const std::lock_guard lock(mutex_);
    Route* record = authenticate(token);
    if (record == nullptr) {
      return ProviderStatus(ProviderOutcome::invalid_provider_route_handle);
    }
    if (record->state == xcom::ProviderRouteState::closed) {
      return lifecycle_matches(*record, lifecycle, true) ? ProviderStatus(ProviderOutcome::closed)
                                                         : ProviderStatus(ProviderOutcome::lifecycle_mismatch);
    }
    if (record->state != xcom::ProviderRouteState::draining || !lifecycle_matches(*record, lifecycle, true)) {
      return ProviderStatus(ProviderOutcome::inactive_route);
    }
    if (record->size + record->flight_size != 0U) {
      return ProviderStatus(ProviderOutcome::queued_items_remain);
    }
    record->state = xcom::ProviderRouteState::closed;
    release(*record);
    return ProviderStatus(ProviderOutcome::closed);
  }

  [[nodiscard]] xcom::ProviderResult<xcom::ProviderRouteStateValue> state(
      const xcom::ProviderRouteToken& token) const noexcept override {
    using Out = xcom::ProviderResult<xcom::ProviderRouteStateValue>;
    const std::lock_guard lock(mutex_);
    const Route* record = authenticate(token);
    if (record == nullptr) {
      return Out::without_value(xcom::ProviderOutcome::invalid_provider_route_handle);
    }
    const auto current = state_value(*record);
    return current.has_value() ? Out::with_value(xcom::ProviderOutcome::reconciled, *current)
                               : Out::without_value(xcom::ProviderOutcome::interrupted_resource);
  }

  [[nodiscard]] xcom::ProviderResult<xcom::ProviderRouteStateValue> reconcile(
      const xcom::ProviderRouteToken& token, const xcom::LifecycleController& lifecycle) const noexcept override {
    using Out = xcom::ProviderResult<xcom::ProviderRouteStateValue>;
    const std::lock_guard lock(mutex_);
    const Route* record = authenticate(token);
    if (record == nullptr) {
      return Out::without_value(xcom::ProviderOutcome::invalid_provider_route_handle);
    }
    if (!lifecycle_matches(*record, lifecycle, true)) {
      return Out::without_value(xcom::ProviderOutcome::interrupted_resource);
    }
    const auto current = state_value(*record);
    return current.has_value() ? Out::with_value(xcom::ProviderOutcome::reconciled, *current)
                               : Out::without_value(xcom::ProviderOutcome::interrupted_resource);
  }

  xcom::ProviderDescriptor descriptor_;
  std::span<const Binding> bindings_;
  ProviderRuntimeOptions options_;
  std::uint64_t instance_id_ = 0;
  std::uint64_t next_generation_ = 1U;
  std::uint64_t rx_sequence_ = 0;
  mutable std::mutex mutex_;
  std::array<Route, MaxRoutes> routes_{};
};

}  // namespace detail
}  // namespace xverse::xcom_vehicle::providers

#endif  // XVERSE_XCOM_VEHICLE_PROVIDERS_PROVIDER_COMMON_HPP
