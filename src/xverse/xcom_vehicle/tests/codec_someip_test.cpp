// T007: SOME/IP header codec (spec FR-005).
#include "check.hpp"

#include "xverse/xcom_vehicle/codec/someip.hpp"

#include <array>
#include <cstdint>

namespace {

namespace someip = xverse::xcom_vehicle::codec::someip;

void encode_layout() {
  someip::Header header{};
  header.service_id = 0x1234U;
  header.method_id = 0x8001U;
  header.client_id = 0x0102U;
  header.session_id = 0x0304U;
  header.interface_version = 0x05U;
  header.message_type = someip::MessageType::notification;
  header.return_code = someip::ReturnCode::ok;
  const std::array<std::uint8_t, 3> payload = {0xAA, 0xBB, 0xCC};
  std::array<std::uint8_t, 19> out{};
  const auto length = someip::encode_message(header, payload, out);
  XCV_CHECK(length.has_value());
  XCV_CHECK_EQ(*length, 19U);
  // Message ID | Length (8 + 3 = 11) | Request ID | 01 | 05 | 02 | 00 | payload, big endian.
  const std::array<std::uint8_t, 19> expected = {0x12, 0x34, 0x80, 0x01, 0x00, 0x00, 0x00, 0x0B,
                                                 0x01, 0x02, 0x03, 0x04, 0x01, 0x05, 0x02, 0x00,
                                                 0xAA, 0xBB, 0xCC};
  XCV_CHECK_BYTES(out, expected);
  XCV_CHECK_EQ(header.message_id(), 0x12348001U);

  std::array<std::uint8_t, 18> small{};
  XCV_CHECK(!someip::encode_message(header, payload, small).has_value());
}

void decode_round_trip() {
  someip::Header header{};
  header.service_id = 0xBEEFU;
  header.method_id = 0x0042U;
  header.client_id = 0x00FFU;
  header.session_id = 0xFFFFU;
  header.interface_version = 1U;
  header.message_type = someip::MessageType::response;
  header.return_code = someip::ReturnCode::not_ready;
  const std::array<std::uint8_t, 5> payload = {1, 2, 3, 4, 5};
  std::array<std::uint8_t, 64> buffer{};
  const auto length = someip::encode_message(header, payload, buffer);
  XCV_CHECK(length.has_value());

  someip::Message message{};
  std::size_t consumed = 0;
  const auto status = someip::decode_message(std::span<const std::uint8_t>(buffer.data(), *length),
                                             message, consumed);
  XCV_CHECK(status == someip::DecodeStatus::ok);
  XCV_CHECK_EQ(consumed, *length);
  XCV_CHECK_EQ(message.header.service_id, 0xBEEFU);
  XCV_CHECK_EQ(message.header.method_id, 0x0042U);
  XCV_CHECK_EQ(message.header.length, 13U);
  XCV_CHECK_EQ(message.header.client_id, 0x00FFU);
  XCV_CHECK_EQ(message.header.session_id, 0xFFFFU);
  XCV_CHECK(message.header.message_type == someip::MessageType::response);
  XCV_CHECK(message.header.return_code == someip::ReturnCode::not_ready);
  XCV_CHECK_BYTES(message.payload, payload);
}

void malformed_rejected() {
  someip::Message message{};
  std::size_t consumed = 0;
  // Fewer than 16 bytes.
  const std::array<std::uint8_t, 15> short_datagram{};
  XCV_CHECK(someip::decode_message(short_datagram, message, consumed) ==
            someip::DecodeStatus::too_short);
  // Length below 8.
  std::array<std::uint8_t, 16> bad{};
  bad[7] = 7;
  bad[12] = 1;
  XCV_CHECK(someip::decode_message(bad, message, consumed) ==
            someip::DecodeStatus::length_too_small);
  // Length beyond the datagram.
  bad[7] = 9;
  XCV_CHECK(someip::decode_message(bad, message, consumed) ==
            someip::DecodeStatus::length_exceeds_buffer);
  bad[4] = 0xFF;  // huge length
  XCV_CHECK(someip::decode_message(bad, message, consumed) ==
            someip::DecodeStatus::length_exceeds_buffer);
  // Wrong protocol version: decoded but flagged.
  std::array<std::uint8_t, 16> version{};
  version[7] = 8;
  version[12] = 2;
  XCV_CHECK(someip::decode_message(version, message, consumed) ==
            someip::DecodeStatus::wrong_protocol_version);
  XCV_CHECK_EQ(consumed, 16U);
}

void several_messages_per_datagram() {
  std::array<std::uint8_t, 64> datagram{};
  someip::Header header{};
  header.service_id = 1;
  const std::array<std::uint8_t, 2> p1 = {0x11, 0x22};
  const std::array<std::uint8_t, 0> p2 = {};
  const auto l1 = someip::encode_message(header, p1, datagram);
  header.service_id = 2;
  const auto l2 = someip::encode_message(header, p2, std::span<std::uint8_t>(datagram).subspan(*l1));
  XCV_CHECK(l1.has_value() && l2.has_value());
  someip::MessageReader reader(std::span<const std::uint8_t>(datagram.data(), *l1 + *l2));
  someip::Message message{};
  XCV_CHECK(reader.next(message) == someip::DecodeStatus::ok);
  XCV_CHECK_EQ(message.header.service_id, 1U);
  XCV_CHECK_BYTES(message.payload, p1);
  XCV_CHECK(reader.next(message) == someip::DecodeStatus::ok);
  XCV_CHECK_EQ(message.header.service_id, 2U);
  XCV_CHECK_EQ(message.payload.size(), 0U);
  XCV_CHECK(reader.at_end());

  // Trailing garbage shorter than a header ends the reader with too_short.
  someip::MessageReader trailing(std::span<const std::uint8_t>(datagram.data(), *l1 + 5U));
  XCV_CHECK(trailing.next(message) == someip::DecodeStatus::ok);
  XCV_CHECK(trailing.next(message) == someip::DecodeStatus::too_short);
  XCV_CHECK(trailing.at_end());
}

void session_and_types() {
  XCV_CHECK_EQ(someip::next_session_id(1), 2U);
  XCV_CHECK_EQ(someip::next_session_id(0xFFFE), 0xFFFFU);
  XCV_CHECK_EQ(someip::next_session_id(0xFFFF), 1U);
  XCV_CHECK_EQ(someip::next_session_id(0), 1U);
  XCV_CHECK(someip::message_type_is_tp(someip::MessageType::tp_notification));
  XCV_CHECK(!someip::message_type_is_tp(someip::MessageType::error));
  XCV_CHECK_EQ(static_cast<unsigned>(someip::MessageType::tp_response), 0xA0U);
}

}  // namespace

int xcv_suite_codec_someip() {
  xcv_test::begin("codec.someip");
  encode_layout();
  decode_round_trip();
  malformed_rejected();
  several_messages_per_datagram();
  session_and_types();
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_codec_someip)
