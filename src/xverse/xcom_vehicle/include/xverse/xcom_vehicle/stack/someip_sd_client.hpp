/**
 * @file someip_sd_client.hpp
 * @ingroup xcom_vehicle_stack
 * @brief SOME/IP-SD client for one required service instance and its eventgroups.
 * @details Reference: AUTOSAR FO R24-11 PRS SOME/IP-SD, sections 5.1.3, 5.1.4 and 5.1.6.
 *  - FindService only while the service state is unknown ([PRS_SOMEIPSD_00350]): Initial Wait,
 *    Repetition with doubling delay, stopped by a matching offer ([PRS_SOMEIPSD_00408]); no
 *    cyclic finds in Main ([PRS_SOMEIPSD_00415]).
 *  - Offer matching ([PRS_SOMEIPSD_00826], [PRS_SOMEIPSD_00827]); offers must reference an IPv4
 *    UDP endpoint, otherwise they are ignored ([PRS_SOMEIPSD_00357], [PRS_SOMEIPSD_00233]).
 *    Availability lasts for the offer TTL; expiry marks the service unavailable.
 *  - Each offer triggers SubscribeEventgroup for every configured eventgroup, sent by unicast
 *    to the offering SD endpoint ([PRS_SOMEIPSD_00446], [PRS_SOMEIPSD_00449],
 *    [PRS_SOMEIPSD_00472]), delayed by REQUEST_RESPONSE_DELAY after a multicast offer
 *    ([PRS_SOMEIPSD_00417]). If the previous subscription was not yet acknowledged when a
 *    multicast offer triggers the next one, a StopSubscribe and a Subscribe are sent in the same
 *    message ([PRS_SOMEIPSD_00463], not for unicast offers [PRS_SOMEIPSD_00577]).
 *  - Ack (TTL > 0) marks the eventgroup subscribed until its TTL; Nack (TTL 0) marks it nacked
 *    ([PRS_SOMEIPSD_00391], [PRS_SOMEIPSD_00394], [PRS_SOMEIPSD_00829]). Ack/Nack received via
 *    multicast are ignored ([PRS_SOMEIPSD_00472]).
 *  - SUBSCRIBE_RETRY_MAX/DELAY resend unanswered subscriptions ([PRS_SOMEIPSD_00808]).
 *  - StopOffer deletes subscriptions and suppresses finds ([PRS_SOMEIPSD_00429],
 *    [PRS_SOMEIPSD_00430]); a detected server reboot is handled as a StopOffer before the
 *    message's entries are processed ([PRS_SOMEIPSD_00449]).
 *  - stop() sends StopSubscribe for subscribed eventgroups ([PRS_SOMEIPSD_00431]).
 *  - Events are accepted only from the offered UDP endpoint ([PRS_SOMEIPSD_00480]) while at
 *    least one eventgroup is subscribed.
 * Implementation choice: after offer TTL expiry the client waits for the next offer (no new
 * Find phase) until restarted.
 * @tparam MaxEventgroups Required eventgroup capacity.
 * @tparam MaxPeers Session relation capacity.
 * @ownership References caller-owned ports, clock and eventgroup table.
 * @lifetime Ports, clock and the eventgroup span must outlive the client.
 * @thread_safety Not thread-safe.
 * @failure Failures are counted in SdClientCounters; nothing throws or allocates.
 */

#ifndef XVERSE_XCOM_VEHICLE_STACK_SOMEIP_SD_CLIENT_HPP
#define XVERSE_XCOM_VEHICLE_STACK_SOMEIP_SD_CLIENT_HPP

#include "xverse/xcom_vehicle/codec/someip.hpp"
#include "xverse/xcom_vehicle/codec/someip_sd.hpp"
#include "xverse/xcom_vehicle/stack/io_port.hpp"
#include "xverse/xcom_vehicle/stack/sd_common.hpp"
#include "xverse/xcom_vehicle/stack/sd_session.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xverse::xcom_vehicle::stack {

