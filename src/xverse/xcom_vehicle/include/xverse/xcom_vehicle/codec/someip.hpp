/**
 * @file someip.hpp
 * @ingroup xcom_vehicle_codec
 * @brief SOME/IP header encoding and decoding (UDP binding, no SOME/IP-TP).
 * @details Reference: AUTOSAR FO R24-11 PRS SOME/IP Protocol.
 *  - Header layout [PRS_SOMEIP_00030]: Message ID (Service ID 16 | Method/Event ID 16),
 *    Length 32, Request ID (Client ID 16 | Session ID 16), Protocol Version 8, Interface
 *    Version 8, Message Type 8, Return Code 8; all big endian [PRS_SOMEIP_00368].
 *  - Length counts bytes from the Request ID to the end of the message [PRS_SOMEIP_00042], so
 *    it is at least 8.
 *  - Protocol Version is 1 [PRS_SOMEIP_00051]; Interface Version is the service major version
 *    [PRS_SOMEIP_00053].
 *  - Message types [PRS_SOMEIP_00055]; TP flag 0x20 [PRS_SOMEIP_00367] (segments are not
 *    supported; such messages are decoded but flagged by message_type_is_tp()).
 *  - Return codes [PRS_SOMEIP_00191].
 *  - Several messages may share one UDP datagram [PRS_SOMEIP_00535], [PRS_SOMEIP_00140]; the
 *    receiver checks a minimum size of 16 bytes and that Length fits the remaining datagram
 *    [PRS_SOMEIP_00910].
 *  - Session ID wraps from 0xFFFF to 0x0001 when session handling is active [PRS_SOMEIP_00521].
 * @ownership Decoded messages reference, but do not own, the caller's datagram buffer.
 * @lifetime A decoded payload span is valid while the source buffer is unchanged.
 * @thread_safety Reentrant.
 * @failure Encoding returns std::nullopt when the output is too small; decoding returns a
 * DecodeStatus.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_SOMEIP_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_SOMEIP_HPP

#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xverse::xcom_vehicle::codec::someip {

/** @brief Header size in bytes. */
inline constexpr std::size_t kHeaderBytes = 16U;
/** @brief Bytes of the header covered by the Length field (Request ID .. Return Code). */
inline constexpr std::uint32_t kLengthCoveredHeaderBytes = 8U;
/** @brief Protocol version ([PRS_SOMEIP_00051]). */
inline constexpr std::uint8_t kProtocolVersion = 0x01U;
/** @brief TP flag ([PRS_SOMEIP_00367]). */
inline constexpr std::uint8_t kTpFlag = 0x20U;

/** @brief Message types ([PRS_SOMEIP_00055]). */
enum class MessageType : std::uint8_t {
  request = 0x00U,
  request_no_return = 0x01U,
  notification = 0x02U,
  response = 0x80U,
  error = 0x81U,
  tp_request = 0x20U,
  tp_request_no_return = 0x21U,
  tp_notification = 0x22U,
  tp_response = 0xA0U,
  tp_error = 0xA1U,
};

/** @brief Return codes ([PRS_SOMEIP_00191]); other values may appear on the wire. */
enum class ReturnCode : std::uint8_t {
  ok = 0x00U,
  not_ok = 0x01U,
  unknown_service = 0x02U,
  unknown_method = 0x03U,
  not_ready = 0x04U,
  not_reachable = 0x05U,
  timeout = 0x06U,
  wrong_protocol_version = 0x07U,
  wrong_interface_version = 0x08U,
  malformed_message = 0x09U,
  wrong_message_type = 0x0AU,
  e2e_repeated = 0x0BU,
  e2e_wrong_sequence = 0x0CU,
  e2e = 0x0DU,
  e2e_not_available = 0x0EU,
  e2e_no_new_data = 0x0FU,
};

/** @brief Decoded or to-be-encoded SOME/IP header. */
struct Header {
  std::uint16_t service_id = 0;                          ///< Message ID high half.
  std::uint16_t method_id = 0;                           ///< Method or event ID.
  std::uint32_t length = kLengthCoveredHeaderBytes;      ///< Length field value.
  std::uint16_t client_id = 0;                           ///< Request ID high half.
  std::uint16_t session_id = 0;                          ///< Request ID low half.
  std::uint8_t protocol_version = kProtocolVersion;      ///< Must be 1.
  std::uint8_t interface_version = 0;                    ///< Service major version.
  MessageType message_type = MessageType::notification;  ///< Message type.
  ReturnCode return_code = ReturnCode::ok;               ///< Return code.

