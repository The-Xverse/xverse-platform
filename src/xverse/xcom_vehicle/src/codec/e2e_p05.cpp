/**
 * @file e2e_p05.cpp
 * @brief AUTOSAR E2E Profile 5 (PRS E2E Protocol R24-11 section 6.8).
 */

#include "xverse/xcom_vehicle/codec/e2e_p05.hpp"

#include "xverse/xcom_vehicle/codec/bytes.hpp"
#include "xverse/xcom_vehicle/codec/crc.hpp"

#include <array>

namespace xverse::xcom_vehicle::codec {
namespace {

constexpr std::uint32_t kMaxDataLengthBits = 4096U * 8U;

bool length_matches(const P05Config& config, std::size_t length) noexcept {
  return p05_config_is_valid(config) && length == config.data_length_bits / 8U;
}

// Figure 6.79 "Compute CRC" (protect and check).
std::uint16_t compute_crc(const P05Config& config, std::span<const std::uint8_t> data) noexcept {
  const std::size_t offset = config.offset_bits / 8U;
  std::uint16_t crc = 0;
  if (offset > 0U) {
    crc = crc16_ccitt_false(data.first(offset), 0xFFFFU, true);
    crc = crc16_ccitt_false(data.subspan(offset + 2U), crc, false);
  } else {
    crc = crc16_ccitt_false(data.subspan(offset + 2U), 0xFFFFU, true);
  }
  const std::array<std::uint8_t, 1> low{static_cast<std::uint8_t>(config.data_id & 0xFFU)};
  const std::array<std::uint8_t, 1> high{static_cast<std::uint8_t>((config.data_id >> 8U) & 0xFFU)};
  crc = crc16_ccitt_false(low, crc, false);
  crc = crc16_ccitt_false(high, crc, false);
  return crc;
}

}  // namespace

bool p05_config_is_valid(const P05Config& config) noexcept {
  if (config.data_length_bits % 8U != 0U || config.data_length_bits < kP05HeaderBytes * 8U ||
      config.data_length_bits > kMaxDataLengthBits) {
    return false;
  }
  return config.offset_bits % 8U == 0U &&
         config.offset_bits <= config.data_length_bits - kP05HeaderBytes * 8U;
}

E2EResult p05_protect(const P05Config& config, P05ProtectState& state,
                      std::span<std::uint8_t> data) noexcept {
  if (!length_matches(config, data.size())) {
    return E2EResult::wrong_input;
  }
  const std::size_t offset = config.offset_bits / 8U;
  data[offset + 2U] = state.counter;                                   // Write Counter (6.6)
  const std::uint16_t crc = compute_crc(config, data);                 // Compute CRC (6.79)
  store_le16(data, offset, crc);                                       // Write CRC (6.9)
  state.counter = static_cast<std::uint8_t>(state.counter + 1U);       // Increment (6.10)
  return E2EResult::ok;
}

E2EResult p05_check(const P05Config& config, P05CheckState& state,
                    std::span<const std::uint8_t> data, bool new_data_available) noexcept {
  if (!new_data_available) {
    if (!p05_config_is_valid(config)) {
      return E2EResult::wrong_input;
    }
    state.status = E2EStatus::no_new_data;
    return E2EResult::ok;
  }
  if (!length_matches(config, data.size())) {
    return E2EResult::wrong_input;
  }
  const std::size_t offset = config.offset_bits / 8U;
  const std::uint8_t received_counter = data[offset + 2U];
  const std::uint16_t received_crc = load_le16(data, offset);
  const std::uint16_t computed_crc = compute_crc(config, data);

  // Figure 6.21 "Do Checks" (Profile 5 has no explicit Data ID or Length field).
  if (received_crc != computed_crc) {
    state.status = E2EStatus::error;
    return E2EResult::ok;
  }
  const auto delta = static_cast<std::uint8_t>(received_counter - state.counter);
  if (delta <= config.max_delta_counter) {
    if (delta > 0U) {
      state.status = delta == 1U ? E2EStatus::ok : E2EStatus::ok_some_lost;
    } else {
      state.status = E2EStatus::repeated;
    }
  } else {
    state.status = E2EStatus::wrong_sequence;
  }
  state.counter = received_counter;
  return E2EResult::ok;
}

}  // namespace xverse::xcom_vehicle::codec
