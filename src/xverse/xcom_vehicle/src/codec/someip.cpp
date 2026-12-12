/**
 * @file someip.cpp
 * @brief SOME/IP header codec (PRS SOME/IP Protocol R24-11 section 4.1.2).
 */

#include "xverse/xcom_vehicle/codec/someip.hpp"

#include "xverse/xcom_vehicle/codec/bytes.hpp"

#include <limits>

namespace xverse::xcom_vehicle::codec::someip {

bool encode_header(const Header& header, std::span<std::uint8_t> out) noexcept {
  if (out.size() < kHeaderBytes) {
    return false;
  }
  store_be16(out, 0U, header.service_id);
  store_be16(out, 2U, header.method_id);
  store_be32(out, 4U, header.length);
  store_be16(out, 8U, header.client_id);
  store_be16(out, 10U, header.session_id);
  out[12] = header.protocol_version;
  out[13] = header.interface_version;
  out[14] = static_cast<std::uint8_t>(header.message_type);
  out[15] = static_cast<std::uint8_t>(header.return_code);
  return true;
}

std::optional<std::size_t> encode_message(const Header& header,
                                          std::span<const std::uint8_t> payload,
                                          std::span<std::uint8_t> out) noexcept {
  if (payload.size() > std::numeric_limits<std::uint32_t>::max() - kLengthCoveredHeaderBytes ||
      out.size() < kHeaderBytes + payload.size()) {
    return std::nullopt;
  }
  Header copy = header;
  copy.length = static_cast<std::uint32_t>(payload.size()) + kLengthCoveredHeaderBytes;
  if (!encode_header(copy, out)) {
    return std::nullopt;
  }
  for (std::size_t i = 0; i < payload.size(); ++i) {
    out[kHeaderBytes + i] = payload[i];
  }
  return kHeaderBytes + payload.size();
}

DecodeStatus decode_message(std::span<const std::uint8_t> buffer, Message& message,
                            std::size_t& consumed) noexcept {
  consumed = 0U;
  if (buffer.size() < kHeaderBytes) {
    return DecodeStatus::too_short;
  }
  Header header{};
  header.service_id = load_be16(buffer, 0U);
  header.method_id = load_be16(buffer, 2U);
  header.length = load_be32(buffer, 4U);
  header.client_id = load_be16(buffer, 8U);
  header.session_id = load_be16(buffer, 10U);
  header.protocol_version = buffer[12];
  header.interface_version = buffer[13];
  header.message_type = static_cast<MessageType>(buffer[14]);
  header.return_code = static_cast<ReturnCode>(buffer[15]);
  if (header.length < kLengthCoveredHeaderBytes) {
    return DecodeStatus::length_too_small;
  }
  // Length counts from Request ID: total = 8 (Message ID + Length) + Length.
  const std::size_t available = buffer.size() - 8U;
  if (header.length > available) {
    return DecodeStatus::length_exceeds_buffer;
  }
  const std::size_t payload_length = header.length - kLengthCoveredHeaderBytes;
  message.header = header;
  message.payload = buffer.subspan(kHeaderBytes, payload_length);
  consumed = kHeaderBytes + payload_length;
  return header.protocol_version == kProtocolVersion ? DecodeStatus::ok
                                                     : DecodeStatus::wrong_protocol_version;
}

DecodeStatus MessageReader::next(Message& message) noexcept {
  std::size_t consumed = 0U;
  const DecodeStatus status = decode_message(rest_, message, consumed);
  if (status == DecodeStatus::ok || status == DecodeStatus::wrong_protocol_version) {
    rest_ = rest_.subspan(consumed);
  } else {
    rest_ = {};
  }
  return status;
}

}  // namespace xverse::xcom_vehicle::codec::someip
