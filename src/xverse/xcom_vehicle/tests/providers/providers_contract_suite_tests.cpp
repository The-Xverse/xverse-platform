// T030/T031: the unchanged accepted X-COM ProviderContractSuite (tests/xcom/contract_suites,
// T033 of capability 007) run against SocketCanFdProvider and SomeIpProvider through new
// ProviderSubject adapters. Both use role transmit_receive so that submit/receive on one route
// travel through the real protocol: SocketCAN loopback on a vcan interface, and SOME/IP-SD
// discovery plus unicast UDP events on the loopback interface.
#include <gtest/gtest.h>

#include "provider_contract_suite.hpp"
#include "provider_test_support.hpp"
#include "xverse/xcom_vehicle/providers/socketcan_fd_provider.hpp"
#include "xverse/xcom_vehicle/providers/someip_provider.hpp"

#include <array>
#include <type_traits>

namespace {

namespace prov = xverse::xcom_vehicle::providers;
namespace stack = xverse::xcom_vehicle::stack;
using xverse::xcom::CommunicationProvider;
using xverse::xcom::ProviderDescriptor;
using xverse::xcom::contract_suites::ProviderContractSuite;
using xverse::xcom::contract_suites::ProviderSubject;
using xverse::xcom::contract_suites::SuiteReport;

static_assert(std::is_base_of_v<CommunicationProvider, prov::SocketCanFdProvider>);
static_assert(std::is_base_of_v<CommunicationProvider, prov::SomeIpProvider>);

class CanSubject final : public ProviderSubject {
 public:
  CanSubject()
      : descriptor_(xcvt::descriptor("provider.xcv.canfd.suite", 64U)),
        bindings_{{prov::CanFdRouteBinding{"route.xcv.canfd.suite", prov::RouteRole::transmit_receive,
                                           xcvt::can_interface(), 0x321U, false, true, true, 1U, {}}}},
        provider_(descriptor_, bindings_) {}
  CommunicationProvider& provider() noexcept override { return provider_; }
  prov::SocketCanFdProvider& can() noexcept { return provider_; }

 private:
  ProviderDescriptor descriptor_;
  std::array<prov::CanFdRouteBinding, 1> bindings_;
  prov::SocketCanFdProvider provider_;
};

prov::SomeIpNodeConfig suite_node() {
  prov::SomeIpNodeConfig node{};
  node.unicast_address = {127, 0, 0, 1};
  node.sd_multicast = {{239, 255, 26, 10}, 30690};
  node.timing.initial_delay_min_ms = 0;
  node.timing.initial_delay_max_ms = 0;
  node.timing.repetitions_base_delay_ms = 10;
  node.timing.repetitions_max = 2;
  node.timing.cyclic_offer_delay_ms = 200;
  node.activation_wait_ms = 3000;
  return node;
}

class SomeIpSubject final : public ProviderSubject {
 public:
  SomeIpSubject()
      : descriptor_(xcvt::descriptor("provider.xcv.someip.suite", 1024U)),
        bindings_{{prov::SomeIpRouteBinding{"route.xcv.someip.suite", prov::RouteRole::transmit_receive,
                                            stack::ServiceIdentity{0x1234U, 0x0001U, 1U, 0U}, 0x0001U, 0x8001U,
                                            {{127, 0, 0, 1}, 30691}, {{127, 0, 0, 1}, 30692}, 1U, {}}}},
        provider_(descriptor_, suite_node(), bindings_) {}
  CommunicationProvider& provider() noexcept override { return provider_; }
  prov::SomeIpProvider& someip() noexcept { return provider_; }

 private:
  ProviderDescriptor descriptor_;
  std::array<prov::SomeIpRouteBinding, 1> bindings_;
  prov::SomeIpProvider provider_;
};

void print(const SuiteReport& report) {
  for (const auto& check : report.checks()) {
    std::printf("  %s %s %s\n", check.id.c_str(), check.passed ? "PASS" : "FAIL", check.detail.c_str());
  }
}

}  // namespace

TEST(XcvProviderContractSuite, SocketCanFdProviderPassesReusedSuite) {
  if (!xcvt::can_available()) {
    GTEST_SKIP() << "CAN interface " << xcvt::can_interface() << " not present (run inside the vcan container)";
  }
  auto subject = std::make_unique<CanSubject>();
  const SuiteReport report = ProviderContractSuite::run(*subject, "xcv.canfd.suite");
  print(report);
  EXPECT_TRUE(report.ok()) << report.failure_detail();
  EXPECT_EQ(report.checks().size(), 13U);
  const auto counters = subject->can().counters("route.xcv.canfd.suite");
  ASSERT_TRUE(counters.has_value());
  EXPECT_EQ(counters->transmitted, 1U);
  EXPECT_EQ(counters->loop_matched, 1U);
  EXPECT_EQ(counters->items_received, 1U);
  EXPECT_EQ(subject->can().open_socket_count(), 0U);  // close released the sockets
}

TEST(XcvProviderContractSuite, SomeIpProviderPassesReusedSuite) {
  auto subject = std::make_unique<SomeIpSubject>();
  const SuiteReport report = ProviderContractSuite::run(*subject, "xcv.someip.suite");
  print(report);
  EXPECT_TRUE(report.ok()) << report.failure_detail();
  EXPECT_EQ(report.checks().size(), 13U);
  const auto counters = subject->someip().counters("route.xcv.someip.suite");
  ASSERT_TRUE(counters.has_value());
  EXPECT_EQ(counters->transmitted, 1U);
  EXPECT_EQ(counters->loop_matched, 1U);
  EXPECT_EQ(counters->items_received, 1U);
  EXPECT_EQ(subject->someip().open_socket_count(), 0U);
}
