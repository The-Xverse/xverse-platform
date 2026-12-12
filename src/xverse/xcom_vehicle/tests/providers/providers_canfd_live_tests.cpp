// T030 live tests on a vcan interface (XCV_CAN_IF, default vcan0; skipped when absent): two X-COM
// nodes (separate compositions and lifecycles) exchange items through SocketCanFdProvider with
// AUTOSAR E2E Profile 11 and SecOC Profile 1 (spec US1/US3); recorded frames are re-injected with
// faults through a raw SocketCAN port (corruption, loss, repetition, sequence, masquerade/replay),
// and an item submitted in a child process is received in the parent (FR-009, FR-011).
#include <gtest/gtest.h>

#include "provider_test_support.hpp"
#include "xverse/xcom_vehicle/posix/socketcan_port.hpp"
#include "xverse/xcom_vehicle/providers/socketcan_fd_provider.hpp"

#include <array>
#include <memory>
#include <poll.h>
#include <sys/wait.h>
#include <unistd.h>

namespace {

namespace prov = xverse::xcom_vehicle::providers;
namespace stack = xverse::xcom_vehicle::stack;
namespace codec = xverse::xcom_vehicle::codec;
namespace posix = xverse::xcom_vehicle::posix;
using xverse::xcom::InteractionKind;
using xverse::xcom::OriginKind;
using xverse::xcom::ProviderOutcome;
using xverse::xcom::test::CoreStackFixture;

constexpr std::string_view kProviderId = "provider.xcv.canfd.live";
constexpr codec::Aes128Key kKey = {0x2b, 0x7e, 0x15, 0x16, 0x28, 0xae, 0xd2, 0xa6,
                                   0xab, 0xf7, 0x15, 0x88, 0x09, 0xcf, 0x4f, 0x3c};

// 16-byte CAN FD frame: 12-byte Authentic PDU with E2E P11 (NIBBLE, CRC byte 0, counter bits 8..11,
// nibble bits 12..15) followed by the SecOC Profile 1 trailer.
stack::ProtectedPduConfig protection(std::uint16_t e2e_data_id, bool secoc, std::uint8_t authentic_bytes,
                                     std::uint8_t max_delta, const codec::Aes128Key& key = kKey) {
  stack::ProtectedPduConfig config{};
  config.e2e = stack::E2EProfile::p11;
  config.p11.data_id = e2e_data_id;
  config.p11.data_id_mode = codec::P11DataIdMode::nibble;
  config.p11.crc_offset_bits = 0;
  config.p11.counter_offset_bits = 8;
  config.p11.data_id_nibble_offset_bits = 12;
  config.p11.data_length_bits = static_cast<std::uint16_t>(authentic_bytes * 8U);
  config.p11.max_delta_counter = max_delta;
  config.secoc = secoc;
  config.secoc_config.data_id = 0x0102U;
  config.secoc_config.freshness_value_bits = 64;
  config.secoc_config.key = key;
  return config;
}

prov::CanFdRouteBinding binding(std::string_view route, prov::RouteRole role, std::uint32_t id,
                                std::uint8_t length, const stack::ProtectedPduConfig& config) {
  return prov::CanFdRouteBinding{route, role, xcvt::can_interface(), id, false, true, true, length, config};
}

/// One X-COM node: provider + composition/lifecycle fixture for one route.
struct Node {
  Node(std::string_view suffix, const prov::CanFdRouteBinding& entry, std::size_t queue = 8U)
      : desc(xcvt::descriptor(kProviderId, 64U)), table{{entry}}, provider(desc, table) {
    fixture = std::make_unique<CoreStackFixture>(InteractionKind::message_event, suffix, queue,
                                                 entry.frame_length - (entry.protection.secoc ? 4U : 0U), false,
                                                 &provider, nullptr, kProviderId);
  }
  xverse::xcom::ProviderDescriptor desc;
  std::array<prov::CanFdRouteBinding, 1> table;
  prov::SocketCanFdProvider provider;
  std::unique_ptr<CoreStackFixture> fixture;
};

std::vector<std::uint8_t> authentic(std::uint8_t seed, std::size_t length) {
  std::vector<std::uint8_t> data(length, 0U);
  for (std::size_t i = 2; i < length; ++i) data[i] = static_cast<std::uint8_t>(seed + i);  // bytes 0..1: E2E
  return data;
}

bool capture(posix::SocketCanFdPort& port, codec::canfd::Frame& frame) {
  pollfd entry{port.fd(), POLLIN, 0};
  return ::poll(&entry, 1, 1000) == 1 && port.try_receive(frame);
}

}  // namespace

