// T004: E2E Profile 11 (BOTH and NIBBLE) protect/check, official examples, faults (FR-004).
#include "check.hpp"

#include "xverse/xcom_vehicle/codec/crc.hpp"
#include "xverse/xcom_vehicle/codec/e2e_p11.hpp"

#include <array>
#include <cstdint>

namespace {

namespace codec = xverse::xcom_vehicle::codec;
using codec::E2EResult;
using codec::E2EStatus;
using codec::P11DataIdMode;

// PRS E2E R24-11 Table 6.46.
codec::P11Config example_config(P11DataIdMode mode) {
  codec::P11Config config{};
  config.data_id = 0x123U;
  config.data_id_mode = mode;
  config.crc_offset_bits = 0;
  config.counter_offset_bits = 8;
  config.data_id_nibble_offset_bits = 12;
  config.data_length_bits = 64;
  config.max_delta_counter = 1;
  return config;
}

std::array<std::uint8_t, 8> protect_zero(const codec::P11Config& config, std::uint8_t counter) {
  codec::P11ProtectState state{};
  state.counter = counter;
  std::array<std::uint8_t, 8> data{};
  XCV_CHECK(codec::p11_protect(config, state, data) == E2EResult::ok);
  return data;
}

void official_examples() {
  const auto both = example_config(P11DataIdMode::both);
  const std::array<std::uint8_t, 8> both0 = {0xcc, 0x00, 0, 0, 0, 0, 0, 0};  // Table 6.48
  const std::array<std::uint8_t, 8> both1 = {0x91, 0x01, 0, 0, 0, 0, 0, 0};  // Table 6.49
  XCV_CHECK_BYTES(protect_zero(both, 0), both0);
  XCV_CHECK_BYTES(protect_zero(both, 1), both1);

  const auto nibble = example_config(P11DataIdMode::nibble);
  const std::array<std::uint8_t, 8> nibble0 = {0x2a, 0x10, 0, 0, 0, 0, 0, 0};  // Table 6.50
  const std::array<std::uint8_t, 8> nibble1 = {0x77, 0x11, 0, 0, 0, 0, 0, 0};  // Table 6.51
  XCV_CHECK_BYTES(protect_zero(nibble, 0), nibble0);
  XCV_CHECK_BYTES(protect_zero(nibble, 1), nibble1);

  // Table 6.52: NIBBLE with CRC offset 64, counter 72, nibble 76, 16 bytes.
  auto someip = nibble;
  someip.crc_offset_bits = 64;
  someip.counter_offset_bits = 72;
  someip.data_id_nibble_offset_bits = 76;
  someip.data_length_bits = 128;
  codec::P11ProtectState state{};
  std::array<std::uint8_t, 16> data{};
  XCV_CHECK(codec::p11_protect(someip, state, data) == E2EResult::ok);
  const std::array<std::uint8_t, 16> expected = {0, 0, 0, 0, 0, 0, 0, 0,
                                                 0x7d, 0x10, 0, 0, 0, 0, 0, 0};
  XCV_CHECK_BYTES(data, expected);
}

void counter_wrap(P11DataIdMode mode) {
  const auto config = example_config(mode);
  codec::P11ProtectState tx{};
  codec::P11CheckState rx{};
  bool never_f = true;
  bool all_ok = true;
  for (unsigned i = 0; i < 47U; ++i) {
    std::array<std::uint8_t, 8> data{};
    data[4] = static_cast<std::uint8_t>(i);
    XCV_CHECK(codec::p11_protect(config, tx, data) == E2EResult::ok);
    const std::uint8_t counter = data[1] & 0x0FU;
    never_f = never_f && counter != 0x0FU && counter == i % 15U;
    all_ok = all_ok && codec::p11_check(config, rx, data) == E2EResult::ok &&
             rx.status == E2EStatus::ok;
  }
  XCV_CHECK(never_f);
  XCV_CHECK(all_ok);
}

void fault_injection(P11DataIdMode mode) {
  const auto config = example_config(mode);
  codec::P11ProtectState tx{};
  codec::P11CheckState rx{};
  std::array<std::uint8_t, 8> frame{};
  frame[3] = 0x5A;
  XCV_CHECK(codec::p11_protect(config, tx, frame) == E2EResult::ok);
  XCV_CHECK(codec::p11_check(config, rx, frame) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::ok);

  XCV_CHECK(codec::p11_check(config, rx, frame) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::repeated);

  std::array<std::uint8_t, 8> next{};
  XCV_CHECK(codec::p11_protect(config, tx, next) == E2EResult::ok);
  auto corrupted = next;
  corrupted[7] ^= 0x80U;
  XCV_CHECK(codec::p11_check(config, rx, corrupted) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::error);
  XCV_CHECK(codec::p11_check(config, rx, next) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::ok);

  std::array<std::uint8_t, 8> dropped{};
  XCV_CHECK(codec::p11_protect(config, tx, dropped) == E2EResult::ok);
  std::array<std::uint8_t, 8> after{};
  XCV_CHECK(codec::p11_protect(config, tx, after) == E2EResult::ok);
  XCV_CHECK(codec::p11_check(config, rx, after) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::wrong_sequence);

  auto tolerant = config;
  tolerant.max_delta_counter = 3;
  std::array<std::uint8_t, 8> d1{};
  std::array<std::uint8_t, 8> d2{};
  std::array<std::uint8_t, 8> d3{};
  XCV_CHECK(codec::p11_protect(tolerant, tx, d1) == E2EResult::ok);
  XCV_CHECK(codec::p11_protect(tolerant, tx, d2) == E2EResult::ok);
  XCV_CHECK(codec::p11_protect(tolerant, tx, d3) == E2EResult::ok);
  XCV_CHECK(codec::p11_check(tolerant, rx, d3) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::ok_some_lost);

  // Wrong Data ID in the low byte (CRC covers it in both modes) -> error.
  auto other = config;
  other.data_id = 0x124U;
  codec::P11ProtectState other_tx{};
  other_tx.counter = static_cast<std::uint8_t>((rx.counter + 1U) % 15U);
  std::array<std::uint8_t, 8> masquerade{};
  XCV_CHECK(codec::p11_protect(other, other_tx, masquerade) == E2EResult::ok);
  XCV_CHECK(codec::p11_check(config, rx, masquerade) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::error);

  XCV_CHECK(codec::p11_check(config, rx, {}, false) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::no_new_data);

  std::array<std::uint8_t, 9> wrong_length{};
  XCV_CHECK(codec::p11_check(config, rx, wrong_length) == E2EResult::wrong_input);
}

void nibble_check_path() {
  // Sender with Data ID 0x223 and receiver expecting 0x123 share the low byte, so in NIBBLE mode
  // the CRC matches; only the explicit nibble comparison of Figure 6.110 detects the mismatch.
  auto receiver = example_config(P11DataIdMode::nibble);
  auto sender = receiver;
  sender.data_id = 0x223U;
  codec::P11ProtectState tx{};
  codec::P11CheckState rx{};
  std::array<std::uint8_t, 8> data{};
  XCV_CHECK(codec::p11_protect(sender, tx, data) == E2EResult::ok);
  XCV_CHECK_EQ(data[1] >> 4U, 0x2U);
  XCV_CHECK(codec::p11_check(receiver, rx, data) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::error);
}

void reserved_counter_rejected() {
  // Build a BOTH frame with counter 0x0F and a correct CRC (Figure 6.97 recomputed here).
  const auto config = example_config(P11DataIdMode::both);
  std::array<std::uint8_t, 8> data{};
  data[1] = 0x0F;
  const std::array<std::uint8_t, 1> lo{0x23};
  const std::array<std::uint8_t, 1> hi{0x01};
  std::uint8_t crc = codec::crc8_sae_j1850(lo, 0xFFU, false);
  crc = codec::crc8_sae_j1850(hi, crc, false);
  crc = codec::crc8_sae_j1850(std::span<const std::uint8_t>(data).subspan(1), crc, false);
  data[0] = static_cast<std::uint8_t>(crc ^ 0xFFU);
  codec::P11CheckState rx{};
  XCV_CHECK(codec::p11_check(config, rx, data) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::error);
  // A sender state of 0x0F is rejected.
  codec::P11ProtectState tx{};
  tx.counter = 0x0F;
  XCV_CHECK(codec::p11_protect(config, tx, data) == E2EResult::wrong_input);
}

void configuration_validation() {
  auto config = example_config(P11DataIdMode::nibble);
  XCV_CHECK(codec::p11_config_is_valid(config));
  config.data_id = 0x1123U;  // 16-bit ID not allowed in nibble mode
  XCV_CHECK(!codec::p11_config_is_valid(config));
  config = example_config(P11DataIdMode::both);
  config.counter_offset_bits = 2;
  XCV_CHECK(!codec::p11_config_is_valid(config));
  config = example_config(P11DataIdMode::both);
  config.counter_offset_bits = 4;  // inside the CRC byte
  XCV_CHECK(!codec::p11_config_is_valid(config));
  config = example_config(P11DataIdMode::both);
  config.data_length_bits = 264;  // > 256
  XCV_CHECK(!codec::p11_config_is_valid(config));
  config = example_config(P11DataIdMode::nibble);
  config.data_id_nibble_offset_bits = 8;  // collides with counter
  XCV_CHECK(!codec::p11_config_is_valid(config));
}

}  // namespace

int xcv_suite_codec_e2e_p11() {
  xcv_test::begin("codec.e2e_p11");
  official_examples();
  counter_wrap(P11DataIdMode::both);
  counter_wrap(P11DataIdMode::nibble);
  fault_injection(P11DataIdMode::both);
  fault_injection(P11DataIdMode::nibble);
  nibble_check_path();
  reserved_counter_rejected();
  configuration_validation();
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_codec_e2e_p11)
