// T030/T031 (spec US3 scenario 2): invalid bindings fail at preparation, before any socket is
// opened; descriptor claims beyond the implementation are refused; role violations are rejected.
// No network facility is required (SOME/IP receive-only activation binds loopback sockets only).
#include <gtest/gtest.h>

#include "provider_test_support.hpp"
#include "xverse/xcom_vehicle/providers/socketcan_fd_provider.hpp"
#include "xverse/xcom_vehicle/providers/someip_provider.hpp"

#include <array>
#include <memory>

namespace {

namespace prov = xverse::xcom_vehicle::providers;
namespace stack = xverse::xcom_vehicle::stack;
namespace codec = xverse::xcom_vehicle::codec;
using xverse::xcom::InteractionKind;
using xverse::xcom::ProviderOutcome;
using xverse::xcom::test::CoreStackFixture;

constexpr std::string_view kCanProvider = "provider.xcv.canfd.binding";

prov::CanFdRouteBinding can_binding(std::string_view route, std::uint8_t length) {
  return prov::CanFdRouteBinding{route, prov::RouteRole::transmit_receive, "xcvmissing0", 0x100U, false, true,
                                 true, length, {}};
}

std::unique_ptr<CoreStackFixture> fixture(std::string_view suffix, xverse::xcom::CommunicationProvider& provider,
                                          std::string_view provider_id, std::size_t max_payload,
                                          InteractionKind kind = InteractionKind::message_event) {
  return std::make_unique<CoreStackFixture>(kind, suffix, 1U, max_payload, false, &provider, nullptr, provider_id);
}

}  // namespace

TEST(XcvProviderBinding, DescriptorClaimsBeyondImplementationAreIncompatible) {
  std::array<prov::CanFdRouteBinding, 0> none{};
  const auto ok = xcvt::descriptor("provider.xcv.desc.ok", 64U);
  EXPECT_TRUE(prov::SocketCanFdProvider(ok, none).descriptor_compatible());
  const auto too_large = xcvt::descriptor("provider.xcv.desc.large", 65U);
  EXPECT_FALSE(prov::SocketCanFdProvider(too_large, none).descriptor_compatible());
  const auto services = xcvt::descriptor("provider.xcv.desc.svc", 64U, 4U, 8U, xverse::xcom::test::kAllInteractions);
  EXPECT_FALSE(prov::SocketCanFdProvider(services, none).descriptor_compatible());
  const auto reliable =
      xcvt::descriptor("provider.xcv.desc.rel", 64U, 4U, 8U, xcvt::kEventInteractions,
                       xverse::xcom::delivery_capability_bit(xverse::xcom::DeliveryCapability::reliable));
  EXPECT_FALSE(prov::SocketCanFdProvider(reliable, none).descriptor_compatible());
  const auto routes = xcvt::descriptor("provider.xcv.desc.routes", 64U, 17U);
  EXPECT_FALSE(prov::SocketCanFdProvider(routes, none).descriptor_compatible());
}

TEST(XcvProviderBinding, CanInvalidBindingsFailBeforeSockets) {
  stack::ProtectedPduConfig bad_e2e{};
  bad_e2e.e2e = stack::E2EProfile::p11;
  bad_e2e.p11.data_id = 0x123U;
  bad_e2e.p11.data_length_bits = 64U;  // frame below is 16 bytes: mismatch
  const std::array<prov::CanFdRouteBinding, 4> bindings{{
      can_binding("route.xcv.bind.small", 8U),
      can_binding("route.xcv.bind.length", 9U),  // not a CAN FD length
      prov::CanFdRouteBinding{"route.xcv.bind.e2e", prov::RouteRole::transmit_receive, "xcvmissing0", 0x101U,
                              false, true, true, 16U, bad_e2e},
      prov::CanFdRouteBinding{"route.xcv.bind.noif", prov::RouteRole::transmit_receive, nullptr, 0x102U, false,
                              true, true, 8U, {}},
  }};
  const auto desc = xcvt::descriptor(kCanProvider, 64U);
  prov::SocketCanFdProvider provider(desc, bindings);

  auto unknown = fixture("xcv.bind.unknown", provider, kCanProvider, 8U);
  ASSERT_TRUE(unknown->ready());
  EXPECT_EQ(unknown->prepare().outcome(), ProviderOutcome::route_mismatch);

  auto oversize = fixture("xcv.bind.small", provider, kCanProvider, 9U);
  ASSERT_TRUE(oversize->ready());
  EXPECT_EQ(oversize->prepare().outcome(), ProviderOutcome::payload_limit_exceeded);

  auto length = fixture("xcv.bind.length", provider, kCanProvider, 8U);
  EXPECT_EQ(length->prepare().outcome(), ProviderOutcome::invalid_descriptor);

  auto e2e = fixture("xcv.bind.e2e", provider, kCanProvider, 8U);
  EXPECT_EQ(e2e->prepare().outcome(), ProviderOutcome::invalid_descriptor);

  auto noif = fixture("xcv.bind.noif", provider, kCanProvider, 8U);
  EXPECT_EQ(noif->prepare().outcome(), ProviderOutcome::invalid_descriptor);

  EXPECT_EQ(provider.open_socket_count(), 0U);

  // A valid binding on a missing interface prepares, then fails activation without leaking sockets.
  auto missing = fixture("xcv.bind.small", provider, kCanProvider, 8U);
  EXPECT_EQ(missing->prepare_and_activate().outcome(), ProviderOutcome::interrupted_resource);
  EXPECT_EQ(provider.open_socket_count(), 0U);
  const auto state = missing->route_state();
  ASSERT_TRUE(state.has_value());
  EXPECT_EQ(state.value()->state(), xverse::xcom::ProviderRouteState::prepared);
}

