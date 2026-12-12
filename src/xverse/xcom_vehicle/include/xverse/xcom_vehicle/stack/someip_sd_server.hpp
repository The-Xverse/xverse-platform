/**
 * @file someip_sd_server.hpp
 * @ingroup xcom_vehicle_stack
 * @brief SOME/IP-SD server for one provided service instance, with unicast UDP event delivery.
 * @details Reference: AUTOSAR FO R24-11 PRS SOME/IP-SD, sections 5.1.3, 5.1.4 and 5.1.6.
 *  - Phases: Initial Wait (random INITIAL_DELAY), Repetition (REPETITIONS_BASE_DELAY doubled
 *    after each offer, up to REPETITIONS_MAX offers), Main (cyclic offers every
 *    CYCLIC_OFFER_DELAY) ([PRS_SOMEIPSD_00395] .. [PRS_SOMEIPSD_00413]).
 *  - Offers carry one IPv4 Endpoint option (UDP) for the service endpoint, which is also the
 *    source of events ([PRS_SOMEIPSD_00357], [PRS_SOMEIPSD_00380]).
 *  - FindService: ignored in Initial Wait ([PRS_SOMEIPSD_00839]) and when the Unicast flag is 0
 *    ([PRS_SOMEIPSD_00843]); answered with a unicast offer ([PRS_SOMEIPSD_00422]), delayed by
 *    REQUEST_RESPONSE_DELAY when the find arrived via multicast ([PRS_SOMEIPSD_00417],
 *    [PRS_SOMEIPSD_00419]). The optional multicast-answer optimisation ([PRS_SOMEIPSD_00423]) is
 *    not implemented.
 *  - SubscribeEventgroup entries are accepted only via unicast ([PRS_SOMEIPSD_00472]); unknown
 *    service/instance/major/eventgroup, invalid options, a missing UDP endpoint, or a full
 *    subscriber table produce a Nack ([PRS_SOMEIPSD_00126]..[PRS_SOMEIPSD_00129],
 *    [PRS_SOMEIPSD_00234], [PRS_SOMEIPSD_00810], [PRS_SOMEIPSD_00132]); otherwise an Ack with the
 *    same fields and TTL ([PRS_SOMEIPSD_00391]). StopSubscribe (TTL 0) removes the subscription
 *    ([PRS_SOMEIPSD_00389]). Answers of one received message are packed into one reply
 *    ([PRS_SOMEIPSD_00800]). Subscriptions expire after their TTL.
 *  - Multi-entity nodes (constructed with a shared session table, IF-001): Subscribe and
 *    StopSubscribe entries that do not match this entity's (service, instance, major version)
 *    are left to the sibling entity that provides them (IF-003, RF-002: also another instance of
 *    the same service on the same node). Declared deviation: a subscription to a service
 *    instance or major version no entity of the node provides is not answered with a Nack.
 *  - A message with an unexpected SOME/IP protocol version is skipped and counted
 *    (malformed_dropped); the following messages of the same datagram are still processed
 *    ([PRS_SOMEIP_00140], RF-011). Size errors still discard the rest of the datagram.
 *  - stop() sends StopOffer when in Repetition/Main and deletes all subscriptions
 *    ([PRS_SOMEIPSD_00427], [PRS_SOMEIPSD_00428]).
 *  - Session/reboot handling per sd_session.hpp. Implementation choice: when a client reboot is
 *    detected, that client's subscriptions are removed before its entries are processed.
 *  - Multicast event delivery (MULTICAST_THRESHOLD), TCP and IPv6 are not supported.
 * @tparam MaxSubscribers Subscriber table capacity.
 * @tparam MaxPeers Session relation capacity.
 * @tparam MaxPendingAnswers Delayed FindService answer capacity.
 * @ownership References caller-owned ports, clock and eventgroup table.
 * @lifetime Ports, clock and the eventgroup span must outlive the server.
 * @thread_safety Not thread-safe; call all members from one thread.
 * @failure Failures are counted in SdServerCounters; nothing throws or allocates.
 */

#ifndef XVERSE_XCOM_VEHICLE_STACK_SOMEIP_SD_SERVER_HPP
#define XVERSE_XCOM_VEHICLE_STACK_SOMEIP_SD_SERVER_HPP

#include "xverse/xcom_vehicle/codec/someip.hpp"
#include "xverse/xcom_vehicle/codec/someip_sd.hpp"
#include "xverse/xcom_vehicle/stack/io_port.hpp"
#include "xverse/xcom_vehicle/stack/sd_common.hpp"
#include "xverse/xcom_vehicle/stack/sd_session.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <span>