/** @brief Client configuration. */
struct SdClientConfig {
  ServiceIdentity service{};                         ///< Required service (wildcards allowed).
  std::span<const std::uint16_t> eventgroups{};      ///< Eventgroups to subscribe.
  std::uint32_t subscribe_ttl_s = 3;                 ///< Subscription TTL.
  std::uint32_t find_ttl_s = 3;                      ///< TTL field of Find entries (ignored by receivers).
  Ipv4Endpoint event_endpoint{};                     ///< Local UDP endpoint receiving events.
  SdTiming timing{};                                 ///< SD timing.
  std::uint8_t subscribe_retry_max = 0;              ///< SUBSCRIBE_RETRY_MAX.
  std::uint32_t subscribe_retry_delay_ms = 0;        ///< SUBSCRIBE_RETRY_DELAY.
  Ipv4Endpoint sd_multicast = kDefaultSdMulticast;   ///< SD multicast group and port.
  std::uint32_t random_seed = 2;                     ///< Seed for INITIAL/REQUEST_RESPONSE delay.
};

/** @brief Per-eventgroup subscription state. */
enum class SubscriptionState : std::uint8_t { not_subscribed, pending_ack, subscribed, nacked };

/** @brief Information about the currently available service instance. */
struct AvailableService {
  std::uint16_t instance_id = 0;      ///< Offered instance.
  std::uint8_t major_version = 0;     ///< Offered major version.
  std::uint32_t minor_version = 0;    ///< Offered minor version.
  Ipv4Endpoint sd_endpoint{};         ///< Server SD endpoint (source of the offer).
  Ipv4Endpoint service_endpoint{};    ///< Server UDP endpoint (from the endpoint option).
};

/** @brief Observable client counters. */
struct SdClientCounters {
  std::uint32_t finds_sent = 0;           ///< FindService messages.
  std::uint32_t offers_received = 0;      ///< Matching offers.
  std::uint32_t offers_ignored = 0;       ///< Matching offers without a valid UDP endpoint.
  std::uint32_t stop_offers_received = 0; ///< Matching StopOffers.
  std::uint32_t offer_ttl_expired = 0;    ///< Availability lost by TTL expiry.
  std::uint32_t subscribes_sent = 0;      ///< Subscribe entries sent.
  std::uint32_t acks_received = 0;        ///< Matching Ack entries.
  std::uint32_t nacks_received = 0;       ///< Matching Nack entries.
  std::uint32_t subscriptions_expired = 0;///< Subscriptions lost by TTL.
  std::uint32_t multicast_only_ignored = 0;///< Ack/Nack received via multicast.
  std::uint32_t malformed_dropped = 0;    ///< Datagrams/messages failing SOME/IP or SD checks.
  std::uint32_t reboots_detected = 0;     ///< Server reboots detected.
  std::uint32_t events_received = 0;      ///< Events accepted.
  std::uint32_t events_rejected = 0;      ///< Event datagrams rejected by the filters.
  std::uint32_t send_failures = 0;        ///< Port send failures.
};

/** @brief SOME/IP-SD client state machine. */
template <std::size_t MaxEventgroups, std::size_t MaxPeers = 8>
class SdClient final {
 public:
  /**
   * @brief Create a stopped client.
   * @param config Configuration (copied; the eventgroup span is referenced).
   * @param sd_port Port bound to SD_PORT and joined to the SD multicast group.
   * @param event_port Port bound to config.event_endpoint.
   * @param clock Monotonic clock.
   */
  SdClient(const SdClientConfig& config, DatagramPort& sd_port, DatagramPort& event_port,
           const Clock& clock) noexcept
      : config_(config), sd_port_(sd_port), event_port_(event_port), clock_(clock),
        random_(config.random_seed) {
    eventgroup_count_ = config_.eventgroups.size() < MaxEventgroups ? config_.eventgroups.size()
                                                                    : MaxEventgroups;
    for (std::size_t i = 0; i < eventgroup_count_; ++i) {
      groups_[i].id = config_.eventgroups[i];
    }
  }

