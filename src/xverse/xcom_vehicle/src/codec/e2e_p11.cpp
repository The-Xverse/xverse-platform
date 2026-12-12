/**
 * @file e2e_p11.cpp
 * @brief AUTOSAR E2E Profile 11 (PRS E2E Protocol R24-11 section 6.12).
 */

#include "xverse/xcom_vehicle/codec/e2e_p11.hpp"

#include "xverse/xcom_vehicle/codec/crc.hpp"

#include <array>

namespace xverse::xcom_vehicle::codec {
namespace {

constexpr std::uint16_t kMaxDataLengthBits = 256U;

std::uint8_t read_nibble(std::span<const std::uint8_t> data, std::uint16_t offset_bits) noexcept {
  const auto shift = static_cast<unsigned>(offset_bits % 8U);
  return static_cast<std::uint8_t>((data[offset_bits / 8U] >> shift) & 0x0FU);
}

void write_nibble(std::span<std::uint8_t> data, std::uint16_t offset_bits,
                  std::uint8_t value) noexcept {
  const auto shift = static_cast<unsigned>(offset_bits % 8U);
  std::uint8_t& target = data[offset_bits / 8U];
  const auto mask = static_cast<std::uint8_t>(0x0FU << shift);
  target = static_cast<std::uint8_t>((target & static_cast<std::uint8_t>(~mask)) |
                                     ((value & 0x0FU) << shift));
}

bool length_matches(const P11Config& config, std::size_t length) noexcept {
  return p11_config_is_valid(config) && length == config.data_length_bits / 8U;
}

// Figure 6.97 "Compute CRC" (protect and check).
std::uint8_t compute_crc(const P11Config& config, std::span<const std::uint8_t> data) noexcept {
  const std::size_t offset = config.crc_offset_bits / 8U;
  const std::size_t length = data.size();
  const std::array<std::uint8_t, 1> id_low{static_cast<std::uint8_t>(config.data_id & 0xFFU)};
  std::uint8_t crc = crc8_sae_j1850(id_low, 0xFFU, false);
  if (config.data_id_mode == P11DataIdMode::both) {
    const std::array<std::uint8_t, 1> id_high{
        static_cast<std::uint8_t>((config.data_id >> 8U) & 0xFFU)};
    crc = crc8_sae_j1850(id_high, crc, false);
  } else {
    const std::array<std::uint8_t, 1> zero{0U};
    crc = crc8_sae_j1850(zero, crc, false);
  }
  if (offset > 0U) {
    crc = crc8_sae_j1850(data.first(offset), crc, false);
    if (length > offset + 1U) {
      crc = crc8_sae_j1850(data.subspan(offset + 1U), crc, false);
    }
  } else {
    crc = crc8_sae_j1850(data.subspan(1U), crc, false);
  }
  return static_cast<std::uint8_t>(crc ^ 0xFFU);
}

bool nibble_overlaps_crc(std::uint16_t nibble_offset, std::uint16_t crc_offset) noexcept {
  return nibble_offset / 8U == crc_offset / 8U;
}

}  // namespace

bool p11_config_is_valid(const P11Config& config) noexcept {
  const std::uint16_t length = config.data_length_bits;
  if (length == 0U || length % 8U != 0U || length > kMaxDataLengthBits) {
    return false;
  }
  if (config.crc_offset_bits % 8U != 0U || config.crc_offset_bits + 8U > length) {
    return false;
  }
  if (config.counter_offset_bits % 4U != 0U || config.counter_offset_bits + 4U > length ||
      nibble_overlaps_crc(config.counter_offset_bits, config.crc_offset_bits)) {
    return false;
  }
  if (config.max_delta_counter > kP11MaxCounter) {
    return false;
  }
  if (config.data_id_mode == P11DataIdMode::nibble) {
    if (config.data_id > 0x0FFFU) {
      return false;  // [PRS_E2E_00583]: the high nibble of the high byte is not used.
    }
    if (config.data_id_nibble_offset_bits % 4U != 0U ||
        config.data_id_nibble_offset_bits + 4U > length ||
        nibble_overlaps_crc(config.data_id_nibble_offset_bits, config.crc_offset_bits) ||
        config.data_id_nibble_offset_bits == config.counter_offset_bits) {
      return false;
    }
  }
  return true;
}

E2EResult p11_protect(const P11Config& config, P11ProtectState& state,
                      std::span<std::uint8_t> data) noexcept {
  if (!length_matches(config, data.size()) || state.counter > kP11MaxCounter) {
    return E2EResult::wrong_input;
  }
  if (config.data_id_mode == P11DataIdMode::nibble) {  // Write DataIDNibble (Figure 6.95)
    write_nibble(data, config.data_id_nibble_offset_bits,
                 static_cast<std::uint8_t>((config.data_id >> 8U) & 0x0FU));
  }
  write_nibble(data, config.counter_offset_bits, state.counter);  // Write Counter (6.96)
  data[config.crc_offset_bits / 8U] = compute_crc(config, data);   // CRC (6.97, 6.98)
  state.counter = static_cast<std::uint8_t>((state.counter + 1U) % 15U);  // (6.99)
  return E2EResult::ok;
}

E2EResult p11_check(const P11Config& config, P11CheckState& state,
                    std::span<const std::uint8_t> data, bool new_data_available) noexcept {
  if (!new_data_available) {
    if (!p11_config_is_valid(config)) {
      return E2EResult::wrong_input;
    }
    state.status = E2EStatus::no_new_data;
    return E2EResult::ok;
  }
  if (!length_matches(config, data.size())) {
    return E2EResult::wrong_input;
  }
  const std::uint8_t received_counter = read_nibble(data, config.counter_offset_bits);
  const std::uint8_t received_crc = data[config.crc_offset_bits / 8U];
  const std::uint8_t computed_crc = compute_crc(config, data);

  // Figure 6.110 "Do Checks".
  if (received_crc != computed_crc) {
    state.status = E2EStatus::error;
    return E2EResult::ok;
  }
  if (config.data_id_mode == P11DataIdMode::nibble &&
      read_nibble(data, config.data_id_nibble_offset_bits) !=
          static_cast<std::uint8_t>((config.data_id >> 8U) & 0x0FU)) {
    state.status = E2EStatus::error;
    return E2EResult::ok;
  }
  if (received_counter > kP11MaxCounter) {
    state.status = E2EStatus::error;  // 0x0F is reserved ([PRS_E2E_00504]); see header note.
    return E2EResult::ok;
  }
  const std::uint8_t previous = state.counter > kP11MaxCounter ? kP11MaxCounter : state.counter;
  const auto delta = static_cast<std::uint8_t>((received_counter + 15U - previous) % 15U);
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