namespace xverse::xcom_vehicle::stack {

/** @brief Server configuration. */
struct SdServerConfig {
  ServiceIdentity service{};                         ///< Provided service instance.
  std::uint32_t offer_ttl_s = 3;                     ///< Offer TTL (>= cyclic delay in seconds).
  Ipv4Endpoint service_endpoint{};                   ///< Local UDP endpoint of the service.
  std::span<const std::uint16_t> eventgroups{};      ///< Provided eventgroup IDs.
  SdTiming timing{};                                 ///< SD timing.
  Ipv4Endpoint sd_multicast = kDefaultSdMulticast;   ///< SD multicast group and port.
  std::uint32_t random_seed = 1;                     ///< Seed for INITIAL/REQUEST_RESPONSE delay.
};

/** @brief Observable server counters. */
struct SdServerCounters {
  std::uint32_t offers_sent = 0;            ///< Multicast and unicast offer messages.
  std::uint32_t stop_offers_sent = 0;       ///< StopOffer messages.
  std::uint32_t finds_answered = 0;         ///< FindService entries answered.
  std::uint32_t finds_ignored = 0;          ///< Matching finds ignored (phase or flag).
  std::uint32_t subscribes_acked = 0;       ///< Ack entries sent.
  std::uint32_t subscribes_nacked = 0;      ///< Nack entries sent.
  std::uint32_t stop_subscribes = 0;        ///< StopSubscribe entries processed.
  std::uint32_t subscriptions_expired = 0;  ///< Subscriptions removed by TTL.
  std::uint32_t multicast_only_ignored = 0; ///< Unicast-only entries received via multicast.
  std::uint32_t malformed_dropped = 0;      ///< Datagrams/messages failing SOME/IP or SD checks.
  std::uint32_t reboots_detected = 0;       ///< Client reboots detected.
  std::uint32_t events_sent = 0;            ///< Event datagrams sent.
  std::uint32_t send_failures = 0;          ///< Port send failures.
};

/** @brief SOME/IP-SD server state machine. */
template <std::size_t MaxSubscribers, std::size_t MaxPeers = 8, std::size_t MaxPendingAnswers = 4>
class SdServer final {
 public:
  /**
   * @brief Create a stopped server.
   * @param config Configuration (copied; the eventgroup span is referenced).
   * @param sd_port Port bound to SD_PORT and joined to the SD multicast group.
   * @param event_port Port bound to config.service_endpoint (source of events).
   * @param clock Monotonic clock.
   */
  SdServer(const SdServerConfig& config, DatagramPort& sd_port, DatagramPort& event_port,
           const Clock& clock) noexcept
      : config_(config), sd_port_(sd_port), event_port_(event_port), clock_(clock),
        random_(config.random_seed) {}

  /**
   * @brief Create a stopped entity that shares the node-level SD transmit session table.
   * @details Every SD entity of one node sending from the same SD endpoint must use one shared
   *          table, so that peers see one monotonic session sequence per sender (IF-001).
   * @param shared_tx_sessions Node-level table; must outlive this object.
   */
  SdServer(const SdServerConfig& config, DatagramPort& sd_port, DatagramPort& event_port,
           const Clock& clock, SdTxSessionTable<MaxPeers>& shared_tx_sessions) noexcept
      : SdServer(config, sd_port, event_port, clock) {
    shared_tx_sessions_ = &shared_tx_sessions;
  }

  /** @brief Service available and link up: enter Initial Wait ([PRS_SOMEIPSD_00133]). */
  void start() noexcept {
    phase_ = SdPhase::initial_wait;
    next_send_ms_ = clock_.now_ms() + random_.between(config_.timing.initial_delay_min_ms,
                                                      config_.timing.initial_delay_max_ms);
    repetitions_sent_ = 0;
  }