  /**
   * @brief Create a stopped entity that shares the node-level SD transmit session table.
   * @details Every SD entity of one node sending from the same SD endpoint must use one shared
   *          table, so that peers see one monotonic session sequence per sender (IF-001).
   * @param shared_tx_sessions Node-level table; must outlive this object.
   */
  SdClient(const SdClientConfig& config, DatagramPort& sd_port, DatagramPort& event_port,
           const Clock& clock, SdTxSessionTable<MaxPeers>& shared_tx_sessions) noexcept
      : SdClient(config, sd_port, event_port, clock) {
    shared_tx_sessions_ = &shared_tx_sessions;
  }

  /** @brief Service requested and link up: enter Initial Wait ([PRS_SOMEIPSD_00397]). */
  void start() noexcept {
    phase_ = SdPhase::initial_wait;
    next_send_ms_ = clock_.now_ms() + random_.between(config_.timing.initial_delay_min_ms,
                                                      config_.timing.initial_delay_max_ms);
    repetitions_sent_ = 0;
  }

  /** @brief Release the service: StopSubscribe for subscribed eventgroups, then go down. */
  void stop() noexcept {
    if (service_) {
      Builder builder;
      for (std::size_t i = 0; i < eventgroup_count_; ++i) {
        if (groups_[i].state == SubscriptionState::subscribed ||
            groups_[i].state == SubscriptionState::pending_ack) {
          (void)add_subscribe(builder, groups_[i].id, 0U);
        }
      }
      if (!builder.empty()) {
        send(builder, service_->sd_endpoint, false);
      }
    }
    phase_ = SdPhase::down;
    lose_service();
  }

  /** @brief Drain the SD port, then run timers. */
  void poll() noexcept {
    for (;;) {
      const auto received = sd_port_.try_receive(rx_buffer_);
      if (!received) {
        break;
      }
      handle_datagram(*received, std::span<const std::uint8_t>(rx_buffer_.data(), received->length));
    }
    tick();
  }

  /**
   * @brief Process one SD datagram (for integrators sharing one SD port between roles).
   * @param meta Datagram metadata.
   * @param datagram Datagram bytes.
   */
  void handle_datagram(const ReceivedDatagram& meta, std::span<const std::uint8_t> datagram) noexcept {
    codec::someip::MessageReader reader(datagram);
    while (!reader.at_end()) {
      codec::someip::Message message{};
      const auto status = reader.next(message);
      if (status == codec::someip::DecodeStatus::wrong_protocol_version) {
        ++counters_.malformed_dropped;  // RF-011: skip this message only (the reader moved past it)
        continue;
      }
      if (status != codec::someip::DecodeStatus::ok) {
        ++counters_.malformed_dropped;
        return;
      }
      codec::someip_sd::MessageView view{};
      if (codec::someip_sd::MessageView::parse(message, view) != codec::someip_sd::ParseStatus::ok) {
        ++counters_.malformed_dropped;
        continue;
      }
      handle_sd_message(meta, view);
    }
  }