namespace {

prov::SomeIpNodeConfig node(std::array<std::uint8_t, 4> address, std::uint16_t port) {
  prov::SomeIpNodeConfig config{};
  config.unicast_address = address;
  config.sd_multicast = {{239, 255, 26, 11}, port};
  return config;
}

prov::SomeIpRouteBinding someip_binding(std::string_view route, prov::RouteRole role,
                                        stack::ServiceIdentity service, std::uint16_t service_port,
                                        std::uint16_t event_port, std::uint16_t length) {
  return prov::SomeIpRouteBinding{route, role, service, 1U, 0x8001U, {{127, 0, 0, 1}, service_port},
                                  {{127, 0, 0, 1}, event_port}, length, {}};
}

}  // namespace

TEST(XcvProviderBinding, SomeIpInvalidBindingsFailBeforeSockets) {
  constexpr std::string_view kId = "provider.xcv.someip.binding";
  const std::array<prov::SomeIpRouteBinding, 5> bindings{{
      someip_binding("route.xcv.sbind.wild", prov::RouteRole::transmit, {0x2000U, 0xFFFFU, 1U, 0U}, 30711, 0, 8U),
      someip_binding("route.xcv.sbind.a", prov::RouteRole::transmit, {0x2001U, 1U, 1U, 0U}, 30712, 0, 8U),
      someip_binding("route.xcv.sbind.b", prov::RouteRole::transmit, {0x2001U, 1U, 1U, 0U}, 30713, 0, 8U),
      someip_binding("route.xcv.sbind.rx", prov::RouteRole::receive, {0x2002U, 1U, 1U, 0U}, 0, 30714, 8U),
      someip_binding("route.xcv.sbind.zero", prov::RouteRole::receive, {0x2003U, 1U, 1U, 0U}, 0, 0, 8U),
  }};
  const auto desc = xcvt::descriptor(kId, 1024U);
  prov::SomeIpProvider provider(desc, node({127, 0, 0, 1}, 30710), bindings);

  // Wildcard instance on a provided service.
  EXPECT_EQ(fixture("xcv.sbind.wild", provider, kId, 8U)->prepare().outcome(), ProviderOutcome::invalid_descriptor);
  // Two routes of one provided service with different service endpoints.
  EXPECT_EQ(fixture("xcv.sbind.a", provider, kId, 8U)->prepare().outcome(), ProviderOutcome::invalid_descriptor);
  // Missing event endpoint.
  EXPECT_EQ(fixture("xcv.sbind.zero", provider, kId, 8U)->prepare().outcome(), ProviderOutcome::invalid_descriptor);
  // Payload bound above the binding.
  EXPECT_EQ(fixture("xcv.sbind.rx", provider, kId, 9U)->prepare().outcome(), ProviderOutcome::payload_limit_exceeded);
  EXPECT_EQ(provider.open_socket_count(), 0U);

  // Receive-only route: activation opens SD and event sockets; submit is rejected by role.
  auto rx = fixture("xcv.sbind.rx", provider, kId, 8U);
  ASSERT_EQ(rx->prepare_and_activate().outcome(), ProviderOutcome::prepared);
  EXPECT_EQ(provider.open_socket_count(), 3U);
  const auto item = xcvt::make_item(*rx, 1U, std::vector<std::uint8_t>(8U, 0x11U));
  ASSERT_TRUE(item.has_value());
  EXPECT_EQ(rx->submit(*item.value()).outcome(), ProviderOutcome::unsupported_interaction);
  EXPECT_EQ(rx->receive().outcome(), ProviderOutcome::queue_empty);
  EXPECT_EQ(rx->drain().outcome(), ProviderOutcome::draining);
  EXPECT_EQ(rx->close().outcome(), ProviderOutcome::closed);
  EXPECT_EQ(provider.open_socket_count(), 0U);

  // Invalid node configuration invalidates every binding.
  prov::SomeIpProvider no_node(desc, node({0, 0, 0, 0}, 30710), bindings);
  EXPECT_EQ(fixture("xcv.sbind.rx", no_node, kId, 8U)->prepare().outcome(), ProviderOutcome::invalid_descriptor);
}