  /** @brief Stop offering: StopOffer when announced, then delete subscriptions. */
  void stop() noexcept {
    if (phase_ == SdPhase::repetition || phase_ == SdPhase::main) {
      send_offer_multicast(0U);
      ++counters_.stop_offers_sent;
    }
    phase_ = SdPhase::down;
    for (auto& subscriber : subscribers_) {
      subscriber.used = false;
    }
    for (auto& pending : pending_) {
      pending.used = false;
    }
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

  /** @brief Run phase timers, delayed answers and subscription expiry. */
  void tick() noexcept {
    const std::uint64_t now = clock_.now_ms();
    expire_subscriptions(now);
    send_due_answers(now);
    switch (phase_) {
      case SdPhase::down:
        return;
      case SdPhase::initial_wait:
        if (now >= next_send_ms_) {
          send_offer_multicast(config_.offer_ttl_s);
          if (config_.timing.repetitions_max > 0U) {
            phase_ = SdPhase::repetition;
            repetitions_sent_ = 0;
            next_send_ms_ = now + config_.timing.repetitions_base_delay_ms;
          } else {
            enter_main(now);
          }
        }
        return;
      case SdPhase::repetition:
        if (now >= next_send_ms_) {
          send_offer_multicast(config_.offer_ttl_s);
          ++repetitions_sent_;
          if (repetitions_sent_ >= config_.timing.repetitions_max) {
            enter_main(now);
          } else {
            next_send_ms_ = now + (static_cast<std::uint64_t>(config_.timing.repetitions_base_delay_ms)
                                   << repetitions_sent_);
          }
        }
        return;
      case SdPhase::main:
        if (config_.timing.cyclic_offer_delay_ms > 0U && now >= next_send_ms_) {
          send_offer_multicast(config_.offer_ttl_s);
          next_send_ms_ = now + config_.timing.cyclic_offer_delay_ms;
        }
        return;
    }
  }

  /**
   * @brief Send an event (NOTIFICATION) to every subscriber of @p eventgroup.
   * @param event_id Event ID (Method ID field, usually with bit 15 set).
   * @param eventgroup Eventgroup ID the event belongs to.
   * @param payload Event payload (already E2E/SecOC protected if configured).
   * @return Number of subscribers the event was sent to.
   */
  std::size_t send_event(std::uint16_t event_id, std::uint16_t eventgroup,
                         std::span<const std::uint8_t> payload) noexcept {
    if (phase_ == SdPhase::down) {
      return 0U;
    }
    expire_subscriptions(clock_.now_ms());
    codec::someip::Header header{};
    header.service_id = config_.service.service_id;
    header.method_id = event_id;
    header.client_id = 0U;
    event_session_ = codec::someip::next_session_id(event_session_);
    header.session_id = event_session_;
    header.interface_version = config_.service.major_version;
    header.message_type = codec::someip::MessageType::notification;
    header.return_code = codec::someip::ReturnCode::ok;
    const auto length = codec::someip::encode_message(header, payload, tx_buffer_);
    if (!length) {
      ++counters_.send_failures;
      return 0U;
    }
    std::size_t sent = 0;
    for (std::size_t i = 0; i < MaxSubscribers; ++i) {
      const Subscriber& subscriber = subscribers_[i];
      if (!subscriber.used || subscriber.eventgroup != eventgroup) {
        continue;
      }
      // [PRS_SOMEIPSD_00570]: no duplicate delivery to the same endpoint (counter variants).
      bool duplicate = false;
      for (std::size_t j = 0; j < i; ++j) {
        if (subscribers_[j].used && subscribers_[j].eventgroup == eventgroup &&
            subscribers_[j].endpoint == subscriber.endpoint) {
          duplicate = true;
        }
      }
      if (duplicate) {
        continue;
      }
      if (event_port_.send_to(subscriber.endpoint,
                              std::span<const std::uint8_t>(tx_buffer_.data(), *length))) {
        ++sent;
        ++counters_.events_sent;
      } else {
        ++counters_.send_failures;
      }
    }
    return sent;
  }

  /** @return Current phase. */
  [[nodiscard]] SdPhase phase() const noexcept { return phase_; }
  /** @return Counters. */
  [[nodiscard]] const SdServerCounters& counters() const noexcept { return counters_; }

  /** @return Number of active subscriptions to @p eventgroup. */
  [[nodiscard]] std::size_t subscriber_count(std::uint16_t eventgroup) const noexcept {
    std::size_t count = 0;
    for (const auto& subscriber : subscribers_) {
      if (subscriber.used && subscriber.eventgroup == eventgroup) {
        ++count;
      }
    }
    return count;
  }

 private:
  struct Subscriber {
    bool used = false;
    std::uint16_t eventgroup = 0;
    std::uint8_t counter = 0;
    Ipv4Endpoint endpoint{};
    Ipv4Endpoint sd_peer{};
    std::uint64_t expiry_ms = 0;
  };

  struct PendingAnswer {
    bool used = false;
    Ipv4Endpoint peer{};
    std::uint64_t due_ms = 0;
  };

  using Builder = codec::someip_sd::MessageBuilder<16, 4>;

  void enter_main(std::uint64_t now) noexcept {
    phase_ = SdPhase::main;
    next_send_ms_ = now + config_.timing.cyclic_offer_delay_ms;  // [PRS_SOMEIPSD_00411]
  }

  [[nodiscard]] bool service_offered() const noexcept {
    return phase_ == SdPhase::repetition || phase_ == SdPhase::main;
  }

  [[nodiscard]] bool eventgroup_known(std::uint16_t eventgroup) const noexcept {
    for (const std::uint16_t provided : config_.eventgroups) {
      if (provided == eventgroup) {
        return true;
      }
    }
    return false;
  }

  bool add_offer_entry(Builder& builder, std::uint32_t ttl) noexcept {
    const auto entry = codec::someip_sd::make_offer_service(
        config_.service.service_id, config_.service.instance_id, config_.service.major_version,
        config_.service.minor_version, ttl);
    const codec::someip_sd::Ipv4Option endpoint{config_.service_endpoint.address,
                                                codec::someip_sd::L4Protocol::udp,
                                                config_.service_endpoint.port};
    return builder.add_entry_with_option(entry, codec::someip_sd::OptionType::ipv4_endpoint,
                                         endpoint);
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

  void send_offer_multicast(std::uint32_t ttl) noexcept {
    Builder builder;
    if (add_offer_entry(builder, ttl)) {
      send(builder, config_.sd_multicast, true);
      if (ttl != 0U) {
        ++counters_.offers_sent;
      }
    }
  }

  void send_due_answers(std::uint64_t now) noexcept {
    for (auto& pending : pending_) {
      if (pending.used && now >= pending.due_ms) {
        pending.used = false;
        if (service_offered()) {
          Builder builder;
          if (add_offer_entry(builder, config_.offer_ttl_s)) {
            send(builder, pending.peer, false);
            ++counters_.offers_sent;
          }
        }
      }
    }
  }

  void schedule_answer(const Ipv4Endpoint& peer, std::uint64_t due) noexcept {
    for (auto& pending : pending_) {
      if (pending.used && pending.peer == peer) {
        return;  // already scheduled for this peer
      }
    }
    for (auto& pending : pending_) {
      if (!pending.used) {
        pending = PendingAnswer{true, peer, due};
        return;
      }
    }
    ++counters_.finds_ignored;  // capacity exhausted
  }

  void expire_subscriptions(std::uint64_t now) noexcept {
    for (auto& subscriber : subscribers_) {
      if (subscriber.used && now >= subscriber.expiry_ms) {
        subscriber.used = false;
        ++counters_.subscriptions_expired;
      }
    }
  }

  Subscriber* find_subscriber(std::uint16_t eventgroup, std::uint8_t counter,
                              const Ipv4Endpoint& endpoint) noexcept {
    for (auto& subscriber : subscribers_) {
      if (subscriber.used && subscriber.eventgroup == eventgroup && subscriber.counter == counter &&
          subscriber.endpoint == endpoint) {
        return &subscriber;
      }
    }
    return nullptr;
  }

  void handle_sd_message(const ReceivedDatagram& meta,
                         const codec::someip_sd::MessageView& view) noexcept {
    namespace sd = codec::someip_sd;
    const std::uint64_t now = clock_.now_ms();
    if (rx_sessions_.observe(meta.source, meta.via_multicast, view.header().session_id,
                             view.reboot())) {
      ++counters_.reboots_detected;
      for (auto& subscriber : subscribers_) {
        if (subscriber.used && subscriber.sd_peer.address == meta.source.address) {
          subscriber.used = false;
        }
      }
    }
    Builder reply;
    bool answer_find_now = false;
    for (std::size_t i = 0; i < view.entry_count(); ++i) {
      const sd::Entry entry = view.entry(i);
      if (entry.is(sd::EntryType::find_service)) {
        if (!find_matches(entry, config_.service)) {
          continue;
        }
        if (!service_offered() || !view.unicast()) {
          ++counters_.finds_ignored;  // [PRS_SOMEIPSD_00839], [PRS_SOMEIPSD_00843]
          continue;
        }
        ++counters_.finds_answered;
        if (meta.via_multicast) {
          schedule_answer(meta.source,
                          now + random_.between(config_.timing.request_response_delay_min_ms,
                                                config_.timing.request_response_delay_max_ms));
        } else {
          answer_find_now = true;
        }
      } else if (entry.is(sd::EntryType::subscribe_eventgroup)) {
        if (meta.via_multicast) {
          ++counters_.multicast_only_ignored;  // [PRS_SOMEIPSD_00472]
          continue;
        }
        handle_subscribe(meta, view, entry, now, reply);
      }
      // Offer, Ack/Nack and unknown entry types are not processed by a server
      // ([PRS_SOMEIPSD_00841] for unknown types).
    }
    if (answer_find_now && service_offered()) {
      if (add_offer_entry(reply, config_.offer_ttl_s)) {
        ++counters_.offers_sent;
      }
    }
    if (!reply.empty()) {
      send(reply, meta.source, false);
    }
  }

  void handle_subscribe(const ReceivedDatagram& meta, const codec::someip_sd::MessageView& view,
                        const codec::someip_sd::Entry& entry, std::uint64_t now,
                        Builder& reply) noexcept {
    namespace sd = codec::someip_sd;
    const bool ours = entry.service_id == config_.service.service_id &&
                      entry.instance_id == config_.service.instance_id &&
                      entry.major_version == config_.service.major_version;  // IF-002
    if (shared_tx_sessions_ != nullptr && !ours) {
      return;  // IF-003, RF-002: a sibling entity of this node owns (and answers) this entry
    }
    const EntryOptions options = evaluate_entry_options(view, entry);
    if (entry.ttl == 0U) {  // StopSubscribe
      ++counters_.stop_subscribes;
      for (auto& subscriber : subscribers_) {
        if (ours && subscriber.used && subscriber.eventgroup == entry.eventgroup_id &&
            subscriber.counter == entry.counter &&
            (options.udp_endpoint ? subscriber.endpoint == *options.udp_endpoint
                                  : subscriber.sd_peer.address == meta.source.address)) {
          subscriber.used = false;
        }
      }
      return;
    }
    const bool known = service_offered() && ours && eventgroup_known(entry.eventgroup_id);
    bool accept = known && options.references_valid && options.udp_endpoint.has_value();
    if (accept) {
      Subscriber* subscriber = find_subscriber(entry.eventgroup_id, entry.counter, *options.udp_endpoint);
      if (subscriber == nullptr) {
        for (auto& candidate : subscribers_) {
          if (!candidate.used) {
            subscriber = &candidate;
            break;
          }
        }
      }
      if (subscriber == nullptr) {
        accept = false;  // [PRS_SOMEIPSD_00132] resources exhausted
      } else {
        subscriber->used = true;
        subscriber->eventgroup = entry.eventgroup_id;
        subscriber->counter = entry.counter;
        subscriber->endpoint = *options.udp_endpoint;
        subscriber->sd_peer = meta.source;
        subscriber->expiry_ms = ttl_deadline(now, entry.ttl);
      }
    }
    if (reply.add_entry(sd::make_subscribe_answer(entry, accept))) {
      if (accept) {
        ++counters_.subscribes_acked;
      } else {
        ++counters_.subscribes_nacked;
      }
    }
  }

  SdServerConfig config_;
  DatagramPort& sd_port_;
  DatagramPort& event_port_;
  const Clock& clock_;
  DelayRandom random_;
  SdPhase phase_ = SdPhase::down;
  std::uint64_t next_send_ms_ = 0;
  std::uint8_t repetitions_sent_ = 0;
  std::uint16_t event_session_ = 0;
  /** @return The shared node-level table when configured, otherwise this entity's own. */
  SdTxSessionTable<MaxPeers>& tx_sessions() noexcept {
    return shared_tx_sessions_ != nullptr ? *shared_tx_sessions_ : tx_sessions_;
  }

  SdTxSessionTable<MaxPeers> tx_sessions_{};
  SdTxSessionTable<MaxPeers>* shared_tx_sessions_ = nullptr;
  SdRxSessionTable<MaxPeers> rx_sessions_{};
  std::array<Subscriber, MaxSubscribers> subscribers_{};
  std::array<PendingAnswer, MaxPendingAnswers> pending_{};
  SdServerCounters counters_{};
  std::array<std::uint8_t, kSdBufferBytes> rx_buffer_{};
  std::array<std::uint8_t, kSdBufferBytes> tx_buffer_{};
};

}  // namespace xverse::xcom_vehicle::stack

#endif  // XVERSE_XCOM_VEHICLE_STACK_SOMEIP_SD_SERVER_HPP