  /** @brief Run find phases, delayed subscriptions, retries and TTL expiry. */
  void tick() noexcept {
    const std::uint64_t now = clock_.now_ms();
    if (service_ && now >= service_expiry_ms_) {
      ++counters_.offer_ttl_expired;
      lose_service();
    }
    for (std::size_t i = 0; i < eventgroup_count_; ++i) {
      Group& group = groups_[i];
      if (group.state == SubscriptionState::subscribed && now >= group.expiry_ms) {
        group.state = SubscriptionState::not_subscribed;
        ++counters_.subscriptions_expired;
      }
    }
    if (service_ && subscribe_due_ms_ && now >= *subscribe_due_ms_) {
      subscribe_due_ms_.reset();
      send_subscriptions(now, pending_stop_resubscribe_);
    }
    if (service_ && config_.subscribe_retry_max > 0U) {
      retry_subscriptions(now);
    }
    switch (phase_) {
      case SdPhase::down:
      case SdPhase::main:
        return;
      case SdPhase::initial_wait:
        if (now >= next_send_ms_) {
          send_find();
          if (config_.timing.repetitions_max > 0U) {
            phase_ = SdPhase::repetition;
            repetitions_sent_ = 0;
            next_send_ms_ = now + config_.timing.repetitions_base_delay_ms;
          } else {
            phase_ = SdPhase::main;
          }
        }
        return;
      case SdPhase::repetition:
        if (now >= next_send_ms_) {
          send_find();
          ++repetitions_sent_;
          if (repetitions_sent_ >= config_.timing.repetitions_max) {
            phase_ = SdPhase::main;
          } else {
            next_send_ms_ = now + (static_cast<std::uint64_t>(config_.timing.repetitions_base_delay_ms)
                                   << repetitions_sent_);
          }
        }
        return;
    }
  }

  /**
   * @brief Receive one event from the event port, applying the source and state filters.
   * @param buffer Caller buffer receiving the datagram. Pass the same buffer on every call: a
   * datagram may carry several SOME/IP messages, and the following calls return the remaining
   * ones before the next datagram is read into @p buffer. The buffer belongs to this client
   * until a call returns std::nullopt: it must not be shared with another client (or otherwise
   * written) before this client has drained its datagram. As a guard (RF-003) the client stores
   * an FNV-1a 64 fingerprint of the datagram bytes and length when it reads the datagram and
   * recomputes it before resuming; when the bytes changed, the unreturned remainder is dropped
   * and counted in events_rejected (the guard detects, but cannot undo, a foreign overwrite).
   * @return The next acceptable SOME/IP notification (payload references @p buffer), or
   * std::nullopt when nothing acceptable is pending. Datagrams from a source other than the
   * offered service endpoint are dropped whole; other rejected messages are counted one by one.
   * A message with an unexpected protocol version is skipped and counted (RF-011); a size error
   * drops the rest of the datagram.
   */
  [[nodiscard]] std::optional<codec::someip::Message> receive_event(std::span<std::uint8_t> buffer) noexcept {
    for (;;) {
      // SOME/IP over UDP may carry several messages in one datagram (vsomeip bundles events sent
      // together): return them one by one before reading the next datagram (IF-006).
      if (pending_offset_ < pending_length_ && pending_buffer_ == buffer.data() && pending_length_ <= buffer.size()) {
        if (pending_offset_ > 0U &&
            fingerprint(std::span<const std::uint8_t>(buffer.data(), pending_length_)) != pending_fingerprint_) {
          pending_length_ = 0;  // RF-003: the buffer was overwritten since the datagram was read
          ++counters_.events_rejected;
          continue;
        }
        codec::someip::Message message{};
        std::size_t consumed = 0;
        const auto status = codec::someip::decode_message(
            std::span<const std::uint8_t>(buffer.data() + pending_offset_, pending_length_ - pending_offset_), message,
            consumed);
        if (status == codec::someip::DecodeStatus::wrong_protocol_version && consumed > 0U) {
          pending_offset_ += consumed;  // RF-011: skip only this message ([PRS_SOMEIP_00140])
          ++counters_.events_rejected;
          continue;
        }
        if (status != codec::someip::DecodeStatus::ok || consumed == 0U) {
          pending_length_ = 0;  // the rest of a malformed datagram is dropped
          ++counters_.events_rejected;
          continue;
        }
        pending_offset_ += consumed;
        if (service_ && any_subscribed() && message.header.service_id == config_.service.service_id &&
            message.header.message_type == codec::someip::MessageType::notification &&
            message.header.interface_version == service_->major_version) {
          ++counters_.events_received;
          return message;
        }
        ++counters_.events_rejected;
        continue;
      }
      pending_length_ = 0;
      const auto received = event_port_.try_receive(buffer);
      if (!received) {
        return std::nullopt;
      }
      if (!service_ || received->source != service_->service_endpoint) {
        ++counters_.events_rejected;
        continue;
      }
      pending_buffer_ = buffer.data();
      pending_offset_ = 0;
      pending_length_ = received->length;
      pending_fingerprint_ = fingerprint(std::span<const std::uint8_t>(buffer.data(), pending_length_));
    }
  }

