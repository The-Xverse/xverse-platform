// T010: protected-PDU pipeline (E2E then SecOC on transmit; SecOC then E2E on receive), FR-011.
#include "check.hpp"

#include "xverse/xcom_vehicle/codec/canfd.hpp"
#include "xverse/xcom_vehicle/stack/protected_pdu.hpp"

#include <array>
#include <cstdint>

namespace {

namespace codec = xverse::xcom_vehicle::codec;
namespace stack = xverse::xcom_vehicle::stack;
using codec::E2EStatus;
using codec::SecOcStatus;

stack::ProtectedPduConfig p05_config(bool secoc) {
  stack::ProtectedPduConfig config{};
  config.e2e = stack::E2EProfile::p05;
  config.p05.data_id = 0x1234;
  config.p05.offset_bits = 64;  // after an 8-byte upper header, as in the SOME/IP use case
  config.p05.data_length_bits = 16 * 8;
  config.p05.max_delta_counter = 1;
  config.secoc = secoc;
  config.secoc_config.data_id = 0x0042;
  config.secoc_config.key = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16};
  return config;
}

stack::ProtectedPduConfig p11_can_config() {
  stack::ProtectedPduConfig config{};
  config.e2e = stack::E2EProfile::p11;
  config.p11.data_id = 0x123;
  config.p11.data_id_mode = codec::P11DataIdMode::nibble;
  config.p11.data_length_bits = 64;
  config.secoc = true;
  config.secoc_config.data_id = 0x0043;
  config.secoc_config.key = {16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1};
  return config;
}

using Pdu16 = std::array<std::uint8_t, 16>;
using Secured = std::array<std::uint8_t, 20>;

Secured send(stack::ProtectedPduTx& tx, std::uint8_t value) {
  Pdu16 authentic{};
  authentic[12] = value;
  Secured out{};
  const auto result = tx.protect(authentic, out);
  XCV_CHECK(result.ok);
  return out;
}

void e2e_and_secoc_pipeline() {
  const auto config = p05_config(true);
  XCV_CHECK(stack::protected_pdu_config_is_valid(config));
  XCV_CHECK_EQ(stack::protected_pdu_length(config, 16), 20U);
  stack::ProtectedPduTx tx(config);
  stack::ProtectedPduRx rx(config);

  auto first = send(tx, 0x11);
  auto result = rx.receive(first);
  XCV_CHECK(result.delivered);
  XCV_CHECK(result.secoc == SecOcStatus::ok && result.e2e == E2EStatus::ok);
  XCV_CHECK_EQ(result.authentic.size(), 16U);
  XCV_CHECK_EQ(result.authentic[12], 0x11U);

  // Replay: SecOC rejects first; the E2E state is not advanced.
  result = rx.receive(first);
  XCV_CHECK(!result.delivered && result.secoc == SecOcStatus::verification_failure && !result.e2e);
  XCV_CHECK(result.authentic.empty());

  // Corruption of the authentic part: SecOC rejects.
  auto second = send(tx, 0x22);
  auto corrupted = second;
  corrupted[13] ^= 0x04U;
  result = rx.receive(corrupted);
  XCV_CHECK(!result.delivered && result.secoc == SecOcStatus::verification_failure);

  // Freshness tamper.
  auto fresh = second;
  fresh[16] = static_cast<std::uint8_t>(fresh[16] + 3U);
  XCV_CHECK(rx.receive(fresh).secoc == SecOcStatus::verification_failure);

  // MAC tamper.
  auto mac = second;
  mac[19] ^= 0x80U;
  XCV_CHECK(rx.receive(mac).secoc == SecOcStatus::verification_failure);

  // Intact second PDU is delivered.
  result = rx.receive(second);
  XCV_CHECK(result.delivered && result.e2e == E2EStatus::ok);

  // Loss of one PDU: SecOC accepts (freshness newer), E2E reports wrong sequence.
  (void)send(tx, 0x33);
  auto fourth = send(tx, 0x44);
  result = rx.receive(fourth);
  XCV_CHECK(!result.delivered && result.secoc == SecOcStatus::ok &&
            result.e2e == E2EStatus::wrong_sequence);

  result = rx.no_new_data();
  XCV_CHECK(!result.delivered && result.e2e == E2EStatus::no_new_data);

  const auto& c = rx.counters();
  XCV_CHECK_EQ(c.rx_delivered, 2U);
  XCV_CHECK_EQ(c.rx_secoc_ok, 3U);
  XCV_CHECK_EQ(c.rx_secoc_verification_failure, 4U);
  XCV_CHECK_EQ(c.rx_e2e_ok, 2U);
  XCV_CHECK_EQ(c.rx_e2e_wrong_sequence, 1U);
  XCV_CHECK_EQ(c.rx_e2e_no_new_data, 1U);
  XCV_CHECK_EQ(c.rx_rejected, 5U);
  XCV_CHECK_EQ(tx.counters().tx_protected, 4U);
}

