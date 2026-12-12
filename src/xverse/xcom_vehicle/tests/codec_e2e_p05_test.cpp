// T003: E2E Profile 5 protect/check, official examples and fault injection (spec FR-004).
#include "check.hpp"

#include "xverse/xcom_vehicle/codec/e2e_p05.hpp"

#include <array>
#include <cstdint>

namespace {

namespace codec = xverse::xcom_vehicle::codec;
using codec::E2EResult;
using codec::E2EStatus;

codec::P05Config example_config(std::uint32_t length_bytes, std::uint32_t offset_bits) {
  codec::P05Config config{};
  config.data_id = 0x1234U;  // PRS E2E R24-11 Table 6.25
  config.offset_bits = offset_bits;
  config.data_length_bits = length_bytes * 8U;
  config.max_delta_counter = 1U;
  return config;
}

void official_examples() {
  // Table 6.27: length 8, offset 0, counter 0.
  {
    auto config = example_config(8, 0);
    codec::P05ProtectState state{};
    std::array<std::uint8_t, 8> data{};
    XCV_CHECK(codec::p05_protect(config, state, data) == E2EResult::ok);
    const std::array<std::uint8_t, 8> expected = {0x1c, 0xca, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00};
    XCV_CHECK_BYTES(data, expected);
    XCV_CHECK_EQ(state.counter, 1U);
  }
  // Table 6.28: length 16, offset 64 (SOME/IP header use case), counter 0.
  {
    auto config = example_config(16, 64);
    codec::P05ProtectState state{};
    std::array<std::uint8_t, 16> data{};
    XCV_CHECK(codec::p05_protect(config, state, data) == E2EResult::ok);
    const std::array<std::uint8_t, 16> expected = {0, 0, 0, 0, 0, 0, 0, 0,
                                                   0x28, 0x91, 0, 0, 0, 0, 0, 0};
    XCV_CHECK_BYTES(data, expected);
  }
}

void round_trip_and_wrap() {
  auto config = example_config(16, 64);
  codec::P05ProtectState tx{};
  codec::P05CheckState rx{};
  bool all_ok = true;
  for (unsigned i = 0; i < 600U; ++i) {  // crosses the 0xFF -> 0 wrap twice
    std::array<std::uint8_t, 16> data{};
    data[12] = static_cast<std::uint8_t>(i);
    data[15] = static_cast<std::uint8_t>(i >> 8U);
    if (codec::p05_protect(config, tx, data) != E2EResult::ok) {
      all_ok = false;
    }
    if (data[10] != static_cast<std::uint8_t>(i & 0xFFU)) {
      all_ok = false;
    }
    if (codec::p05_check(config, rx, data) != E2EResult::ok || rx.status != E2EStatus::ok) {
      all_ok = false;
    }
  }
  XCV_CHECK(all_ok);
  XCV_CHECK_EQ(tx.counter, 600U % 256U);
}

void fault_injection() {
  auto config = example_config(8, 0);
  codec::P05ProtectState tx{};
  codec::P05CheckState rx{};
  std::array<std::uint8_t, 8> frame{};
  frame[5] = 0x42;

  XCV_CHECK(codec::p05_protect(config, tx, frame) == E2EResult::ok);
  XCV_CHECK(codec::p05_check(config, rx, frame) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::ok);

  // Repetition of the same frame.
  XCV_CHECK(codec::p05_check(config, rx, frame) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::repeated);

  // Corruption of one payload byte.
  std::array<std::uint8_t, 8> next = frame;
  XCV_CHECK(codec::p05_protect(config, tx, next) == E2EResult::ok);
  std::array<std::uint8_t, 8> corrupted = next;
  corrupted[6] ^= 0x01U;
  XCV_CHECK(codec::p05_check(config, rx, corrupted) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::error);
  XCV_CHECK(!codec::e2e_status_is_valid(rx.status));
  // The intact frame is still accepted afterwards (error does not advance the counter).
  XCV_CHECK(codec::p05_check(config, rx, next) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::ok);

  // Loss of one frame with MaxDeltaCounter 1 -> wrong sequence.
  std::array<std::uint8_t, 8> lost{};
  XCV_CHECK(codec::p05_protect(config, tx, lost) == E2EResult::ok);
  std::array<std::uint8_t, 8> after_loss{};
  XCV_CHECK(codec::p05_protect(config, tx, after_loss) == E2EResult::ok);
  XCV_CHECK(codec::p05_check(config, rx, after_loss) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::wrong_sequence);

  // Loss within MaxDeltaCounter 2 -> ok some lost.
  auto tolerant = config;
  tolerant.max_delta_counter = 2U;
  std::array<std::uint8_t, 8> skipped{};
  XCV_CHECK(codec::p05_protect(tolerant, tx, skipped) == E2EResult::ok);
  std::array<std::uint8_t, 8> after_skip{};
  XCV_CHECK(codec::p05_protect(tolerant, tx, after_skip) == E2EResult::ok);
  XCV_CHECK(codec::p05_check(tolerant, rx, after_skip) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::ok_some_lost);
  XCV_CHECK(codec::e2e_status_is_valid(rx.status));

  // Wrong Data ID (masquerading): CRC mismatch -> error.
  auto other = config;
  other.data_id = 0x1235U;
  codec::P05ProtectState other_tx{};
  other_tx.counter = static_cast<std::uint8_t>(rx.counter + 1U);
  std::array<std::uint8_t, 8> masquerade{};
  XCV_CHECK(codec::p05_protect(other, other_tx, masquerade) == E2EResult::ok);
  XCV_CHECK(codec::p05_check(config, rx, masquerade) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::error);

  // No new data.
  XCV_CHECK(codec::p05_check(config, rx, {}, false) == E2EResult::ok);
  XCV_CHECK(rx.status == E2EStatus::no_new_data);

  // Wrong length: wrong input, state unchanged.
  const auto before = rx;
  std::array<std::uint8_t, 7> short_frame{};
  XCV_CHECK(codec::p05_check(config, rx, short_frame) == E2EResult::wrong_input);
  XCV_CHECK(rx.status == before.status && rx.counter == before.counter);
  XCV_CHECK(codec::p05_protect(config, tx, std::span<std::uint8_t>(short_frame)) ==
            E2EResult::wrong_input);
}

void configuration_validation() {
  XCV_CHECK(codec::p05_config_is_valid(example_config(8, 0)));
  XCV_CHECK(codec::p05_config_is_valid(example_config(8, 40)));   // last valid offset
  XCV_CHECK(!codec::p05_config_is_valid(example_config(8, 48)));  // header exceeds data
  XCV_CHECK(!codec::p05_config_is_valid(example_config(8, 4)));   // not a byte offset
  XCV_CHECK(!codec::p05_config_is_valid(example_config(2, 0)));   // shorter than header
  XCV_CHECK(codec::p05_config_is_valid(example_config(4096, 0)));
  XCV_CHECK(!codec::p05_config_is_valid(example_config(4097, 0)));
}

}  // namespace

int xcv_suite_codec_e2e_p05() {
  xcv_test::begin("codec.e2e_p05");
  official_examples();
  round_trip_and_wrap();
  fault_injection();
  configuration_validation();
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_codec_e2e_p05)