  /** @return Current phase. */
  [[nodiscard]] SdPhase phase() const noexcept { return phase_; }
  /** @return true while a matching offer is valid. */
  [[nodiscard]] bool available() const noexcept { return service_.has_value(); }
  /** @return The available service instance, if any. */
  [[nodiscard]] const std::optional<AvailableService>& service() const noexcept { return service_; }
  /** @return Counters. */
  [[nodiscard]] const SdClientCounters& counters() const noexcept { return counters_; }

  /** @return Subscription state of @p eventgroup (not_subscribed when not configured). */
  [[nodiscard]] SubscriptionState subscription(std::uint16_t eventgroup) const noexcept {
    for (std::size_t i = 0; i < eventgroup_count_; ++i) {
      if (groups_[i].id == eventgroup) {
        return groups_[i].state;
      }
    }
    return SubscriptionState::not_subscribed;
  }

 private:
  struct Group {
    std::uint16_t id = 0;
    SubscriptionState state = SubscriptionState::not_subscribed;
    std::uint64_t expiry_ms = 0;
    std::uint64_t last_sent_ms = 0;
    std::uint8_t retries = 0;
  };

  using Builder = codec::someip_sd::MessageBuilder<16, 4>;

  /** @return FNV-1a 64 over @p bytes followed by their length (8 bytes, little endian). */
  [[nodiscard]] static std::uint64_t fingerprint(std::span<const std::uint8_t> bytes) noexcept {
    constexpr std::uint64_t kPrime = 0x00000100000001B3ULL;
    std::uint64_t hash = 0xCBF29CE484222325ULL;
    for (const std::uint8_t byte : bytes) {
      hash = (hash ^ byte) * kPrime;
    }
    const auto length = static_cast<std::uint64_t>(bytes.size());
    for (unsigned shift = 0; shift < 64U; shift += 8U) {
      hash = (hash ^ ((length >> shift) & 0xFFU)) * kPrime;
    }
    return hash;
  }

  [[nodiscard]] bool any_subscribed() const noexcept {
    for (std::size_t i = 0; i < eventgroup_count_; ++i) {
      if (groups_[i].state == SubscriptionState::subscribed) {
        return true;
      }
    }
    return false;
  }

  void lose_service() noexcept {
    service_.reset();
    subscribe_due_ms_.reset();
    for (std::size_t i = 0; i < eventgroup_count_; ++i) {
      groups_[i].state = SubscriptionState::not_subscribed;
      groups_[i].retries = 0;
    }
  }

  void send(const Builder& builder, const Ipv4Endpoint& destination, bool multicast) noexcept {
    const SdSessionStamp stamp =
        multicast ? tx_sessions().take_multicast() : tx_sessions().take_unicast(destination);
    const auto flags = static_cast<std::uint8_t>(
        codec::someip_sd::kFlagUnicast | (stamp.reboot ? codec::someip_sd::kFlagReboot : 0U));
    const auto length = builder.serialize(stamp.session_id, flags, tx_buffer_);
    if (!length || !sd_port_.send_to(destination,
                                     std::span<const std::uint8_t>(tx_buffer_.data(), *length))) {
      ++counters_.send_failures;
    }
  }

  void send_find() noexcept {
    if (service_) {
      return;  // [PRS_SOMEIPSD_00350]
    }
    Builder builder;
    const auto& s = config_.service;
    if (builder.add_entry(codec::someip_sd::make_find_service(s.service_id, s.instance_id,
                                                              s.major_version, s.minor_version,
                                                              config_.find_ttl_s))) {
      send(builder, config_.sd_multicast, true);
      ++counters_.finds_sent;
    }
  }