// RF-001: a loss of more than 255 PDUs resynchronizes SecOC (counted); E2E then reports the gap.
void secoc_resynchronization_counters() {
  const auto config = p05_config(true);
  stack::ProtectedPduTx tx(config);
  stack::ProtectedPduRx rx(config);
  XCV_CHECK(rx.receive(send(tx, 0x01)).delivered);
  Secured lost{};
  for (unsigned i = 0; i < 300U; ++i) {
    lost = send(tx, 0x02);
  }
  auto result = rx.receive(send(tx, 0x03));
  XCV_CHECK(!result.delivered && result.secoc == SecOcStatus::ok &&
            result.e2e == E2EStatus::wrong_sequence);  // P05 counter delta 301 > 1
  result = rx.receive(send(tx, 0x04));
  XCV_CHECK(result.delivered && result.e2e == E2EStatus::ok);
  result = rx.receive(lost);  // replay of a PDU lost before the resynchronization
  XCV_CHECK(!result.delivered && result.secoc == SecOcStatus::verification_failure);
  const auto& c = rx.counters();
  XCV_CHECK_EQ(c.rx_secoc_resynchronized, 1U);
  XCV_CHECK_EQ(c.rx_secoc_resync_exhausted, 1U);
  XCV_CHECK_EQ(c.rx_secoc_ok, 3U);
  XCV_CHECK_EQ(c.rx_delivered, 2U);
}

void e2e_only_pipeline() {
  const auto config = p05_config(false);
  stack::ProtectedPduTx tx(config);
  stack::ProtectedPduRx rx(config);
  Pdu16 authentic{};
  Pdu16 out{};
  XCV_CHECK(tx.protect(authentic, out).ok);
  XCV_CHECK(rx.receive(out).delivered);
  auto result = rx.receive(out);  // repetition
  XCV_CHECK(!result.delivered && result.e2e == E2EStatus::repeated && !result.secoc);
  Pdu16 next{};
  XCV_CHECK(tx.protect(authentic, next).ok);
  auto corrupted = next;
  corrupted[0] ^= 0x01U;  // inside the CRC-covered upper header
  result = rx.receive(corrupted);
  XCV_CHECK(!result.delivered && result.e2e == E2EStatus::error);

  // Wrong Data ID (masquerade).
  auto other = config;
  other.p05.data_id = 0x4321;
  stack::ProtectedPduTx masquerader(other);
  Pdu16 fake{};
  XCV_CHECK(masquerader.protect(authentic, fake).ok);
  result = rx.receive(fake);
  XCV_CHECK(!result.delivered && result.e2e == E2EStatus::error);

  // Wrong length: input error, rejected.
  result = rx.receive(std::span<const std::uint8_t>(next).first(15));
  XCV_CHECK(!result.delivered && result.e2e == E2EStatus::error);
  XCV_CHECK_EQ(rx.counters().rx_e2e_wrong_input, 1U);
  XCV_CHECK(rx.receive(next).delivered);

  // Output too small and invalid configuration fail on transmit.
  std::array<std::uint8_t, 15> small{};
  XCV_CHECK(!tx.protect(authentic, small).ok);
  auto invalid = config;
  invalid.p05.offset_bits = 7;
  stack::ProtectedPduTx bad(invalid);
  XCV_CHECK(!bad.protect(authentic, out).ok);
  XCV_CHECK_EQ(bad.counters().tx_failed, 1U);
}

void can_fd_frame_with_p11_and_secoc() {
  // 8-byte P11 (variant 11C) payload + 4-byte SecOC trailer = 12 bytes, a valid CAN FD length.
  const auto config = p11_can_config();
  stack::ProtectedPduTx tx(config);
  stack::ProtectedPduRx rx(config);
  bool all_ok = true;
  for (unsigned i = 0; i < 40U; ++i) {
    std::array<std::uint8_t, 8> signals{};
    signals[2] = static_cast<std::uint8_t>(i);
    codec::canfd::Frame frame{};
    frame.id = 0x123;
    frame.brs = true;
    const auto result = tx.protect(signals, frame.data);
    frame.length = static_cast<std::uint8_t>(result.length);
    all_ok = all_ok && result.ok && codec::canfd::frame_is_valid(frame) &&
             (frame.data[1] & 0x0FU) == i % 15U && (frame.data[1] >> 4U) == 0x1U;
    const auto received = rx.receive(frame.payload());
    all_ok = all_ok && received.delivered && received.authentic.size() == 8U &&
             received.authentic[2] == signals[2];
  }
  XCV_CHECK(all_ok);
  XCV_CHECK_EQ(rx.counters().rx_delivered, 40U);
}

}  // namespace

int xcv_suite_stack_protected_pdu() {
  xcv_test::begin("stack.protected_pdu");
  e2e_and_secoc_pipeline();
  secoc_resynchronization_counters();
  e2e_only_pipeline();
  can_fd_frame_with_p11_and_secoc();
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_stack_protected_pdu)
