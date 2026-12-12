// T009: CAN FD DLC table and DBC signal packing (spec FR-008).
#include "check.hpp"

#include "xverse/xcom_vehicle/codec/canfd.hpp"

#include <array>
#include <cstdint>

namespace {

namespace canfd = xverse::xcom_vehicle::codec::canfd;
using canfd::ByteOrder;
using canfd::SignalLayout;

SignalLayout signal(std::uint16_t start, std::uint8_t length, ByteOrder order, bool is_signed = false,
                    double factor = 1.0, double offset = 0.0) {
  SignalLayout layout{};
  layout.start_bit = start;
  layout.length = length;
  layout.byte_order = order;
  layout.is_signed = is_signed;
  layout.factor = factor;
  layout.offset = offset;
  return layout;
}

void dlc_table() {
  const std::array<std::uint8_t, 16> lengths = {0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 16, 20, 24, 32, 48, 64};
  bool table_ok = true;
  for (std::uint8_t dlc = 0; dlc < 16U; ++dlc) {
    table_ok = table_ok && canfd::dlc_to_length(dlc) == lengths[dlc] &&
               canfd::length_to_dlc(lengths[dlc]) == dlc;
  }
  XCV_CHECK(table_ok);
  for (const std::size_t invalid : {9U, 10U, 11U, 13U, 25U, 33U, 63U, 65U}) {
    XCV_CHECK(!canfd::length_to_dlc(invalid).has_value());
    XCV_CHECK(!canfd::is_valid_length(invalid));
  }
  XCV_CHECK(!canfd::dlc_to_length(16).has_value());
  XCV_CHECK_EQ(*canfd::dlc_to_length(15, false), 8U);  // classic CAN DLC 9..15 = 8 bytes

  canfd::Frame frame{};
  frame.id = 0x7FF;
  frame.length = 64;
  frame.brs = true;
  XCV_CHECK(canfd::frame_is_valid(frame));
  frame.id = 0x800;
  XCV_CHECK(!canfd::frame_is_valid(frame));
  frame.extended = true;
  XCV_CHECK(canfd::frame_is_valid(frame));
  frame.id = 0x20000000;
  XCV_CHECK(!canfd::frame_is_valid(frame));
  frame.id = 0x123;
  frame.extended = false;
  frame.length = 13;
  XCV_CHECK(!canfd::frame_is_valid(frame));
  frame.fd = false;
  frame.length = 8;
  XCV_CHECK(!canfd::frame_is_valid(frame));  // BRS on classic frame
  frame.brs = false;
  XCV_CHECK(canfd::frame_is_valid(frame));
  XCV_CHECK_EQ(frame.payload().size(), 8U);
}

void intel_and_motorola() {
  // Intel: 12-bit value at start bit 4 (LSB).
  {
    std::array<std::uint8_t, 8> data{};
    const auto s = signal(4, 12, ByteOrder::intel);
    XCV_CHECK(canfd::pack_raw(data, s, 0xABC));
    const std::array<std::uint8_t, 8> expected = {0xC0, 0xAB, 0, 0, 0, 0, 0, 0};
    XCV_CHECK_BYTES(data, expected);
    XCV_CHECK_EQ(*canfd::unpack_raw(data, s), 0xABCU);
  }
  // Motorola: 16-bit value, start bit 7 (MSB of byte 0).
  {
    std::array<std::uint8_t, 8> data{};
    const auto s = signal(7, 16, ByteOrder::motorola);
    XCV_CHECK(canfd::pack_raw(data, s, 0x1234));
    const std::array<std::uint8_t, 8> expected = {0x12, 0x34, 0, 0, 0, 0, 0, 0};
    XCV_CHECK_BYTES(data, expected);
    XCV_CHECK_EQ(*canfd::unpack_raw(data, s), 0x1234U);
  }
  // Motorola sawtooth: 12-bit value, MSB at bit 4 of byte 0, continues at bit 7 of byte 1.
  {
    std::array<std::uint8_t, 8> data{};
    data[0] = 0xE0;  // unrelated bits are preserved
    const auto s = signal(4, 12, ByteOrder::motorola);
    XCV_CHECK(canfd::pack_raw(data, s, 0xABC));
    const std::array<std::uint8_t, 8> expected = {0xF5, 0x78, 0, 0, 0, 0, 0, 0};
    XCV_CHECK_BYTES(data, expected);
    XCV_CHECK_EQ(*canfd::unpack_raw(data, s), 0xABCU);
  }
  // 64-bit signals in both orders.
  {
    std::array<std::uint8_t, 8> data{};
    XCV_CHECK(canfd::pack_raw(data, signal(0, 64, ByteOrder::intel), 0x0102030405060708ULL));
    const std::array<std::uint8_t, 8> le = {8, 7, 6, 5, 4, 3, 2, 1};
    XCV_CHECK_BYTES(data, le);
    XCV_CHECK(canfd::pack_raw(data, signal(7, 64, ByteOrder::motorola), 0x0102030405060708ULL));
    const std::array<std::uint8_t, 8> be = {1, 2, 3, 4, 5, 6, 7, 8};
    XCV_CHECK_BYTES(data, be);
  }
  // Signal deep inside a 64-byte CAN FD payload.
  {
    std::array<std::uint8_t, 64> data{};
    const auto s = signal(500, 12, ByteOrder::intel);
    XCV_CHECK(canfd::pack_raw(data, s, 0xFFF));
    XCV_CHECK_EQ(data[62], 0xF0U);
    XCV_CHECK_EQ(data[63], 0xFFU);
    XCV_CHECK(!canfd::signal_fits(signal(500, 13, ByteOrder::intel), 64));
  }
}

void signed_and_physical() {
  std::array<std::uint8_t, 8> data{};
  const auto s8 = signal(8, 8, ByteOrder::intel, true);
  XCV_CHECK(canfd::pack_raw(data, s8, static_cast<std::uint64_t>(-1)));
  XCV_CHECK_EQ(data[1], 0xFFU);
  XCV_CHECK(static_cast<std::int64_t>(*canfd::unpack_raw(data, s8)) == -1);
  XCV_CHECK(!canfd::pack_raw(data, s8, static_cast<std::uint64_t>(-129)));
  XCV_CHECK(!canfd::pack_raw(data, s8, 128U));
  XCV_CHECK(!canfd::pack_raw(data, signal(0, 8, ByteOrder::intel), 256U));

  // Temperature: signed 10-bit Motorola, factor 0.5, offset -40.
  const auto temp = signal(23, 10, ByteOrder::motorola, true, 0.5, -40.0);
  XCV_CHECK(canfd::pack_physical(data, temp, 20.0));  // raw 120
  XCV_CHECK_EQ(*canfd::unpack_raw(data, temp), 120U);
  XCV_CHECK(*canfd::unpack_physical(data, temp) == 20.0);
  XCV_CHECK(canfd::pack_physical(data, temp, -100.0));  // raw -120
  XCV_CHECK(*canfd::unpack_physical(data, temp) == -100.0);
  XCV_CHECK(!canfd::pack_physical(data, temp, 500.0));  // raw 1080 > 511

  // Speed: unsigned 16-bit, factor 0.01.
  const auto speed = signal(32, 16, ByteOrder::intel, false, 0.01, 0.0);
  XCV_CHECK(canfd::pack_physical(data, speed, 123.45));
  XCV_CHECK_EQ(*canfd::unpack_raw(data, speed), 12345U);
  XCV_CHECK(!canfd::pack_physical(data, speed, -1.0));
  XCV_CHECK(!canfd::pack_physical(data, speed, 655.36));
  XCV_CHECK(!canfd::physical_to_raw(signal(0, 8, ByteOrder::intel, false, 0.0), 1.0).has_value());

  // 64-bit signed extremes do not overflow.
  const auto s64 = signal(0, 64, ByteOrder::intel, true);
  XCV_CHECK(canfd::physical_to_raw(s64, -9223372036854775808.0).has_value());
  XCV_CHECK(!canfd::physical_to_raw(s64, 9223372036854775808.0).has_value());
}

void layouts() {
  const std::array<SignalLayout, 3> ok = {signal(0, 8, ByteOrder::intel),
                                          signal(15, 16, ByteOrder::motorola),
                                          signal(24, 40, ByteOrder::intel)};
  XCV_CHECK(canfd::layout_is_valid(ok, 8));
  const std::array<SignalLayout, 2> overlap = {signal(0, 9, ByteOrder::intel),
                                               signal(15, 8, ByteOrder::motorola)};
  XCV_CHECK(!canfd::layout_is_valid(overlap, 8));
  const std::array<SignalLayout, 1> outside = {signal(7, 16, ByteOrder::motorola)};
  XCV_CHECK(!canfd::layout_is_valid(outside, 1));
  XCV_CHECK(!canfd::layout_is_valid(ok, 9));  // not a CAN FD length
  XCV_CHECK(!canfd::signal_fits(signal(0, 0, ByteOrder::intel), 8));
  XCV_CHECK(!canfd::signal_fits(signal(0, 65, ByteOrder::intel), 64));
}

}  // namespace

int xcv_suite_codec_canfd() {
  xcv_test::begin("codec.canfd");
  dlc_table();
  intel_and_motorola();
  signed_and_physical();
  layouts();
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_codec_canfd)
