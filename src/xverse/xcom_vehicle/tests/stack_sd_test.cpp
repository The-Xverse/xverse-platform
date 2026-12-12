// T010: SOME/IP-SD server and client state machines over an in-memory network (FR-006).
#include "check.hpp"
#include "fake_network.hpp"

#include "xverse/xcom_vehicle/codec/someip.hpp"
#include "xverse/xcom_vehicle/codec/someip_sd.hpp"
#include "xverse/xcom_vehicle/stack/sd_session.hpp"
#include "xverse/xcom_vehicle/stack/someip_sd_client.hpp"
#include "xverse/xcom_vehicle/stack/someip_sd_server.hpp"

#include <array>
#include <cstdint>

namespace {

namespace someip = xverse::xcom_vehicle::codec::someip;
namespace sd = xverse::xcom_vehicle::codec::someip_sd;
namespace stack = xverse::xcom_vehicle::stack;
using stack::Ipv4Endpoint;
using stack::SdPhase;
using stack::SubscriptionState;
using xcv_test::FakeClock;
using xcv_test::FakeDatagram;
using xcv_test::FakeNetwork;
using xcv_test::FakePort;

constexpr Ipv4Endpoint kGroup{{224, 224, 224, 245}, 30490};
constexpr Ipv4Endpoint kServerSd{{10, 0, 0, 1}, 30490};
constexpr Ipv4Endpoint kServerSvc{{10, 0, 0, 1}, 30501};
constexpr Ipv4Endpoint kClientSd{{10, 0, 0, 2}, 30490};
constexpr Ipv4Endpoint kClientEv{{10, 0, 0, 2}, 40000};
constexpr Ipv4Endpoint kClient2Sd{{10, 0, 0, 3}, 30490};
constexpr Ipv4Endpoint kClient2Ev{{10, 0, 0, 3}, 40000};
constexpr Ipv4Endpoint kIntruder{{10, 0, 0, 9}, 30501};

constexpr std::array<std::uint16_t, 1> kGroups = {0x0001};
constexpr std::array<std::uint16_t, 2> kGroupsWithUnknown = {0x0001, 0x0063};

using Server = stack::SdServer<4>;
using SmallServer = stack::SdServer<1>;
using Client = stack::SdClient<2>;

stack::SdServerConfig server_config(std::uint32_t initial_delay = 10) {
  stack::SdServerConfig config{};
  config.service = {0x1234, 0x0001, 1, 0};
  config.offer_ttl_s = 3;
  config.service_endpoint = kServerSvc;
  config.eventgroups = kGroups;
  config.timing = {initial_delay, initial_delay, 100, 2, 1000, 0, 0};
  config.sd_multicast = kGroup;
  return config;
}

stack::SdClientConfig client_config(std::span<const std::uint16_t> groups, Ipv4Endpoint event,
                                    std::uint32_t initial_delay = 50) {
  stack::SdClientConfig config{};
  config.service = {0x1234, sd::kAnyInstance, 1, sd::kAnyMinor};
  config.eventgroups = groups;
  config.subscribe_ttl_s = 3;
  config.event_endpoint = event;
  config.timing = {initial_delay, initial_delay, 100, 2, 1000, 0, 0};
  config.sd_multicast = kGroup;
  return config;
}

template <typename... Nodes>
void run(FakeClock& clock, std::uint64_t until_ms, Nodes&... nodes) {
  while (clock.now_ms() < until_ms) {
    clock.advance(10);
    (nodes.poll(), ...);
  }
}

bool parse_sd(const FakeDatagram& datagram, sd::MessageView& view) {
  someip::Message message{};
  std::size_t consumed = 0;
  return someip::decode_message(datagram.bytes(), message, consumed) == someip::DecodeStatus::ok &&
         sd::MessageView::parse(message, view) == sd::ParseStatus::ok;
}

void offer_subscribe_events_and_ttl_expiry() {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  FakePort intruder(net, kIntruder);
  Server server(server_config(), server_sd, server_ev, clock);
  Client client(client_config(kGroups, kClientEv), client_sd, client_ev, clock);
  server.start();
  client.start();
  run(clock, 400, server, client);

  XCV_CHECK(client.available());
  XCV_CHECK(client.subscription(1) == SubscriptionState::subscribed);
  XCV_CHECK_EQ(server.subscriber_count(1), 1U);
  XCV_CHECK_EQ(client.counters().finds_sent, 0U);  // offer arrived before the client's find
  XCV_CHECK(server.phase() == SdPhase::main);
  XCV_CHECK(client.service().has_value() && client.service()->service_endpoint == kServerSvc &&
            client.service()->instance_id == 1U);

  // Initial wait 10 ms, repetitions at +100 and +200 ms (REPETITIONS_MAX 2), then main.
  run(clock, 1400, server, client);
  std::array<std::uint64_t, 4> offer_times{};
  std::size_t offers = 0;
  for (std::size_t i = 0; i < net.log_count() && offers < offer_times.size(); ++i) {
    const auto& datagram = net.log(i);
    if (datagram.source == kServerSd && datagram.destination == kGroup) {
      sd::MessageView view{};
      XCV_CHECK(parse_sd(datagram, view));
      XCV_CHECK(view.reboot() && view.unicast());
      XCV_CHECK_EQ(view.header().session_id, offers + 1U);
      XCV_CHECK(view.entry_count() == 1U && view.entry(0).is(sd::EntryType::offer_service) &&
                view.entry(0).ttl == 3U);
      offer_times[offers++] = datagram.time_ms;
    }
  }
  XCV_CHECK_EQ(offers, 4U);
  XCV_CHECK_EQ(offer_times[0], 10U);
  XCV_CHECK_EQ(offer_times[1], 110U);
  XCV_CHECK_EQ(offer_times[2], 310U);
  XCV_CHECK_EQ(offer_times[3], 1310U);

  // Events to the subscriber via unicast from the offered endpoint.
  const std::array<std::uint8_t, 3> payload = {1, 2, 3};
  XCV_CHECK_EQ(server.send_event(0x8001, 1, payload), 1U);
  XCV_CHECK_EQ(server.send_event(0x8002, 2, payload), 0U);  // eventgroup without subscribers
  std::array<std::uint8_t, 256> buffer{};
  const auto event = client.receive_event(buffer);
  XCV_CHECK(event.has_value());
  if (event) {
    XCV_CHECK_EQ(event->header.service_id, 0x1234U);
    XCV_CHECK_EQ(event->header.method_id, 0x8001U);
    XCV_CHECK_EQ(event->header.client_id, 0U);
    XCV_CHECK_EQ(event->header.session_id, 1U);
    XCV_CHECK_EQ(event->header.interface_version, 1U);
    XCV_CHECK(event->header.message_type == someip::MessageType::notification);
    XCV_CHECK_BYTES(event->payload, payload);
  }
  // A notification from another endpoint is rejected ([PRS_SOMEIPSD_00480]).
  std::array<std::uint8_t, 32> forged{};
  someip::Header header{};
  header.service_id = 0x1234;
  header.method_id = 0x8001;
  header.interface_version = 1;
  const auto forged_length = someip::encode_message(header, payload, forged);
  XCV_CHECK(intruder.send_to(kClientEv, std::span<const std::uint8_t>(forged.data(), *forged_length)));
  XCV_CHECK(!client.receive_event(buffer).has_value());
  XCV_CHECK_EQ(client.counters().events_rejected, 1U);

  // Cyclic offers keep availability and subscription alive.
  run(clock, 5000, server, client);
  XCV_CHECK(client.available());
  XCV_CHECK(client.subscription(1) == SubscriptionState::subscribed);
  XCV_CHECK_EQ(server.subscriber_count(1), 1U);
  XCV_CHECK_EQ(server.counters().subscriptions_expired, 0U);

  // Server crash (no StopOffer): last offer at 4310, TTL 3 s -> unavailable at 7310.
  run(clock, 7300, client);
  XCV_CHECK(client.available());
  run(clock, 7320, client);
  XCV_CHECK(!client.available());
  XCV_CHECK_EQ(client.counters().offer_ttl_expired, 1U);
  XCV_CHECK(client.subscription(1) == SubscriptionState::not_subscribed);
  // The server, resumed, expires the client's subscription by its TTL.
  run(clock, 7400, server);
  XCV_CHECK_EQ(server.subscriber_count(1), 0U);
  XCV_CHECK_EQ(server.counters().subscriptions_expired, 1U);
}

void find_answered_and_initial_wait() {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  Server server(server_config(500), server_sd, server_ev, clock);
  Client client(client_config(kGroups, kClientEv, 10), client_sd, client_ev, clock);
  server.start();
  client.start();
  // Client finds at 10, 110, 310 while the server is still in its Initial Wait Phase.
  run(clock, 450, server, client);
  XCV_CHECK_EQ(client.counters().finds_sent, 3U);
  XCV_CHECK_EQ(server.counters().finds_ignored, 3U);  // [PRS_SOMEIPSD_00839]
  XCV_CHECK(client.phase() == SdPhase::main);
  XCV_CHECK(!client.available());
  run(clock, 600, server, client);
  XCV_CHECK(client.available());
  XCV_CHECK(client.subscription(1) == SubscriptionState::subscribed);

  // A late client: its multicast Find is answered with a unicast Offer.
  FakePort client2_sd(net, kClient2Sd, kGroup);
  FakePort client2_ev(net, kClient2Ev);
  Client late(client_config(kGroups, kClient2Ev, 20), client2_sd, client2_ev, clock);
  run(clock, 2000, server, client);
  client2_sd.clear();  // the late node was "off": drop the multicast offer queued at 1310 ms
  client2_ev.clear();
  late.start();
  const std::size_t log_before = net.log_count();
  run(clock, 2100, server, client, late);
  XCV_CHECK_EQ(late.counters().finds_sent, 1U);
  XCV_CHECK_EQ(server.counters().finds_answered, 1U);
  XCV_CHECK(late.available());
  XCV_CHECK(late.subscription(1) == SubscriptionState::subscribed);
  bool unicast_offer = false;
  for (std::size_t i = log_before; i < net.log_count(); ++i) {
    const auto& datagram = net.log(i);
    sd::MessageView view{};
    if (datagram.source == kServerSd && datagram.destination == kClient2Sd && parse_sd(datagram, view) &&
        view.entry_count() >= 1U && view.entry(0).is(sd::EntryType::offer_service)) {
      unicast_offer = true;
      XCV_CHECK_EQ(view.header().session_id, 1U);  // first message of this unicast relation
      XCV_CHECK(view.reboot());
    }
  }
  XCV_CHECK(unicast_offer);
  XCV_CHECK_EQ(server.subscriber_count(1), 2U);
}

void nack_and_stop_offer() {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  Server server(server_config(), server_sd, server_ev, clock);
  Client client(client_config(kGroupsWithUnknown, kClientEv), client_sd, client_ev, clock);
  server.start();
  client.start();
  run(clock, 100, server, client);
  XCV_CHECK(client.subscription(1) == SubscriptionState::subscribed);
  XCV_CHECK(client.subscription(0x63) == SubscriptionState::nacked);
  XCV_CHECK_EQ(server.counters().subscribes_nacked, 1U);
  XCV_CHECK_EQ(server.counters().subscribes_acked, 1U);
  XCV_CHECK_EQ(client.counters().nacks_received, 1U);

  server.stop();
  XCV_CHECK_EQ(server.counters().stop_offers_sent, 1U);
  XCV_CHECK_EQ(server.subscriber_count(1), 0U);
  const auto& last = net.log(net.log_count() - 1U);
  sd::MessageView view{};
  XCV_CHECK(parse_sd(last, view) && view.entry(0).is(sd::EntryType::offer_service) &&
            view.entry(0).ttl == 0U);
  run(clock, 120, server, client);
  XCV_CHECK(!client.available());
  XCV_CHECK_EQ(client.counters().stop_offers_received, 1U);
  const std::array<std::uint8_t, 1> payload = {0};
  XCV_CHECK_EQ(server.send_event(0x8001, 1, payload), 0U);
  // No Find is sent after a StopOffer ([PRS_SOMEIPSD_00430]).
  const auto finds = client.counters().finds_sent;
  run(clock, 3000, server, client);
  XCV_CHECK_EQ(client.counters().finds_sent, finds);
}

void unicast_only_and_malformed() {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort intruder(net, kIntruder);
  Server server(server_config(), server_sd, server_ev, clock);
  server.start();
  run(clock, 100, server);

  sd::MessageBuilder<2, 2> builder;
  const sd::Ipv4Option endpoint{kIntruder.address, sd::L4Protocol::udp, kIntruder.port};
  XCV_CHECK(builder.add_entry_with_option(sd::make_subscribe(0x1234, 1, 1, 1, 3),
                                          sd::OptionType::ipv4_endpoint, endpoint));
  std::array<std::uint8_t, 128> bytes{};
  const auto length = builder.serialize(1, sd::kFlagUnicast | sd::kFlagReboot, bytes);
  XCV_CHECK(length.has_value());
  const std::span<const std::uint8_t> message(bytes.data(), *length);
  XCV_CHECK(intruder.send_to(kGroup, message));  // Subscribe via multicast is ignored
  run(clock, 110, server);
  XCV_CHECK_EQ(server.counters().multicast_only_ignored, 1U);
  XCV_CHECK_EQ(server.subscriber_count(1), 0U);

  const std::array<std::uint8_t, 5> garbage = {1, 2, 3, 4, 5};
  XCV_CHECK(intruder.send_to(kServerSd, garbage));
  auto bad_entries = bytes;
  bad_entries[16 + 7] = 0x11;  // entries length 17
  XCV_CHECK(intruder.send_to(kServerSd, std::span<const std::uint8_t>(bad_entries.data(), *length)));
  run(clock, 120, server);
  XCV_CHECK_EQ(server.counters().malformed_dropped, 2U);
  XCV_CHECK_EQ(server.subscriber_count(1), 0U);

  // Subscribe without a UDP endpoint option -> Nack ([PRS_SOMEIPSD_00810]).
  sd::MessageBuilder<2, 2> no_endpoint;
  XCV_CHECK(no_endpoint.add_entry(sd::make_subscribe(0x1234, 1, 1, 1, 3)));
  const auto no_endpoint_length = no_endpoint.serialize(2, sd::kFlagUnicast, bytes);
  XCV_CHECK(intruder.send_to(kServerSd, std::span<const std::uint8_t>(bytes.data(), *no_endpoint_length)));
  // Subscribe referencing a missing option -> Nack ([PRS_SOMEIPSD_00130]).
  auto dangling = sd::make_subscribe(0x1234, 1, 1, 1, 3);
  dangling.index_first = 4;
  dangling.count_first = 1;
  sd::MessageBuilder<2, 2> dangling_builder;
  XCV_CHECK(dangling_builder.add_entry(dangling));
  const auto dangling_length = dangling_builder.serialize(3, sd::kFlagUnicast, bytes);
  XCV_CHECK(intruder.send_to(kServerSd, std::span<const std::uint8_t>(bytes.data(), *dangling_length)));
  // Wrong major version -> Nack ([PRS_SOMEIPSD_00128]).
  sd::MessageBuilder<2, 2> wrong_major;
  XCV_CHECK(wrong_major.add_entry_with_option(sd::make_subscribe(0x1234, 1, 2, 1, 3),
                                              sd::OptionType::ipv4_endpoint, endpoint));
  const auto wrong_major_length = wrong_major.serialize(4, sd::kFlagUnicast, bytes);
  XCV_CHECK(intruder.send_to(kServerSd, std::span<const std::uint8_t>(bytes.data(), *wrong_major_length)));
  run(clock, 130, server);
  XCV_CHECK_EQ(server.counters().subscribes_nacked, 3U);
  XCV_CHECK_EQ(server.subscriber_count(1), 0U);
}

void client_reboot_detected_by_server() {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  Server server(server_config(), server_sd, server_ev, clock);
  Client before(client_config(kGroups, kClientEv), client_sd, client_ev, clock);
  server.start();
  before.start();
  run(clock, 3500, server, before);  // several subscribe messages, unicast session > 1
  XCV_CHECK_EQ(server.subscriber_count(1), 1U);
  XCV_CHECK_EQ(server.counters().reboots_detected, 0U);

  Client after(client_config(kGroups, kClientEv), client_sd, client_ev, clock);  // "rebooted"
  after.start();
  run(clock, 4500, server, after);
  XCV_CHECK_EQ(server.counters().reboots_detected, 1U);
  XCV_CHECK_EQ(server.subscriber_count(1), 1U);
  XCV_CHECK(after.subscription(1) == SubscriptionState::subscribed);
}

void subscriber_table_full() {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort c1_sd(net, kClientSd, kGroup);
  FakePort c1_ev(net, kClientEv);
  FakePort c2_sd(net, kClient2Sd, kGroup);
  FakePort c2_ev(net, kClient2Ev);
  SmallServer server(server_config(), server_sd, server_ev, clock);
  Client c1(client_config(kGroups, kClientEv), c1_sd, c1_ev, clock);
  Client c2(client_config(kGroups, kClient2Ev), c2_sd, c2_ev, clock);
  server.start();
  c1.start();
  c2.start();
  run(clock, 100, server, c1, c2);
  XCV_CHECK(c1.subscription(1) == SubscriptionState::subscribed);
  XCV_CHECK(c2.subscription(1) == SubscriptionState::nacked);
  XCV_CHECK_EQ(server.subscriber_count(1), 1U);
}

bool drop_server_unicast(const FakeDatagram& datagram) noexcept {
  return datagram.source == kServerSd && !datagram.via_multicast;
}

void missing_ack_triggers_stop_and_resubscribe() {
  FakeClock clock;
  FakeNetwork net(clock);
  net.drop = drop_server_unicast;  // every Ack is lost
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  Server server(server_config(), server_sd, server_ev, clock);
  Client client(client_config(kGroups, kClientEv), client_sd, client_ev, clock);
  server.start();
  client.start();
  run(clock, 150, server, client);  // offers at 10 and 110
  XCV_CHECK(client.subscription(1) == SubscriptionState::pending_ack);
  std::size_t subscribe_messages = 0;
  bool second_has_stop_then_subscribe = false;
  for (std::size_t i = 0; i < net.log_count(); ++i) {
    const auto& datagram = net.log(i);
    sd::MessageView view{};
    if (datagram.source == kClientSd && datagram.destination == kServerSd && parse_sd(datagram, view)) {
      ++subscribe_messages;
      if (subscribe_messages == 2U) {
        second_has_stop_then_subscribe =
            view.entry_count() == 2U && view.entry(0).is(sd::EntryType::subscribe_eventgroup) &&
            view.entry(0).ttl == 0U && view.entry(1).ttl == 3U;
      }
    }
  }
  XCV_CHECK_EQ(subscribe_messages, 2U);
  XCV_CHECK(second_has_stop_then_subscribe);  // [PRS_SOMEIPSD_00463]
  XCV_CHECK_EQ(server.subscriber_count(1), 1U);
}

void subscribe_retry() {
  FakeClock clock;
  FakeNetwork net(clock);
  net.drop = drop_server_unicast;
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  auto server_cfg = server_config();
  server_cfg.timing.repetitions_max = 0;  // offers at 10 then every 1000 ms
  Server server(server_cfg, server_sd, server_ev, clock);
  auto client_cfg = client_config(kGroups, kClientEv);
  client_cfg.subscribe_retry_max = 2;
  client_cfg.subscribe_retry_delay_ms = 50;
  Client client(client_cfg, client_sd, client_ev, clock);
  server.start();
  client.start();
  run(clock, 500, server, client);
  XCV_CHECK_EQ(client.counters().subscribes_sent, 3U);  // initial + 2 retries ([PRS_SOMEIPSD_00808])
}

void session_rules() {
  stack::SdTxSession session;
  auto stamp = session.take();
  XCV_CHECK(stamp.session_id == 1U && stamp.reboot);
  for (unsigned i = 2; i < 0xFFFFU; ++i) {
    (void)session.take();
  }
  stamp = session.take();
  XCV_CHECK(stamp.session_id == 0xFFFFU && stamp.reboot);
  stamp = session.take();
  XCV_CHECK(stamp.session_id == 1U && !stamp.reboot);  // [PRS_SOMEIPSD_00255]

  stack::SdRxSessionTable<2> rx;
  const Ipv4Endpoint peer{{10, 0, 0, 7}, 30490};
  XCV_CHECK(!rx.observe(peer, true, 1, true));
  XCV_CHECK(!rx.observe(peer, true, 2, true));
  XCV_CHECK(!rx.observe(peer, false, 1, true));  // unicast relation is separate
  XCV_CHECK(rx.observe(peer, true, 2, true));    // old.session >= new.session with reboot
  XCV_CHECK(!rx.observe(peer, true, 3, true));
  XCV_CHECK(!rx.observe(peer, true, 1, false));  // wrap: reboot cleared, not a reboot
  XCV_CHECK(rx.observe(peer, true, 1, true));    // old.reboot 0 -> new.reboot 1

  stack::SdTxSessionTable<1> tx;
  const Ipv4Endpoint a{{10, 0, 0, 1}, 1};
  const Ipv4Endpoint b{{10, 0, 0, 2}, 1};
  XCV_CHECK_EQ(tx.take_multicast().session_id, 1U);
  XCV_CHECK_EQ(tx.take_unicast(a).session_id, 1U);
  XCV_CHECK_EQ(tx.take_unicast(a).session_id, 2U);
  XCV_CHECK_EQ(tx.take_multicast().session_id, 2U);
  XCV_CHECK_EQ(tx.take_unicast(b).session_id, 1U);  // capacity 1: relation replaced
}

// IF-001: several SD entities of one node share one SD endpoint. With a shared node-level
// transmit session table the peer sees one monotonic session sequence and no reboot; with
// per-entity tables (the single-entity default) the interleaved sequences look like reboots.
void shared_node_sessions(bool shared, std::uint32_t& client_reboots, bool& subscribed) {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort node_sd(net, kServerSd, kGroup);
  FakePort node_ev_a(net, kServerSvc);
  FakePort node_ev_b(net, Ipv4Endpoint{{10, 0, 0, 1}, 30502});
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  stack::SdTxSessionTable<8> node_sessions;
  stack::SdServerConfig config_a = server_config(10);
  stack::SdServerConfig config_b = server_config(20);
  config_b.service = {0x5678, 0x0001, 1, 0};
  config_b.service_endpoint = Ipv4Endpoint{{10, 0, 0, 1}, 30502};
  Server a = shared ? Server(config_a, node_sd, node_ev_a, clock, node_sessions)
                    : Server(config_a, node_sd, node_ev_a, clock);
  Server b = shared ? Server(config_b, node_sd, node_ev_b, clock, node_sessions)
                    : Server(config_b, node_sd, node_ev_b, clock);
  Client client(client_config(kGroups, kClientEv), client_sd, client_ev, clock);
  a.start();
  b.start();
  client.start();
  std::array<std::uint8_t, stack::kSdBufferBytes> buffer{};
  while (clock.now_ms() < 3000) {
    clock.advance(10);
    // Node-level dispatcher: every SD datagram is handed to every entity once.
    while (const auto received = node_sd.try_receive(buffer)) {
      const std::span<const std::uint8_t> datagram(buffer.data(), received->length);
      a.handle_datagram(*received, datagram);
      b.handle_datagram(*received, datagram);
    }
    a.tick();
    b.tick();
    client.poll();
  }
  client_reboots = client.counters().reboots_detected;
  subscribed = client.subscription(1) == SubscriptionState::subscribed;
  if (shared) {
    // Session IDs of everything the node sent to the multicast group strictly increase.
    std::uint16_t last = 0;
    std::size_t seen = 0;
    for (std::size_t i = 0; i < net.log_count(); ++i) {
      const auto& datagram = net.log(i);
      if (!(datagram.source == kServerSd && datagram.destination == kGroup)) {
        continue;
      }
      sd::MessageView view{};
      XCV_CHECK(parse_sd(datagram, view));
      XCV_CHECK(view.header().session_id > last);
      last = view.header().session_id;
      ++seen;
    }
    XCV_CHECK(seen >= 6U);
  }
}

// IF-006: SOME/IP over UDP may bundle several messages in one datagram (vsomeip does so for events
// sent together); every message must be delivered, not only the first.
void bundled_datagram_messages() {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  Server server(server_config(), server_sd, server_ev, clock);
  Client client(client_config(kGroups, kClientEv), client_sd, client_ev, clock);
  server.start();
  client.start();
  run(clock, 400, server, client);
  XCV_CHECK(client.subscription(1) == SubscriptionState::subscribed);

  std::array<std::uint8_t, 128> datagram{};
  std::size_t length = 0;
  const auto append = [&](std::uint16_t method, someip::MessageType type, std::span<const std::uint8_t> payload) {
    someip::Header header{};
    header.service_id = 0x1234;
    header.method_id = method;
    header.interface_version = 1;
    header.message_type = type;
    const auto n = someip::encode_message(header, payload, std::span<std::uint8_t>(datagram).subspan(length));
    XCV_CHECK(n.has_value());
    length += n.value_or(0);
  };
  const std::array<std::uint8_t, 2> first = {0xA1, 0xA2};
  const std::array<std::uint8_t, 3> second = {0xB1, 0xB2, 0xB3};
  append(0x8001, someip::MessageType::notification, first);
  append(0x0001, someip::MessageType::request, first);  // not a notification: rejected, not fatal
  append(0x8002, someip::MessageType::notification, second);
  datagram[length++] = 0x12;  // truncated trailing header: the rest of the datagram is dropped
  XCV_CHECK(server_ev.send_to(kClientEv, std::span<const std::uint8_t>(datagram.data(), length)));

  std::array<std::uint8_t, 256> buffer{};
  const auto a = client.receive_event(buffer);
  XCV_CHECK(a.has_value() && a->header.method_id == 0x8001U);
  if (a) {
    XCV_CHECK_BYTES(a->payload, first);
  }
  const auto b = client.receive_event(buffer);
  XCV_CHECK(b.has_value() && b->header.method_id == 0x8002U);
  if (b) {
    XCV_CHECK_BYTES(b->payload, second);
  }
  XCV_CHECK(!client.receive_event(buffer).has_value());
  XCV_CHECK_EQ(client.counters().events_received, 2U);
  XCV_CHECK_EQ(client.counters().events_rejected, 2U);  // the request and the truncated tail
}

// RF-002: two instances of one service on one multi-entity node (shared session table). Each
// entity answers only Subscribe entries matching its (service, instance, major); both clients end
// subscribed and nobody sends a Nack.
void two_instances_on_one_node() {
  FakeClock clock;
  FakeNetwork net(clock);
  const Ipv4Endpoint svc2{{10, 0, 0, 1}, 30502};
  FakePort node_sd(net, kServerSd, kGroup);
  FakePort node_ev_1(net, kServerSvc);
  FakePort node_ev_2(net, svc2);
  FakePort client1_sd(net, kClientSd, kGroup);
  FakePort client1_ev(net, kClientEv);
  FakePort client2_sd(net, kClient2Sd, kGroup);
  FakePort client2_ev(net, kClient2Ev);
  stack::SdTxSessionTable<8> node_sessions;
  stack::SdServerConfig config_1 = server_config(10);
  stack::SdServerConfig config_2 = server_config(20);
  config_2.service.instance_id = 0x0002;
  config_2.service_endpoint = svc2;
  config_2.random_seed = 2;
  Server server_1(config_1, node_sd, node_ev_1, clock, node_sessions);
  Server server_2(config_2, node_sd, node_ev_2, clock, node_sessions);
  auto client_config_1 = client_config(kGroups, kClientEv);
  client_config_1.service.instance_id = 0x0001;
  auto client_config_2 = client_config(kGroups, kClient2Ev);
  client_config_2.service.instance_id = 0x0002;
  Client client_1(client_config_1, client1_sd, client1_ev, clock);
  Client client_2(client_config_2, client2_sd, client2_ev, clock);
  server_1.start();
  server_2.start();
  client_1.start();
  client_2.start();
  std::array<std::uint8_t, stack::kSdBufferBytes> buffer{};
  while (clock.now_ms() < 3000) {
    clock.advance(10);
    while (const auto received = node_sd.try_receive(buffer)) {
      const std::span<const std::uint8_t> datagram(buffer.data(), received->length);
      server_1.handle_datagram(*received, datagram);
      server_2.handle_datagram(*received, datagram);
    }
    server_1.tick();
    server_2.tick();
    client_1.poll();
    client_2.poll();
  }
  XCV_CHECK(client_1.subscription(1) == SubscriptionState::subscribed);
  XCV_CHECK(client_2.subscription(1) == SubscriptionState::subscribed);
  XCV_CHECK(client_1.service().has_value() && client_1.service()->instance_id == 1U);
  XCV_CHECK(client_2.service().has_value() && client_2.service()->instance_id == 2U);
  XCV_CHECK_EQ(client_1.counters().nacks_received, 0U);
  XCV_CHECK_EQ(client_2.counters().nacks_received, 0U);
  XCV_CHECK_EQ(server_1.counters().subscribes_nacked, 0U);
  XCV_CHECK_EQ(server_2.counters().subscribes_nacked, 0U);
  XCV_CHECK(client_1.counters().acks_received > 0U && client_2.counters().acks_received > 0U);
  XCV_CHECK_EQ(server_1.subscriber_count(1), 1U);
  XCV_CHECK_EQ(server_2.subscriber_count(1), 1U);
}

// Two SOME/IP notifications (payload {tag, index}) of service 0x1234 in one datagram.
std::size_t bundle(std::array<std::uint8_t, 128>& out, std::uint8_t tag) {
  std::size_t length = 0;
  for (std::uint16_t i = 0; i < 2U; ++i) {
    someip::Header header{};
    header.service_id = 0x1234;
    header.method_id = static_cast<std::uint16_t>(0x8001U + i);
    header.interface_version = 1;
    const std::array<std::uint8_t, 2> payload = {tag, static_cast<std::uint8_t>(i)};
    length += someip::encode_message(header, payload, std::span<std::uint8_t>(out).subspan(length)).value_or(0);
  }
  return length;
}

// RF-003: a receive buffer wrongly shared between two clients before the first one drained its
// datagram. The first client must not resume its cursor in the other client's bytes.
void shared_receive_buffer_is_detected() {
  FakeClock clock;
  FakeNetwork net(clock);
  const Ipv4Endpoint s1_sd{{10, 0, 0, 1}, 30490};
  const Ipv4Endpoint s1_svc{{10, 0, 0, 1}, 30501};
  const Ipv4Endpoint s2_sd{{10, 0, 0, 4}, 30490};
  const Ipv4Endpoint s2_svc{{10, 0, 0, 4}, 30501};
  const Ipv4Endpoint ca_ev{{10, 0, 0, 2}, 40000};
  const Ipv4Endpoint cb_ev{{10, 0, 0, 2}, 40001};
  FakePort p_s1_sd(net, s1_sd, kGroup);
  FakePort p_s1_ev(net, s1_svc);
  FakePort p_s2_sd(net, s2_sd, kGroup);
  FakePort p_s2_ev(net, s2_svc);
  FakePort p_c_sd(net, kClientSd, kGroup);
  FakePort p_ca_ev(net, ca_ev);
  FakePort p_cb_ev(net, cb_ev);
  stack::SdServerConfig config_1 = server_config(10);
  config_1.service_endpoint = s1_svc;
  stack::SdServerConfig config_2 = server_config(20);
  config_2.service.instance_id = 0x0002;
  config_2.service_endpoint = s2_svc;
  config_2.random_seed = 2;
  Server s1(config_1, p_s1_sd, p_s1_ev, clock);
  Server s2(config_2, p_s2_sd, p_s2_ev, clock);
  stack::SdTxSessionTable<8> node_sessions;
  auto config_a = client_config(kGroups, ca_ev);
  config_a.service.instance_id = 0x0001;
  auto config_b = client_config(kGroups, cb_ev);
  config_b.service.instance_id = 0x0002;
  Client ca(config_a, p_c_sd, p_ca_ev, clock, node_sessions);
  Client cb(config_b, p_c_sd, p_cb_ev, clock, node_sessions);
  s1.start();
  s2.start();
  ca.start();
  cb.start();
  std::array<std::uint8_t, stack::kSdBufferBytes> sd_buffer{};
  while (clock.now_ms() < 600) {
    clock.advance(10);
    s1.poll();
    s2.poll();
    while (const auto received = p_c_sd.try_receive(sd_buffer)) {
      const std::span<const std::uint8_t> datagram(sd_buffer.data(), received->length);
      ca.handle_datagram(*received, datagram);
      cb.handle_datagram(*received, datagram);
    }
    ca.tick();
    cb.tick();
  }
  XCV_CHECK(ca.subscription(1) == SubscriptionState::subscribed);
  XCV_CHECK(cb.subscription(1) == SubscriptionState::subscribed);

  std::array<std::uint8_t, 128> d1{};
  std::array<std::uint8_t, 128> d2{};
  const auto n1 = bundle(d1, 0xA1);
  const auto n2 = bundle(d2, 0xB2);
  XCV_CHECK(n1 == n2);  // same length: only the fingerprint of the bytes can tell them apart
  XCV_CHECK(p_s1_ev.send_to(ca_ev, std::span<const std::uint8_t>(d1.data(), n1)));
  XCV_CHECK(p_s2_ev.send_to(cb_ev, std::span<const std::uint8_t>(d2.data(), n2)));
  std::array<std::uint8_t, 256> shared{};
  const auto a1 = ca.receive_event(shared);  // first message of instance 1, cursor kept
  XCV_CHECK(a1.has_value() && a1->payload[0] == 0xA1U);
  const auto b1 = cb.receive_event(shared);  // overwrites the shared buffer with instance 2 data
  XCV_CHECK(b1.has_value() && b1->payload[0] == 0xB2U);
  const auto rejected_before = ca.counters().events_rejected;
  const auto a2 = ca.receive_event(shared);  // must not return instance 2 bytes
  XCV_CHECK(!a2.has_value());
  XCV_CHECK_EQ(ca.counters().events_rejected, rejected_before + 1U);
  XCV_CHECK_EQ(ca.counters().events_received, 1U);
  const auto b2 = cb.receive_event(shared);  // B's own cursor is intact
  XCV_CHECK(b2.has_value() && b2->payload[0] == 0xB2U && b2->payload[1] == 1U);
  // A fresh datagram is delivered normally afterwards.
  XCV_CHECK(p_s1_ev.send_to(ca_ev, std::span<const std::uint8_t>(d1.data(), n1)));
  std::array<std::uint8_t, 256> own{};
  const auto a3 = ca.receive_event(own);
  const auto a4 = ca.receive_event(own);
  XCV_CHECK(a3.has_value() && a4.has_value() && a4->payload[0] == 0xA1U && a4->payload[1] == 1U);
}

// RF-011: a message with an unexpected SOME/IP protocol version is skipped; the following
// messages of the same datagram are processed (server SD, client SD, client events).
void wrong_protocol_version_skips_one_message() {
  FakeClock clock;
  FakeNetwork net(clock);
  FakePort server_sd(net, kServerSd, kGroup);
  FakePort server_ev(net, kServerSvc);
  FakePort client_sd(net, kClientSd, kGroup);
  FakePort client_ev(net, kClientEv);
  FakePort peer(net, kClient2Sd);
  Server server(server_config(), server_sd, server_ev, clock);
  server.start();
  run(clock, 400, server);

  // Server: [Subscribe with protocol version 2 | valid Subscribe] in one unicast datagram.
  sd::MessageBuilder<2, 2> subscribe;
  const sd::Ipv4Option endpoint{kClient2Ev.address, sd::L4Protocol::udp, kClient2Ev.port};
  XCV_CHECK(subscribe.add_entry_with_option(sd::make_subscribe(0x1234, 1, 1, 1, 3),
                                            sd::OptionType::ipv4_endpoint, endpoint));
  std::array<std::uint8_t, 256> datagram{};
  const auto one = subscribe.serialize(1, sd::kFlagUnicast | sd::kFlagReboot, datagram);
  XCV_CHECK(one.has_value());
  const std::size_t n = one.value_or(0);
  for (std::size_t i = 0; i < n; ++i) {
    datagram[n + i] = datagram[i];
  }
  datagram[12] = 0x02;  // protocol version of the first message
  XCV_CHECK(peer.send_to(kServerSd, std::span<const std::uint8_t>(datagram.data(), 2U * n)));
  run(clock, 420, server);
  XCV_CHECK_EQ(server.counters().malformed_dropped, 1U);
  XCV_CHECK_EQ(server.counters().subscribes_acked, 1U);
  XCV_CHECK_EQ(server.subscriber_count(1), 1U);

  // Client SD: [Offer with protocol version 2 | valid Offer], handed to a separate observer client.
  const Ipv4Endpoint observer_sd_endpoint{{10, 0, 0, 5}, 30490};
  const Ipv4Endpoint observer_ev_endpoint{{10, 0, 0, 5}, 40000};
  FakePort observer_sd(net, observer_sd_endpoint, kGroup);
  FakePort observer_ev(net, observer_ev_endpoint);
  Client observer(client_config(kGroups, observer_ev_endpoint), observer_sd, observer_ev, clock);
  sd::MessageBuilder<2, 2> offer;
  const sd::Ipv4Option service_endpoint{kServerSvc.address, sd::L4Protocol::udp, kServerSvc.port};
  XCV_CHECK(offer.add_entry_with_option(sd::make_offer_service(0x1234, 1, 1, 0, 3),
                                        sd::OptionType::ipv4_endpoint, service_endpoint));
  const auto offer_length = offer.serialize(1, sd::kFlagUnicast | sd::kFlagReboot, datagram);
  XCV_CHECK(offer_length.has_value());
  const std::size_t m = offer_length.value_or(0);
  for (std::size_t i = 0; i < m; ++i) {
    datagram[m + i] = datagram[i];
  }
  datagram[12] = 0x02;
  stack::ReceivedDatagram meta{};
  meta.source = kServerSd;
  meta.length = 2U * m;
  observer.handle_datagram(meta, std::span<const std::uint8_t>(datagram.data(), 2U * m));
  XCV_CHECK_EQ(observer.counters().malformed_dropped, 1U);
  XCV_CHECK(observer.available() && observer.service()->service_endpoint == kServerSvc);

  // A subscribed client for the event part.
  Client client(client_config(kGroups, kClientEv), client_sd, client_ev, clock);
  client.start();
  run(clock, 800, server, client);
  XCV_CHECK(client.subscription(1) == SubscriptionState::subscribed);

  // Client events: [notification with protocol version 2 | valid notification].
  std::array<std::uint8_t, 128> events{};
  const auto length = bundle(events, 0xC3);
  events[12] = 0x02;
  XCV_CHECK(server_ev.send_to(kClientEv, std::span<const std::uint8_t>(events.data(), length)));
  std::array<std::uint8_t, 256> buffer{};
  const auto event = client.receive_event(buffer);
  XCV_CHECK(event.has_value() && event->header.method_id == 0x8002U);
  XCV_CHECK(!client.receive_event(buffer).has_value());
  XCV_CHECK_EQ(client.counters().events_received, 1U);
  XCV_CHECK_EQ(client.counters().events_rejected, 1U);
}

void shared_node_session_table() {
  std::uint32_t reboots = 0;
  bool subscribed = false;
  shared_node_sessions(true, reboots, subscribed);
  XCV_CHECK_EQ(reboots, 0U);
  XCV_CHECK(subscribed);
  shared_node_sessions(false, reboots, subscribed);
  XCV_CHECK(reboots > 0U);  // reproduces IF-001 without the shared table
}

}  // namespace

int xcv_suite_stack_sd() {
  xcv_test::begin("stack.someip_sd");
  offer_subscribe_events_and_ttl_expiry();
  find_answered_and_initial_wait();
  nack_and_stop_offer();
  unicast_only_and_malformed();
  client_reboot_detected_by_server();
  subscriber_table_full();
  missing_ack_triggers_stop_and_resubscribe();
  subscribe_retry();
  session_rules();
  shared_node_session_table();
  bundled_datagram_messages();
  two_instances_on_one_node();
  shared_receive_buffer_is_detected();
  wrong_protocol_version_skips_one_message();
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_stack_sd)
