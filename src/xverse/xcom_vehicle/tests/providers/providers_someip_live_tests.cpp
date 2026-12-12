// T031 live tests over loopback UDP: two SOME/IP nodes with distinct loopback addresses
// (127.0.0.2 offers, 127.0.0.3 consumes) discover each other through SOME/IP-SD multicast, the
// consumer subscribes, and X-COM items travel as SOME/IP notifications with E2E Profile 5 at
// payload offset 64 (dataScope payload; the PRS header-inclusive scope of spec US2 scenario 4 is
// table-level only, RF-008) and SecOC; a wrong E2E Data ID is reported as ERROR and not
// delivered; StopOffer on close is observed; an item submitted by a child process is received.
#include <gtest/gtest.h>

#include "provider_test_support.hpp"
#include "xverse/xcom_vehicle/providers/someip_provider.hpp"

#include <array>
#include <memory>
#include <sys/wait.h>
#include <unistd.h>

namespace {

namespace prov = xverse::xcom_vehicle::providers;
namespace stack = xverse::xcom_vehicle::stack;
namespace codec = xverse::xcom_vehicle::codec;
using xverse::xcom::InteractionKind;
using xverse::xcom::OriginKind;
using xverse::xcom::ProviderOutcome;
using xverse::xcom::test::CoreStackFixture;

constexpr std::string_view kProviderId = "provider.xcv.someip.live";
constexpr stack::ServiceIdentity kService{0x4321U, 0x0001U, 1U, 0U};
constexpr std::uint16_t kEventgroup = 0x0005U;
constexpr std::uint16_t kEvent = 0x8005U;

prov::SomeIpNodeConfig node_config(std::uint8_t host, std::uint16_t sd_port) {
  prov::SomeIpNodeConfig node{};
  node.unicast_address = {127, 0, 0, host};
  node.sd_multicast = {{239, 255, 26, 20}, sd_port};
  node.timing.initial_delay_min_ms = 0;
  node.timing.initial_delay_max_ms = 10;
  node.timing.repetitions_base_delay_ms = 20;
  node.timing.repetitions_max = 3;
  node.timing.cyclic_offer_delay_ms = 100;
  node.offer_ttl_s = 2;
  node.subscribe_ttl_s = 2;
  return node;
}

// 24-byte payload: 20-byte Authentic PDU with E2E P05 at offset 64 bits, then the SecOC trailer.
stack::ProtectedPduConfig protection(std::uint16_t data_id) {
  stack::ProtectedPduConfig config{};
  config.e2e = stack::E2EProfile::p05;
  config.p05.data_id = data_id;
  config.p05.offset_bits = 64;
  config.p05.data_length_bits = 20U * 8U;
  config.p05.max_delta_counter = 1;
  config.secoc = true;
  config.secoc_config.data_id = 0x0777U;
  config.secoc_config.freshness_value_bits = 64;
  config.secoc_config.key = {0x2b, 0x7e, 0x15, 0x16, 0x28, 0xae, 0xd2, 0xa6,
                             0xab, 0xf7, 0x15, 0x88, 0x09, 0xcf, 0x4f, 0x3c};
  return config;
}

prov::SomeIpRouteBinding binding(std::string_view route, prov::RouteRole role, std::uint8_t host,
                                 std::uint16_t port, std::uint16_t e2e_data_id) {
  prov::SomeIpRouteBinding entry{};
  entry.route_id = route;
  entry.role = role;
  entry.service = kService;
  entry.eventgroup_id = kEventgroup;
  entry.event_id = kEvent;
  entry.service_endpoint = {{127, 0, 0, host}, port};
  entry.event_endpoint = {{127, 0, 0, host}, port};
  entry.payload_length = 24U;
  entry.protection = protection(e2e_data_id);
  return entry;
}

struct Node {
  Node(std::string_view suffix, const prov::SomeIpNodeConfig& node, const prov::SomeIpRouteBinding& entry)
      : desc(xcvt::descriptor(kProviderId, 1024U)), table{{entry}} {
    provider = std::make_unique<prov::SomeIpProvider>(desc, node, table);
    fixture = std::make_unique<CoreStackFixture>(InteractionKind::message_event, suffix, 8U, 20U, false,
                                                 provider.get(), nullptr, kProviderId);
  }
  xverse::xcom::ProviderDescriptor desc;
  std::array<prov::SomeIpRouteBinding, 1> table;
  std::unique_ptr<prov::SomeIpProvider> provider;
  std::unique_ptr<CoreStackFixture> fixture;
};

std::vector<std::uint8_t> authentic(std::uint8_t seed) {
  std::vector<std::uint8_t> data(20U, 0U);
  for (std::size_t i = 0; i < data.size(); ++i) {
    if (i < 8U || i > 10U) data[i] = static_cast<std::uint8_t>(seed + i);  // bytes 8..10: E2E P05 header
  }
  return data;
}

}  // namespace