  bool add_subscribe(Builder& builder, std::uint16_t eventgroup, std::uint32_t ttl) noexcept {
    const auto entry = codec::someip_sd::make_subscribe(
        config_.service.service_id, service_->instance_id, service_->major_version, eventgroup, ttl);
    const codec::someip_sd::Ipv4Option endpoint{config_.event_endpoint.address,
                                                codec::someip_sd::L4Protocol::udp,
                                                config_.event_endpoint.port};
    return builder.add_entry_with_option(entry, codec::someip_sd::OptionType::ipv4_endpoint,
                                         endpoint);
  }

  void send_subscriptions(std::uint64_t now, bool stop_unacknowledged) noexcept {
    Builder builder;
    for (std::size_t i = 0; i < eventgroup_count_; ++i) {
      Group& group = groups_[i];
      if (stop_unacknowledged && group.state == SubscriptionState::pending_ack) {
        (void)add_subscribe(builder, group.id, 0U);  // [PRS_SOMEIPSD_00463]
      }
      if (add_subscribe(builder, group.id, config_.subscribe_ttl_s)) {
        ++counters_.subscribes_sent;
        if (group.state != SubscriptionState::subscribed) {
          group.state = SubscriptionState::pending_ack;
        }
        group.last_sent_ms = now;
        group.retries = 0;
      }
    }
    if (!builder.empty()) {
      send(builder, service_->sd_endpoint, false);
    }
  }

  void retry_subscriptions(std::uint64_t now) noexcept {
    Builder builder;
    for (std::size_t i = 0; i < eventgroup_count_; ++i) {
      Group& group = groups_[i];
      if (group.state == SubscriptionState::pending_ack && group.retries < config_.subscribe_retry_max &&
          now >= group.last_sent_ms + config_.subscribe_retry_delay_ms) {
        if (add_subscribe(builder, group.id, config_.subscribe_ttl_s)) {
          ++group.retries;
          group.last_sent_ms = now;
          ++counters_.subscribes_sent;
        }
      }
    }
    if (!builder.empty()) {
      send(builder, service_->sd_endpoint, false);
    }
  }

  void handle_offer(const ReceivedDatagram& meta, const codec::someip_sd::MessageView& view,
                    const codec::someip_sd::Entry& entry, std::uint64_t now) noexcept {
    const bool is_current = service_ && entry.service_id == config_.service.service_id &&
                            entry.instance_id == service_->instance_id &&
                            entry.major_version == service_->major_version;
    if (entry.ttl == 0U) {  // StopOffer
      if (is_current) {
        ++counters_.stop_offers_received;
        lose_service();
        phase_ = SdPhase::main;  // [PRS_SOMEIPSD_00430]: no finds, wait for offers
      }
      return;
    }
    if (service_ ? !is_current : !offer_matches(entry, config_.service)) {
      return;
    }
    const EntryOptions options = evaluate_entry_options(view, entry);
    if (!options.references_valid || !options.udp_endpoint) {
      ++counters_.offers_ignored;
      return;
    }
    ++counters_.offers_received;
    service_ = AvailableService{entry.instance_id, entry.major_version, entry.minor_version,
                                meta.source, *options.udp_endpoint};
    service_expiry_ms_ = ttl_deadline(now, entry.ttl);
    if (phase_ == SdPhase::initial_wait || phase_ == SdPhase::repetition) {
      phase_ = SdPhase::main;  // [PRS_SOMEIPSD_00408]
    }
    const bool stop_unacknowledged = meta.via_multicast;  // [PRS_SOMEIPSD_00577]
    const std::uint32_t delay =
        meta.via_multicast ? random_.between(config_.timing.request_response_delay_min_ms,
                                             config_.timing.request_response_delay_max_ms)
                           : 0U;
    if (delay == 0U) {
      subscribe_due_ms_.reset();
      send_subscriptions(now, stop_unacknowledged);
    } else if (!subscribe_due_ms_) {
      subscribe_due_ms_ = now + delay;
      pending_stop_resubscribe_ = stop_unacknowledged;
    }
  }

