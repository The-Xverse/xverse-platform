/**
 * @file crc.cpp
 * @brief Table-driven CRC-8 SAE J1850 and CRC-16 CCITT-FALSE (tables built at compile time).
 */

#include "xverse/xcom_vehicle/codec/crc.hpp"

#include <array>
#include <cstddef>

namespace xverse::xcom_vehicle::codec {
namespace {

constexpr std::array<std::uint8_t, 256> make_crc8_table(std::uint8_t poly) noexcept {
  std::array<std::uint8_t, 256> table{};
  for (std::size_t i = 0; i < table.size(); ++i) {
    auto crc = static_cast<std::uint8_t>(i);
    for (int bit = 0; bit < 8; ++bit) {
      crc = (crc & 0x80U) != 0U ? static_cast<std::uint8_t>((crc << 1U) ^ poly)
                                : static_cast<std::uint8_t>(crc << 1U);
    }
    table[i] = crc;
  }
  return table;
}

constexpr std::array<std::uint16_t, 256> make_crc16_table(std::uint16_t poly) noexcept {
  std::array<std::uint16_t, 256> table{};
  for (std::size_t i = 0; i < table.size(); ++i) {
    auto crc = static_cast<std::uint16_t>(i << 8U);
    for (int bit = 0; bit < 8; ++bit) {
      crc = (crc & 0x8000U) != 0U ? static_cast<std::uint16_t>((crc << 1U) ^ poly)
                                  : static_cast<std::uint16_t>(crc << 1U);
    }
    table[i] = crc;
  }
  return table;
}

constexpr auto kCrc8Table = make_crc8_table(0x1DU);
constexpr auto kCrc16Table = make_crc16_table(0x1021U);

constexpr std::uint8_t kCrc8Initial = 0xFFU;
constexpr std::uint8_t kCrc8XorOut = 0xFFU;
constexpr std::uint16_t kCrc16Initial = 0xFFFFU;

}  // namespace

std::uint8_t crc8_sae_j1850(std::span<const std::uint8_t> data, std::uint8_t start_value,
                            bool is_first_call) noexcept {
  // AUTOSAR chained calls pass the previous (already XORed) result; undo the final XOR.
  std::uint8_t crc =
      is_first_call ? kCrc8Initial : static_cast<std::uint8_t>(start_value ^ kCrc8XorOut);
  for (const std::uint8_t byte : data) {
    crc = kCrc8Table[static_cast<std::uint8_t>(crc ^ byte)];
  }
  return static_cast<std::uint8_t>(crc ^ kCrc8XorOut);
}

std::uint16_t crc16_ccitt_false(std::span<const std::uint8_t> data, std::uint16_t start_value,
                                bool is_first_call) noexcept {
  std::uint16_t crc = is_first_call ? kCrc16Initial : start_value;
  for (const std::uint8_t byte : data) {
    const auto index = static_cast<std::uint8_t>((crc >> 8U) ^ byte);
    crc = static_cast<std::uint16_t>((crc << 8U) ^ kCrc16Table[index]);
  }
  return crc;
}

}  // namespace xverse::xcom_vehicle::codec