TEST(XcvSomeIpLive, DiscoverySubscriptionAndProtectedEvents) {
  Node server("xcv.someip.live.a", node_config(2, 30730), binding("route.xcv.someip.live.a",
                                                                  prov::RouteRole::transmit, 2, 30731, 0x0100U));
  Node client("xcv.someip.live.a", node_config(3, 30730), binding("route.xcv.someip.live.a",
                                                                  prov::RouteRole::receive, 3, 30732, 0x0100U));
  ASSERT_TRUE(client.fixture->prepare_and_activate().has_value());
  ASSERT_TRUE(server.fixture->prepare_and_activate().has_value());
  const auto step = [&] {
    server.provider->poll();
    client.provider->poll();
  };
  ASSERT_TRUE(xcvt::eventually(
      [&] { return client.provider->subscription(kService.service_id, kService.instance_id, kEventgroup) ==
                   stack::SubscriptionState::subscribed; },
      3000, step));
  for (unsigned i = 0; i < 4U; ++i) {
    const auto item = xcvt::make_item(*server.fixture, i + 1U, authentic(static_cast<std::uint8_t>(0x10 * i)));
    ASSERT_TRUE(item.has_value());
    EXPECT_EQ(server.fixture->submit(*item.value()).outcome(), ProviderOutcome::accepted);
  }
  std::vector<OriginKind> origins;
  const auto items = xcvt::receive_items(*client.fixture, 4U, 2000, step, &origins);
  ASSERT_EQ(items.size(), 4U);
  for (unsigned i = 0; i < 4U; ++i) {
    EXPECT_EQ(items[i], authentic(static_cast<std::uint8_t>(0x10 * i)));
    EXPECT_EQ(origins[i], OriginKind::provider_generated);
  }
  const auto server_sd = server.provider->server_counters(kService.service_id, kService.instance_id);
  const auto client_sd = client.provider->client_counters(kService.service_id, kService.instance_id);
  ASSERT_TRUE(server_sd.has_value() && client_sd.has_value());
  EXPECT_GE(server_sd->offers_sent, 1U);
  EXPECT_GE(server_sd->subscribes_acked, 1U);
  EXPECT_EQ(server_sd->events_sent, 4U);
  EXPECT_GE(client_sd->offers_received, 1U);
  EXPECT_GE(client_sd->acks_received, 1U);
  EXPECT_EQ(client_sd->events_received, 4U);
  EXPECT_EQ(client_sd->reboots_detected, 0U);
  const auto counters = client.provider->counters("route.xcv.someip.live.a");
  EXPECT_EQ(counters->rx_protection.rx_e2e_ok, 4U);
  EXPECT_EQ(counters->rx_protection.rx_secoc_ok, 4U);
  std::printf("SD: offers_sent=%u subscribes_acked=%u events_sent=%u; client offers=%u acks=%u events=%u\n",
              server_sd->offers_sent, server_sd->subscribes_acked, server_sd->events_sent,
              client_sd->offers_received, client_sd->acks_received, client_sd->events_received);

  // Closing the server route stops the offer (StopOffer); the client loses the service.
  ASSERT_EQ(server.fixture->drain().outcome(), ProviderOutcome::draining);
  ASSERT_EQ(server.fixture->close().outcome(), ProviderOutcome::closed);
  EXPECT_EQ(server.provider->open_socket_count(), 0U);
  ASSERT_TRUE(xcvt::eventually(
      [&] {
        const auto c = client.provider->client_counters(kService.service_id, kService.instance_id);
        return c.has_value() && c->stop_offers_received >= 1U;
      },
      2000, [&] { client.provider->poll(); }));
}