  void handle_ack(const codec::someip_sd::MessageView& view, const codec::someip_sd::Entry& entry,
                  std::uint64_t now) noexcept {
    if (!service_ || entry.service_id != config_.service.service_id ||
        entry.instance_id != service_->instance_id ||
        entry.major_version != service_->major_version) {
      return;
    }
    for (std::size_t i = 0; i < eventgroup_count_; ++i) {
      Group& group = groups_[i];
      if (group.id != entry.eventgroup_id) {
        continue;
      }
      if (entry.ttl == 0U) {
        ++counters_.nacks_received;
        group.state = SubscriptionState::nacked;
        return;
      }
      ++counters_.acks_received;
      if (!evaluate_entry_options(view, entry).references_valid) {
        return;  // [PRS_SOMEIPSD_00235]: processed, not successful
      }
      group.state = SubscriptionState::subscribed;
      group.expiry_ms = ttl_deadline(now, entry.ttl);
      group.retries = 0;
      return;
    }
  }

  void handle_sd_message(const ReceivedDatagram& meta,
                         const codec::someip_sd::MessageView& view) noexcept {
    namespace sd = codec::someip_sd;
    const std::uint64_t now = clock_.now_ms();
    if (rx_sessions_.observe(meta.source, meta.via_multicast, view.header().session_id,
                             view.reboot())) {
      ++counters_.reboots_detected;
      if (service_ && service_->sd_endpoint.address == meta.source.address) {
        lose_service();  // handled as StopOffer ([PRS_SOMEIPSD_00449])
      }
    }
    for (std::size_t i = 0; i < view.entry_count(); ++i) {
      const sd::Entry entry = view.entry(i);
      if (entry.is(sd::EntryType::offer_service)) {
        handle_offer(meta, view, entry, now);
      } else if (entry.is(sd::EntryType::subscribe_eventgroup_ack)) {
        if (meta.via_multicast) {
          ++counters_.multicast_only_ignored;
          continue;
        }
        handle_ack(view, entry, now);
      }
    }
  }

  SdClientConfig config_;
  DatagramPort& sd_port_;
  DatagramPort& event_port_;
  const Clock& clock_;
  DelayRandom random_;
  SdPhase phase_ = SdPhase::down;
  std::uint64_t next_send_ms_ = 0;
  std::uint8_t repetitions_sent_ = 0;
  std::optional<AvailableService> service_{};
  std::uint64_t service_expiry_ms_ = 0;
  std::optional<std::uint64_t> subscribe_due_ms_{};
  bool pending_stop_resubscribe_ = false;
  std::array<Group, MaxEventgroups> groups_{};
  std::size_t eventgroup_count_ = 0;
  /** @return The shared node-level table when configured, otherwise this entity's own. */
  SdTxSessionTable<MaxPeers>& tx_sessions() noexcept {
    return shared_tx_sessions_ != nullptr ? *shared_tx_sessions_ : tx_sessions_;
  }

  SdTxSessionTable<MaxPeers> tx_sessions_{};
  SdTxSessionTable<MaxPeers>* shared_tx_sessions_ = nullptr;
  SdRxSessionTable<MaxPeers> rx_sessions_{};
  SdClientCounters counters_{};
  // Unreturned messages of the last datagram (IF-006); valid only for the same caller buffer.
  const std::uint8_t* pending_buffer_ = nullptr;
  std::size_t pending_offset_ = 0;
  std::size_t pending_length_ = 0;
  std::uint64_t pending_fingerprint_ = 0;  ///< RF-003: datagram fingerprint at read time.
  std::array<std::uint8_t, kSdBufferBytes> rx_buffer_{};
  std::array<std::uint8_t, kSdBufferBytes> tx_buffer_{};
};

}  // namespace xverse::xcom_vehicle::stack

#endif  // XVERSE_XCOM_VEHICLE_STACK_SOMEIP_SD_CLIENT_HPP