  /** @return The 32-bit Message ID. */
  [[nodiscard]] constexpr std::uint32_t message_id() const noexcept {
    return (static_cast<std::uint32_t>(service_id) << 16U) | method_id;
  }
};

/** @brief One decoded message referencing its payload in the datagram. */
struct Message {
  Header header{};                          ///< Header.
  std::span<const std::uint8_t> payload{};  ///< Payload bytes (Length - 8 bytes).
};

/** @brief Decoding outcome. */
enum class DecodeStatus : std::uint8_t {
  ok,                      ///< Header and payload are consistent.
  too_short,               ///< Fewer than 16 bytes remain ([PRS_SOMEIP_00910]).
  length_too_small,        ///< Length field below 8.
  length_exceeds_buffer,   ///< Length field larger than the remaining bytes ([PRS_SOMEIP_00910]).
  wrong_protocol_version,  ///< Header decoded, but protocol version != 1.
};

/** @return true when @p type has the TP flag set. */
[[nodiscard]] constexpr bool message_type_is_tp(MessageType type) noexcept {
  return (static_cast<std::uint8_t>(type) & kTpFlag) != 0U;
}

/**
 * @brief Next active session ID ([PRS_SOMEIP_00933], [PRS_SOMEIP_00521]).
 * @param session Current session ID.
 * @return session + 1, wrapping 0xFFFF to 0x0001 (and mapping 0 to 1).
 */
[[nodiscard]] constexpr std::uint16_t next_session_id(std::uint16_t session) noexcept {
  return session >= 0xFFFFU ? std::uint16_t{1} : static_cast<std::uint16_t>(session + 1U);
}

/**
 * @brief Write a 16-byte header; the Length field is written as given.
 * @param header Header to write.
 * @param out Destination of at least 16 bytes.
 * @return true on success, false when @p out is too small.
 */
[[nodiscard]] bool encode_header(const Header& header, std::span<std::uint8_t> out) noexcept;

/**
 * @brief Write header and payload, computing Length = 8 + payload size.
 * @param header Header template (its length field is ignored).
 * @param payload Payload bytes.
 * @param out Destination buffer; may not alias @p payload.
 * @return Total bytes written, or std::nullopt when @p out is too small or the payload exceeds
 * the 32-bit length range.
 */
[[nodiscard]] std::optional<std::size_t> encode_message(const Header& header,
                                                        std::span<const std::uint8_t> payload,
                                                        std::span<std::uint8_t> out) noexcept;

/**
 * @brief Decode the message at the start of @p buffer.
 * @param buffer Remaining datagram bytes.
 * @param message Output; header is filled for ok and wrong_protocol_version.
 * @param consumed Bytes occupied by the message (16 + Length - 8) for ok/wrong_protocol_version.
 * @return Decoding status.
 */
[[nodiscard]] DecodeStatus decode_message(std::span<const std::uint8_t> buffer, Message& message,
                                          std::size_t& consumed) noexcept;

/**
 * @brief Iterates over the SOME/IP messages packed in one UDP datagram ([PRS_SOMEIP_00140]).
 * @lifetime References the datagram buffer, which must outlive the reader.
 */
class MessageReader final {
 public:
  /** @param datagram Complete UDP payload. */
  explicit MessageReader(std::span<const std::uint8_t> datagram) noexcept : rest_(datagram) {}

  /** @return true when no bytes remain. */
  [[nodiscard]] bool at_end() const noexcept { return rest_.empty(); }

  /**
   * @brief Decode the next message.
   * @param message Output message.
   * @return Decoding status; after a size error the reader stops (remaining bytes discarded).
   */
  [[nodiscard]] DecodeStatus next(Message& message) noexcept;

 private:
  std::span<const std::uint8_t> rest_;
};

}  // namespace xverse::xcom_vehicle::codec::someip

#endif  // XVERSE_XCOM_VEHICLE_CODEC_SOMEIP_HPP