TEST(XcvSomeIpLive, WrongE2EDataIdIsErrorAndNotDelivered) {
  Node server("xcv.someip.live.b", node_config(4, 30740), binding("route.xcv.someip.live.b",
                                                                  prov::RouteRole::transmit, 4, 30741, 0x0200U));
  Node client("xcv.someip.live.b", node_config(5, 30740), binding("route.xcv.someip.live.b",
                                                                  prov::RouteRole::receive, 5, 30742, 0x0201U));
  ASSERT_TRUE(client.fixture->prepare_and_activate().has_value());
  ASSERT_TRUE(server.fixture->prepare_and_activate().has_value());
  const auto step = [&] {
    server.provider->poll();
    client.provider->poll();
  };
  ASSERT_TRUE(xcvt::eventually(
      [&] { return client.provider->subscription(kService.service_id, kService.instance_id, kEventgroup) ==
                   stack::SubscriptionState::subscribed; },
      3000, step));
  for (unsigned i = 0; i < 3U; ++i) {
    const auto item = xcvt::make_item(*server.fixture, i + 1U, authentic(static_cast<std::uint8_t>(i)));
    ASSERT_EQ(server.fixture->submit(*item.value()).outcome(), ProviderOutcome::accepted);
  }
  EXPECT_TRUE(xcvt::receive_items(*client.fixture, 1U, 500, step).empty());
  const auto counters = client.provider->counters("route.xcv.someip.live.b");
  ASSERT_TRUE(counters.has_value());
  EXPECT_EQ(counters->rx_protection.rx_secoc_ok, 3U);
  EXPECT_EQ(counters->rx_protection.rx_e2e_error, 3U);
  EXPECT_EQ(counters->rx_protection.rx_delivered, 0U);
  EXPECT_EQ(counters->rx_rejected, 3U);
}

TEST(XcvSomeIpLive, ItemFromAnotherProcessIsReceived) {
  Node client("xcv.someip.live.c", node_config(7, 30750), binding("route.xcv.someip.live.c",
                                                                  prov::RouteRole::receive, 7, 30752, 0x0300U));
  ASSERT_TRUE(client.fixture->prepare_and_activate().has_value());
  const pid_t child = ::fork();
  ASSERT_GE(child, 0);
  if (child == 0) {
    Node server("xcv.someip.live.c", node_config(6, 30750), binding("route.xcv.someip.live.c",
                                                                    prov::RouteRole::transmit, 6, 30751, 0x0300U));
    int status = server.fixture->prepare_and_activate().has_value() ? 0 : 2;
    // Offer until the subscription is acknowledged, send three events, keep offering briefly.
    const bool subscribed = xcvt::eventually(
        [&] {
          const auto c = server.provider->server_counters(kService.service_id, kService.instance_id);
          return c.has_value() && c->subscribes_acked >= 1U;
        },
        4000, [&] { server.provider->poll(); });
    if (status == 0 && !subscribed) status = 4;
    for (unsigned i = 0; status == 0 && i < 3U; ++i) {
      const auto item = xcvt::make_item(*server.fixture, i + 1U, authentic(static_cast<std::uint8_t>(0x30 + i)));
      if (!item.has_value() || server.fixture->submit(*item.value()).outcome() != ProviderOutcome::accepted) {
        status = 3;
      }
    }
    xcvt::eventually([] { return false; }, 300, [&] { server.provider->poll(); });
    ::_exit(status);
  }
  const auto items = xcvt::receive_items(*client.fixture, 3U, 6000, [&] { client.provider->poll(); });
  int status = -1;
  ASSERT_EQ(::waitpid(child, &status, 0), child);
  ASSERT_TRUE(WIFEXITED(status));
  EXPECT_EQ(WEXITSTATUS(status), 0);
  ASSERT_EQ(items.size(), 3U);
  for (unsigned i = 0; i < 3U; ++i) EXPECT_EQ(items[i], authentic(static_cast<std::uint8_t>(0x30 + i)));
}
