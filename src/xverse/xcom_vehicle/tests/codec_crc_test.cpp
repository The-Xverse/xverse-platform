// T002: CRC-8 SAE J1850 and CRC-16 CCITT-FALSE (spec FR-003).
#include "check.hpp"

#include "xverse/xcom_vehicle/codec/crc.hpp"

#include <array>
#include <cstdint>

namespace {

using xverse::xcom_vehicle::codec::crc16_ccitt_false;
using xverse::xcom_vehicle::codec::crc8_sae_j1850;

constexpr std::array<std::uint8_t, 9> kCheckInput = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};

struct Example {
  std::array<std::uint8_t, 9> bytes;
  std::size_t length;
  std::uint8_t crc8;
  std::uint16_t crc16;
};

// Inputs of the AUTOSAR CRC library example tables; expected values recomputed independently
// with a bitwise Python reference (evidence/slice-a/vectors.md).
constexpr std::array<Example, 7> kExamples = {{
    {{0x00, 0x00, 0x00, 0x00}, 4, 0x59, 0x84C0},
    {{0xF2, 0x01, 0x83}, 3, 0x37, 0xD374},
    {{0x0F, 0xAA, 0x00, 0x55}, 4, 0x79, 0x2023},
    {{0x00, 0xFF, 0x55, 0x11}, 4, 0xB8, 0xB8F9},
    {{0x33, 0x22, 0x55, 0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0xFF}, 9, 0xCB, 0xF53F},
    {{0x92, 0x6B, 0x55}, 3, 0x8C, 0x0745},
    {{0xFF, 0xFF, 0xFF, 0xFF}, 4, 0x74, 0x1D0F},
}};

}  // namespace

int xcv_suite_codec_crc() {
  xcv_test::begin("codec.crc");
  // Catalogue check values.
  XCV_CHECK_EQ(crc8_sae_j1850(kCheckInput), 0x4BU);
  XCV_CHECK_EQ(crc16_ccitt_false(kCheckInput), 0x29B1U);

  for (const auto& example : kExamples) {
    const std::span<const std::uint8_t> data(example.bytes.data(), example.length);
    XCV_CHECK_EQ(crc8_sae_j1850(data), example.crc8);
    XCV_CHECK_EQ(crc16_ccitt_false(data), example.crc16);
  }

  // Chained calls (AUTOSAR first-call convention) equal one-shot computation.
  const std::span<const std::uint8_t> all(kCheckInput);
  const std::uint8_t c8 = crc8_sae_j1850(all.first(4));
  XCV_CHECK_EQ(crc8_sae_j1850(all.subspan(4), c8, false), 0x4BU);
  const std::uint16_t c16 = crc16_ccitt_false(all.first(5));
  XCV_CHECK_EQ(crc16_ccitt_false(all.subspan(5), c16, false), 0x29B1U);

  // Empty input returns the initial value after final XOR.
  XCV_CHECK_EQ(crc8_sae_j1850({}), 0x00U);
  XCV_CHECK_EQ(crc16_ccitt_false({}), 0xFFFFU);
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_codec_crc)