class XcvCanFdLive : public ::testing::Test {
 protected:
  void SetUp() override {
    if (!xcvt::can_available()) {
      GTEST_SKIP() << "CAN interface " << xcvt::can_interface() << " not present (run inside the vcan container)";
    }
  }
};

TEST_F(XcvCanFdLive, ProtectedItemsCrossNodes) {
  const auto config = protection(0x123U, true, 12U, 1U);
  Node tx("xcv.can.live.a", binding("route.xcv.can.live.a", prov::RouteRole::transmit, 0x210U, 16U, config));
  Node rx("xcv.can.live.a", binding("route.xcv.can.live.a", prov::RouteRole::receive, 0x210U, 16U, config));
  ASSERT_TRUE(rx.fixture->prepare_and_activate().has_value());
  ASSERT_TRUE(tx.fixture->prepare_and_activate().has_value());
  posix::SocketCanFdPort sniffer;
  ASSERT_TRUE(sniffer.open(xcvt::can_interface()));
  ASSERT_TRUE(sniffer.set_receive_filter(0x210U, false));

  for (unsigned i = 0; i < 5U; ++i) {
    const auto item = xcvt::make_item(*tx.fixture, i + 1U, authentic(static_cast<std::uint8_t>(i), 12U));
    ASSERT_TRUE(item.has_value());
    EXPECT_EQ(tx.fixture->submit(*item.value()).outcome(), ProviderOutcome::accepted);
  }
  std::vector<OriginKind> origins;
  const auto items = xcvt::receive_items(*rx.fixture, 5U, 2000, {}, &origins);
  ASSERT_EQ(items.size(), 5U);
  for (unsigned i = 0; i < 5U; ++i) {
    EXPECT_EQ(items[i], authentic(static_cast<std::uint8_t>(i), 12U)) << "item " << i;
    EXPECT_EQ(origins[i], OriginKind::provider_generated);
  }
  // Wire format: 16-byte FD frame with BRS; P11 nibble and SecOC trailer present.
  codec::canfd::Frame frame{};
  ASSERT_TRUE(capture(sniffer, frame));
  EXPECT_TRUE(frame.fd);
  EXPECT_TRUE(frame.brs);
  EXPECT_EQ(frame.length, 16U);
  EXPECT_EQ(frame.data[1] & 0xF0U, 0x10U);  // high nibble of Data ID 0x123 (nibble mode)
  EXPECT_EQ(frame.data[12], 0x01U);         // truncated freshness of the first PDU
  const auto counters = rx.provider.counters("route.xcv.can.live.a");
  ASSERT_TRUE(counters.has_value());
  EXPECT_EQ(counters->rx_protection.rx_delivered, 5U);
  EXPECT_EQ(counters->rx_rejected, 0U);
  EXPECT_EQ(tx.fixture->receive().outcome(), ProviderOutcome::unsupported_interaction);
}