TEST(XcvProviderBinding, MethodInteractionsAreNotBound) {
  constexpr std::string_view kId = "provider.xcv.someip.methods";
  const std::array<prov::SomeIpRouteBinding, 1> bindings{
      {someip_binding("route.xcv.sbind.method", prov::RouteRole::receive, {0x2004U, 1U, 1U, 0U}, 0, 30715, 8U)}};
  const auto desc = xcvt::descriptor(kId, 1024U);
  prov::SomeIpProvider provider(desc, node({127, 0, 0, 1}, 30710), bindings);
  auto request = fixture("xcv.sbind.method", provider, kId, 8U, InteractionKind::service_request);
  ASSERT_TRUE(request->ready());
  EXPECT_EQ(request->prepare().outcome(), ProviderOutcome::unsupported_interaction);
}

TEST(XcvProviderBinding, ItemPayloadMustMatchAuthenticLength) {
  constexpr std::string_view kId = "provider.xcv.someip.length";
  const std::array<prov::SomeIpRouteBinding, 1> bindings{
      {someip_binding("route.xcv.sbind.len", prov::RouteRole::transmit, {0x2005U, 1U, 1U, 0U}, 30716, 0, 8U)}};
  const auto desc = xcvt::descriptor(kId, 1024U);
  prov::SomeIpProvider provider(desc, node({127, 0, 0, 1}, 30717), bindings);
  auto tx = fixture("xcv.sbind.len", provider, kId, 8U);
  ASSERT_EQ(tx->prepare_and_activate().outcome(), ProviderOutcome::prepared);
  const auto short_item = xcvt::make_item(*tx, 1U, std::vector<std::uint8_t>(7U, 0U));
  ASSERT_TRUE(short_item.has_value());
  EXPECT_EQ(tx->submit(*short_item.value()).outcome(), ProviderOutcome::item_mismatch);
  const auto exact = xcvt::make_item(*tx, 2U, std::vector<std::uint8_t>(8U, 0U));
  // No subscriber: accepted and sent to zero subscribers (SOME/IP events are fire-and-forget),
  // counted separately from transmitted PDUs (RF-012).
  EXPECT_EQ(tx->submit(*exact.value()).outcome(), ProviderOutcome::accepted);
  EXPECT_EQ(tx->receive().outcome(), ProviderOutcome::unsupported_interaction);
  const auto counters = provider.counters("route.xcv.sbind.len");
  ASSERT_TRUE(counters.has_value());
  EXPECT_EQ(counters->submitted, 1U);
  EXPECT_EQ(counters->tx_no_subscribers, 1U);
  EXPECT_EQ(counters->transmitted, 0U);
  EXPECT_EQ(counters->tx_failures, 0U);
}

// RF-008: the v0.1 SomeIpProvider protects the payload only. A header-inclusive (PRS-scope) E2E
// entry, whose DataLength includes the 64 SOME/IP header bits, is rejected before any socket.
TEST(XcvProviderBinding, HeaderInclusiveE2EScopeIsRejected) {
  constexpr std::string_view kId = "provider.xcv.someip.scope";
  stack::ProtectedPduConfig header_inclusive{};
  header_inclusive.e2e = stack::E2EProfile::p05;
  header_inclusive.p05.data_id = 0x0300U;
  header_inclusive.p05.offset_bits = 64;                // PRS: first payload bit
  header_inclusive.p05.data_length_bits = 64U + 8U * 8U;  // header bits + 8 payload bytes
  stack::ProtectedPduConfig payload = header_inclusive;
  payload.p05.offset_bits = 0;
  payload.p05.data_length_bits = 8U * 8U;
  auto prs = someip_binding("route.xcv.sbind.prs", prov::RouteRole::transmit, {0x2006U, 1U, 1U, 0U}, 30718, 0, 8U);
  prs.protection = header_inclusive;
  auto own = someip_binding("route.xcv.sbind.pay", prov::RouteRole::transmit, {0x2007U, 1U, 1U, 0U}, 30719, 0, 8U);
  own.protection = payload;
  const std::array<prov::SomeIpRouteBinding, 2> bindings{{prs, own}};
  const auto desc = xcvt::descriptor(kId, 1024U);
  prov::SomeIpProvider provider(desc, node({127, 0, 0, 1}, 30720), bindings);
  EXPECT_EQ(fixture("xcv.sbind.prs", provider, kId, 8U)->prepare().outcome(), ProviderOutcome::invalid_descriptor);
  EXPECT_EQ(provider.open_socket_count(), 0U);
  EXPECT_EQ(fixture("xcv.sbind.pay", provider, kId, 8U)->prepare().outcome(), ProviderOutcome::prepared);
}
