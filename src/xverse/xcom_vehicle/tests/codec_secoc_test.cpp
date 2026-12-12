// T006: SecOC Profile 1 transmit/receive, freshness reconstruction and replay rejection (FR-007).
#include "check.hpp"

#include "xverse/xcom_vehicle/codec/secoc.hpp"

#include <array>
#include <cstdint>

namespace {

namespace codec = xverse::xcom_vehicle::codec;
using codec::SecOcStatus;

codec::SecOcProfile1Config make_config(std::uint8_t fv_bits = 64, std::uint8_t attempts = 0,
                                       std::uint8_t resync = codec::kSecOcDefaultResyncWindows) {
  codec::SecOcProfile1Config config{};
  config.data_id = 0x0102U;
  config.freshness_value_bits = fv_bits;
  config.verify_attempts = attempts;
  config.resync_windows = resync;
  config.key = {0x2b, 0x7e, 0x15, 0x16, 0x28, 0xae, 0xd2, 0xa6,
                0xab, 0xf7, 0x15, 0x88, 0x09, 0xcf, 0x4f, 0x3c};
  return config;
}

constexpr std::array<std::uint8_t, 4> kAuthentic = {0xde, 0xad, 0xbe, 0xef};

void known_answers() {
  // DataToAuthenticator = 0102 | deadbeef | 0000000000000001 ; CMAC computed independently with
  // `openssl dgst -mac CMAC` = bcc79ed20ba751254eb5c4d75e332d0c (evidence/slice-a/vectors.md).
  {
    codec::SecOcProfile1Tx tx(make_config(), 1U);
    std::array<std::uint8_t, 8> secured{};
    const auto result = tx.protect(kAuthentic, secured);
    XCV_CHECK(result.status == SecOcStatus::ok);
    XCV_CHECK_EQ(result.secured_length, 8U);
    const std::array<std::uint8_t, 8> expected = {0xde, 0xad, 0xbe, 0xef, 0x01, 0xbc, 0xc7, 0x9e};
    XCV_CHECK_BYTES(secured, expected);
    XCV_CHECK_EQ(tx.next_freshness(), 2U);
  }
  // 8-bit full freshness: DataToAuthenticator = 0102 | deadbeef | 01 -> e0537849...
  {
    codec::SecOcProfile1Tx tx(make_config(8), 1U);
    std::array<std::uint8_t, 8> secured{};
    XCV_CHECK(tx.protect(kAuthentic, secured).status == SecOcStatus::ok);
    const std::array<std::uint8_t, 8> expected = {0xde, 0xad, 0xbe, 0xef, 0x01, 0xe0, 0x53, 0x78};
    XCV_CHECK_BYTES(secured, expected);
  }
  // Receiver reconstructs freshness 0x102 from last accepted 0x0F0 and truncated 0x02.
  {
    codec::SecOcProfile1Rx rx(make_config(), 0x0F0U);
    const std::array<std::uint8_t, 8> secured = {0xde, 0xad, 0xbe, 0xef, 0x02, 0xd1, 0xba, 0xb0};
    const auto result = rx.verify(secured);
    XCV_CHECK(result.status == SecOcStatus::ok);
    XCV_CHECK_EQ(result.freshness_value, 0x102U);
    XCV_CHECK_EQ(result.authentic_length, 4U);
  }
}

void round_trip_across_truncation_wrap() {
  codec::SecOcProfile1Tx tx(make_config());
  codec::SecOcProfile1Rx rx(make_config());
  bool all_ok = true;
  for (unsigned i = 0; i < 700U; ++i) {
    std::array<std::uint8_t, 12> secured{};
    std::array<std::uint8_t, 8> authentic{};
    authentic[0] = static_cast<std::uint8_t>(i);
    const auto sent = tx.protect(authentic, secured);
    const auto received = rx.verify(std::span<const std::uint8_t>(secured.data(), sent.secured_length));
    all_ok = all_ok && sent.status == SecOcStatus::ok && received.status == SecOcStatus::ok &&
             received.freshness_value == i + 1U && received.authentic_length == 8U &&
             secured[0] == authentic[0];
  }
  XCV_CHECK(all_ok);
  XCV_CHECK_EQ(rx.last_accepted(), 700U);
}

void tampering_and_replay() {
  codec::SecOcProfile1Tx tx(make_config());
  codec::SecOcProfile1Rx rx(make_config());
  std::array<std::uint8_t, 8> first{};
  std::array<std::uint8_t, 8> second{};
  XCV_CHECK(tx.protect(kAuthentic, first).status == SecOcStatus::ok);
  XCV_CHECK(tx.protect(kAuthentic, second).status == SecOcStatus::ok);
  XCV_CHECK(rx.verify(first).status == SecOcStatus::ok);

  auto mac_tampered = second;
  mac_tampered[7] ^= 0x01U;
  XCV_CHECK(rx.verify(mac_tampered).status == SecOcStatus::verification_failure);
  XCV_CHECK_EQ(rx.last_accepted(), 1U);

  auto fv_tampered = second;
  fv_tampered[4] = static_cast<std::uint8_t>(fv_tampered[4] + 1U);
  XCV_CHECK(rx.verify(fv_tampered).status == SecOcStatus::verification_failure);

  auto payload_tampered = second;
  payload_tampered[0] ^= 0xFFU;
  XCV_CHECK(rx.verify(payload_tampered).status == SecOcStatus::verification_failure);

  XCV_CHECK(rx.verify(second).status == SecOcStatus::ok);
  // Replays of both accepted PDUs are rejected.
  XCV_CHECK(rx.verify(second).status == SecOcStatus::verification_failure);
  XCV_CHECK(rx.verify(first).status == SecOcStatus::verification_failure);
  XCV_CHECK_EQ(rx.last_accepted(), 2U);

  // Wrong key (masquerade).
  auto other_key = make_config();
  other_key.key[0] ^= 0x01U;
  codec::SecOcProfile1Tx intruder(other_key, 3U);
  std::array<std::uint8_t, 8> forged{};
  XCV_CHECK(intruder.protect(kAuthentic, forged).status == SecOcStatus::ok);
  XCV_CHECK(rx.verify(forged).status == SecOcStatus::verification_failure);

  // Wrong Data ID.
  auto other_id = make_config();
  other_id.data_id = 0x0103U;
  codec::SecOcProfile1Tx wrong_id(other_id, 3U);
  XCV_CHECK(wrong_id.protect(kAuthentic, forged).status == SecOcStatus::ok);
  XCV_CHECK(rx.verify(forged).status == SecOcStatus::verification_failure);
}

void loss_and_verify_attempts() {
  // Up to 255 lost PDUs are recovered by the reconstruction rule.
  {
    codec::SecOcProfile1Tx tx(make_config());
    codec::SecOcProfile1Rx rx(make_config());
    std::array<std::uint8_t, 8> secured{};
    for (int i = 0; i < 256; ++i) {
      XCV_CHECK(tx.protect(kAuthentic, secured).status == SecOcStatus::ok);
    }
    // FV 256 (low byte 0x00) after last accepted 0: candidate 0x100 -> ok.
    XCV_CHECK(rx.verify(secured).status == SecOcStatus::ok);
    XCV_CHECK_EQ(rx.last_accepted(), 256U);
  }
  // A loss of 256 PDUs needs one more verification attempt ([PRS_SecOc_00306]); resynchronization
  // windows are disabled here so that only the verification attempts are exercised.
  for (std::uint8_t attempts = 0; attempts <= 1U; ++attempts) {
    codec::SecOcProfile1Tx tx(make_config(64, attempts, 0), 2U);
    codec::SecOcProfile1Rx rx(make_config(64, attempts, 0), 1U);
    std::array<std::uint8_t, 8> secured{};
    for (int i = 0; i < 257; ++i) {  // last PDU has FV 258 = 0x102
      XCV_CHECK(tx.protect(kAuthentic, secured).status == SecOcStatus::ok);
    }
    const auto result = rx.verify(secured);
    if (attempts == 0U) {
      XCV_CHECK(result.status == SecOcStatus::verification_failure);  // candidate 0x002
    } else {
      XCV_CHECK(result.status == SecOcStatus::ok);
      XCV_CHECK_EQ(result.freshness_value, 0x102U);
    }
  }
}

// Sends @p count PDUs from @p tx that never reach the receiver; returns the last one.
std::array<std::uint8_t, 8> lose(codec::SecOcProfile1Tx& tx, unsigned count) {
  std::array<std::uint8_t, 8> secured{};
  for (unsigned i = 0; i < count; ++i) {
    (void)tx.protect(kAuthentic, secured);
  }
  return secured;
}

// RF-001: after a loss of more than 255 PDUs the receiver resynchronizes through the bounded
// resynchronization windows (default 16, i.e. up to 16 * 256 lost PDUs); replays stay rejected.
void resynchronization_after_gap() {
  codec::SecOcProfile1Tx tx(make_config());
  codec::SecOcProfile1Rx rx(make_config());
  std::array<std::uint8_t, 8> secured{};
  for (int i = 0; i < 10; ++i) {
    XCV_CHECK(tx.protect(kAuthentic, secured).status == SecOcStatus::ok);
    XCV_CHECK(rx.verify(secured).status == SecOcStatus::ok);
  }
  const auto old_accepted = secured;  // FV 10, already accepted
  XCV_CHECK_EQ(rx.last_accepted(), 10U);

  // Gap of 300 PDUs (FV 11..310 lost, one of them captured by an attacker): FV 311 recovers.
  const auto captured = lose(tx, 190);  // FV 200
  (void)lose(tx, 110);                  // FV 201..310
  XCV_CHECK(tx.protect(kAuthentic, secured).status == SecOcStatus::ok);  // FV 311
  auto result = rx.verify(secured);
  XCV_CHECK(result.status == SecOcStatus::ok);
  XCV_CHECK(result.resynchronized && !result.resync_exhausted);
  XCV_CHECK_EQ(result.freshness_value, 311U);
  XCV_CHECK_EQ(rx.last_accepted(), 311U);
  // The next PDU is an ordinary reconstruction.
  XCV_CHECK(tx.protect(kAuthentic, secured).status == SecOcStatus::ok);  // FV 312
  result = rx.verify(secured);
  XCV_CHECK(result.status == SecOcStatus::ok && !result.resynchronized);

  // Replays after the resynchronization: an old accepted PDU, a captured lost one, the last one.
  for (const auto& replay : {old_accepted, captured, secured}) {
    result = rx.verify(replay);
    XCV_CHECK(result.status == SecOcStatus::verification_failure);
    XCV_CHECK(result.resync_exhausted && !result.resynchronized);
  }
  XCV_CHECK_EQ(rx.last_accepted(), 312U);

  // Boundary: a loss of exactly 16 * 256 PDUs is recovered by the last window ...
  secured = lose(tx, 16U * 256U + 1U);  // FV 313..4408 lost, FV 4409 delivered
  result = rx.verify(secured);
  XCV_CHECK(result.status == SecOcStatus::ok && result.resynchronized);
  XCV_CHECK_EQ(result.freshness_value, 312U + 16U * 256U + 1U);
  // ... a loss of 17 * 256 PDUs is not: rejected, counted as exhausted, state unchanged.
  const std::uint64_t before = rx.last_accepted();
  secured = lose(tx, 17U * 256U + 1U);
  result = rx.verify(secured);
  XCV_CHECK(result.status == SecOcStatus::verification_failure && result.resync_exhausted);
  XCV_CHECK_EQ(rx.last_accepted(), before);

  // Declared limitation: one-sided restart (receiver at 0, sender at 5000) is not recovered.
  codec::SecOcProfile1Tx running(make_config(), 5000U);
  codec::SecOcProfile1Rx restarted(make_config());
  XCV_CHECK(running.protect(kAuthentic, secured).status == SecOcStatus::ok);
  result = restarted.verify(secured);
  XCV_CHECK(result.status == SecOcStatus::verification_failure && result.resync_exhausted);

  // resync_windows = 0 restores the bounded reconstruction only: a gap of 300 is not recovered.
  codec::SecOcProfile1Tx tx_off(make_config(64, 0, 0));
  codec::SecOcProfile1Rx rx_off(make_config(64, 0, 0));
  secured = lose(tx_off, 301);  // FV 301 after FV 1..300 lost
  result = rx_off.verify(secured);
  XCV_CHECK(result.status == SecOcStatus::verification_failure && !result.resync_exhausted);
}

void limits() {
  // Freshness exhaustion with an 8-bit full freshness value.
  codec::SecOcProfile1Tx tx(make_config(8), 255U);
  std::array<std::uint8_t, 8> secured{};
  XCV_CHECK(tx.protect(kAuthentic, secured).status == SecOcStatus::ok);
  XCV_CHECK(tx.protect(kAuthentic, secured).status == SecOcStatus::freshness_failure);
  codec::SecOcProfile1Rx rx(make_config(8), 255U);
  XCV_CHECK(rx.verify(secured).status == SecOcStatus::freshness_failure);

  // Input validation.
  codec::SecOcProfile1Tx ok_tx(make_config());
  std::array<std::uint8_t, 7> too_small{};
  XCV_CHECK(ok_tx.protect(kAuthentic, too_small).status == SecOcStatus::wrong_input);
  codec::SecOcProfile1Rx ok_rx(make_config());
  const std::array<std::uint8_t, 3> too_short{};
  XCV_CHECK(ok_rx.verify(too_short).status == SecOcStatus::wrong_input);
  XCV_CHECK(!codec::secoc_profile1_config_is_valid(make_config(12)));
  XCV_CHECK(!codec::secoc_profile1_config_is_valid(make_config(72)));

  // In-place trailer append.
  std::array<std::uint8_t, 8> buffer = {0xde, 0xad, 0xbe, 0xef, 0, 0, 0, 0};
  codec::SecOcProfile1Tx in_place(make_config(), 1U);
  const auto result =
      in_place.protect(std::span<const std::uint8_t>(buffer.data(), 4), buffer);
  XCV_CHECK(result.status == SecOcStatus::ok);
  const std::array<std::uint8_t, 8> expected = {0xde, 0xad, 0xbe, 0xef, 0x01, 0xbc, 0xc7, 0x9e};
  XCV_CHECK_BYTES(buffer, expected);
}

}  // namespace

int xcv_suite_codec_secoc() {
  xcv_test::begin("codec.secoc");
  known_answers();
  round_trip_across_truncation_wrap();
  tampering_and_replay();
  loss_and_verify_attempts();
  resynchronization_after_gap();
  limits();
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_codec_secoc)