TEST_F(XcvCanFdLive, E2EFaultClassesAreDetectedAndNotDelivered) {
  // E2E only, MaxDeltaCounter 2, so that one lost frame is ok_some_lost.
  const auto config = protection(0x234U, false, 8U, 2U);
  Node tx("xcv.can.live.b", binding("route.xcv.can.live.b", prov::RouteRole::transmit, 0x220U, 8U, config));
  Node rx("xcv.can.live.b", binding("route.xcv.can.live.b", prov::RouteRole::receive, 0x220U, 8U, config));
  ASSERT_TRUE(tx.fixture->prepare_and_activate().has_value());
  posix::SocketCanFdPort recorder;
  ASSERT_TRUE(recorder.open(xcvt::can_interface()));
  ASSERT_TRUE(recorder.set_receive_filter(0x220U, false));
  // Record counters 0..3 while the receiver is not active.
  std::array<codec::canfd::Frame, 4> recorded{};
  for (unsigned i = 0; i < 4U; ++i) {
    const auto item = xcvt::make_item(*tx.fixture, i + 1U, authentic(static_cast<std::uint8_t>(0x40 + i), 8U));
    ASSERT_EQ(tx.fixture->submit(*item.value()).outcome(), ProviderOutcome::accepted);
    ASSERT_TRUE(capture(recorder, recorded[i]));
  }
  ASSERT_TRUE(rx.fixture->prepare_and_activate().has_value());
  posix::SocketCanFdPort injector;
  ASSERT_TRUE(injector.open(xcvt::can_interface()));
  auto corrupted = recorded[3];
  corrupted.data[5] ^= 0x01U;
  // c0 ok, c2 ok_some_lost (c1 lost), c2 repeated, c3' error (corruption), c3 ok, c0 wrong_sequence.
  for (const auto* frame : {&recorded[0], &recorded[2], &recorded[2], &corrupted, &recorded[3], &recorded[0]}) {
    ASSERT_TRUE(injector.send(*frame));
  }
  const auto items = xcvt::receive_items(*rx.fixture, 3U, 1000, {});
  ASSERT_EQ(items.size(), 3U);  // c0, c2, c3 only
  EXPECT_EQ(items[0], authentic(0x40, 8U));
  EXPECT_EQ(items[1], authentic(0x42, 8U));
  EXPECT_EQ(items[2], authentic(0x43, 8U));
  EXPECT_EQ(rx.fixture->receive().outcome(), ProviderOutcome::queue_empty);
  const auto counters = rx.provider.counters("route.xcv.can.live.b");
  ASSERT_TRUE(counters.has_value());
  const auto& p = counters->rx_protection;
  EXPECT_EQ(p.rx_e2e_ok, 2U);
  EXPECT_EQ(p.rx_e2e_ok_some_lost, 1U);
  EXPECT_EQ(p.rx_e2e_repeated, 1U);
  EXPECT_EQ(p.rx_e2e_error, 1U);
  EXPECT_EQ(p.rx_e2e_wrong_sequence, 1U);
  EXPECT_EQ(p.rx_delivered, 3U);
  EXPECT_EQ(counters->rx_rejected, 3U);

  // Masquerade: same identifier, different E2E Data ID.
  const auto other = protection(0x235U, false, 8U, 2U);
  Node intruder("xcv.can.live.b", binding("route.xcv.can.live.b", prov::RouteRole::transmit, 0x220U, 8U, other));
  ASSERT_TRUE(intruder.fixture->prepare_and_activate().has_value());
  const auto fake = xcvt::make_item(*intruder.fixture, 9U, authentic(0x50, 8U));
  ASSERT_EQ(intruder.fixture->submit(*fake.value()).outcome(), ProviderOutcome::accepted);
  EXPECT_TRUE(xcvt::receive_items(*rx.fixture, 1U, 300, {}).empty());
  EXPECT_EQ(rx.provider.counters("route.xcv.can.live.b")->rx_protection.rx_e2e_error, 2U);

  // Wrong frame length on the bound identifier is malformed.
  codec::canfd::Frame short_frame = recorded[0];
  short_frame.length = 7U;
  ASSERT_TRUE(injector.send(short_frame));
  EXPECT_TRUE(xcvt::receive_items(*rx.fixture, 1U, 200, {}).empty());
  EXPECT_EQ(rx.provider.counters("route.xcv.can.live.b")->rx_malformed, 1U);
}

TEST_F(XcvCanFdLive, SecOcRejectsReplayTamperingAndWrongKey) {
  const auto config = protection(0x345U, true, 12U, 3U);
  Node tx("xcv.can.live.c", binding("route.xcv.can.live.c", prov::RouteRole::transmit, 0x230U, 16U, config));
  Node rx("xcv.can.live.c", binding("route.xcv.can.live.c", prov::RouteRole::receive, 0x230U, 16U, config));
  ASSERT_TRUE(tx.fixture->prepare_and_activate().has_value());
  posix::SocketCanFdPort recorder;
  ASSERT_TRUE(recorder.open(xcvt::can_interface()));
  ASSERT_TRUE(recorder.set_receive_filter(0x230U, false));
  std::array<codec::canfd::Frame, 2> recorded{};
  for (unsigned i = 0; i < 2U; ++i) {
    const auto item = xcvt::make_item(*tx.fixture, i + 1U, authentic(static_cast<std::uint8_t>(0x60 + i), 12U));
    ASSERT_EQ(tx.fixture->submit(*item.value()).outcome(), ProviderOutcome::accepted);
    ASSERT_TRUE(capture(recorder, recorded[i]));
  }
  ASSERT_TRUE(rx.fixture->prepare_and_activate().has_value());
  posix::SocketCanFdPort injector;
  ASSERT_TRUE(injector.open(xcvt::can_interface()));
  auto tampered = recorded[1];
  tampered.data[4] ^= 0x80U;  // authentic data
  auto bad_mac = recorded[1];
  bad_mac.data[15] ^= 0x01U;  // truncated MAC
  // f1 ok, f1 replay rejected, f2 tampered rejected, f2 bad MAC rejected, f2 ok.
  for (const auto* frame : {&recorded[0], &recorded[0], &tampered, &bad_mac, &recorded[1]}) {
    ASSERT_TRUE(injector.send(*frame));
  }
  const auto items = xcvt::receive_items(*rx.fixture, 2U, 1000, {});
  ASSERT_EQ(items.size(), 2U);
  EXPECT_EQ(items[0], authentic(0x60, 12U));
  EXPECT_EQ(items[1], authentic(0x61, 12U));
  auto counters = rx.provider.counters("route.xcv.can.live.c");
  EXPECT_EQ(counters->rx_protection.rx_secoc_ok, 2U);
  EXPECT_EQ(counters->rx_protection.rx_secoc_verification_failure, 3U);
  EXPECT_EQ(counters->rx_protection.rx_e2e_error + counters->rx_protection.rx_e2e_repeated, 0U);

  // Wrong key (masquerade with valid E2E).
  auto other_key = kKey;
  other_key[0] ^= 0x01U;
  Node intruder("xcv.can.live.c",
                binding("route.xcv.can.live.c", prov::RouteRole::transmit, 0x230U, 16U,
                        protection(0x345U, true, 12U, 3U, other_key)));
  ASSERT_TRUE(intruder.fixture->prepare_and_activate().has_value());
  const auto fake = xcvt::make_item(*intruder.fixture, 7U, authentic(0x70, 12U));
  ASSERT_EQ(intruder.fixture->submit(*fake.value()).outcome(), ProviderOutcome::accepted);
  EXPECT_TRUE(xcvt::receive_items(*rx.fixture, 1U, 300, {}).empty());
  counters = rx.provider.counters("route.xcv.can.live.c");
  EXPECT_EQ(counters->rx_protection.rx_secoc_verification_failure, 4U);
  EXPECT_EQ(counters->rx_rejected, 4U);
}

TEST_F(XcvCanFdLive, ItemFromAnotherProcessIsReceived) {
  const auto config = protection(0x456U, true, 12U, 1U);
  const auto rx_entry = binding("route.xcv.can.live.d", prov::RouteRole::receive, 0x240U, 16U, config);
  Node rx("xcv.can.live.d", rx_entry);
  ASSERT_TRUE(rx.fixture->prepare_and_activate().has_value());
  const pid_t child = ::fork();
  ASSERT_GE(child, 0);
  if (child == 0) {
    Node tx("xcv.can.live.d", binding("route.xcv.can.live.d", prov::RouteRole::transmit, 0x240U, 16U, config));
    int status = tx.fixture->prepare_and_activate().has_value() ? 0 : 2;
    for (unsigned i = 0; status == 0 && i < 3U; ++i) {
      const auto item = xcvt::make_item(*tx.fixture, i + 1U, authentic(static_cast<std::uint8_t>(0x80 + i), 12U));
      if (!item.has_value() || tx.fixture->submit(*item.value()).outcome() != ProviderOutcome::accepted) status = 3;
    }
    ::_exit(status);
  }
  const auto items = xcvt::receive_items(*rx.fixture, 3U, 3000, {});
  int status = -1;
  ASSERT_EQ(::waitpid(child, &status, 0), child);
  ASSERT_TRUE(WIFEXITED(status));
  EXPECT_EQ(WEXITSTATUS(status), 0);
  ASSERT_EQ(items.size(), 3U);
  for (unsigned i = 0; i < 3U; ++i) EXPECT_EQ(items[i], authentic(static_cast<std::uint8_t>(0x80 + i), 12U));
  std::printf("received %zu items from child process %d over %s\n", items.size(), static_cast<int>(child),
              xcvt::can_interface());
}
