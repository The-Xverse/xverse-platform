/**
 * @file canfd.hpp
 * @ingroup xcom_vehicle_codec
 * @brief CAN FD frame representation, DLC table and DBC-style signal packing.
 * @details
 *  - CAN FD payload lengths are 0..8, 12, 16, 20, 24, 32, 48, 64 bytes, encoded by DLC 0..15
 *    (ISO 11898-1:2015 DLC table). Other lengths are rejected.
 *  - Signals follow DBC semantics. Bit numbering: bit b of the frame is bit (b % 8) of byte
 *    (b / 8), bit 0 being the least significant bit of the byte.
 *    Intel (little endian, DBC "@1"): start bit is the signal LSB; successive bits ascend.
 *    Motorola (big endian, DBC "@0"): start bit is the signal MSB; successive bits move toward
 *    the LSB of the byte and continue at bit 7 of the next byte ("sawtooth" numbering).
 *  - Signed signals use two's complement in @p length bits. Physical value =
 *    raw * factor + offset.
 * @ownership Functions read or write only caller-owned buffers.
 * @thread_safety Reentrant.
 * @failure Invalid layouts or values are reported through bool/std::optional results.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_CANFD_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_CANFD_HPP

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xverse::xcom_vehicle::codec::canfd {

inline constexpr std::size_t kMaxPayloadBytes = 64U;
inline constexpr std::uint32_t kMaxStandardId = 0x7FFU;
inline constexpr std::uint32_t kMaxExtendedId = 0x1FFFFFFFU;

/** @brief One CAN (FD) frame, independent of any OS frame structure. */
struct Frame {
  std::uint32_t id = 0;                          ///< 11- or 29-bit identifier.
  bool extended = false;                         ///< 29-bit identifier.
  bool fd = true;                                ///< CAN FD frame format (FDF).
  bool brs = false;                              ///< Bit rate switch (FD only).
  bool esi = false;                              ///< Error state indicator (FD only).
  std::uint8_t length = 0;                       ///< Payload length (valid DLC length).
  std::array<std::uint8_t, kMaxPayloadBytes> data{};  ///< Payload; bytes >= length unused.

  /** @return The valid payload bytes. */
  [[nodiscard]] std::span<const std::uint8_t> payload() const noexcept {
    return {data.data(), length};
  }
};

/** @brief Signal byte order. */
enum class ByteOrder : std::uint8_t {
  intel,     ///< Little endian (DBC @1).
  motorola,  ///< Big endian (DBC @0).
};

/** @brief Signal layout (DBC SG_ subset). */
struct SignalLayout {
  std::uint16_t start_bit = 0;            ///< DBC start bit.
  std::uint8_t length = 1;                ///< Length in bits, 1..64.
  ByteOrder byte_order = ByteOrder::intel;///< Byte order.
  bool is_signed = false;                 ///< Two's complement signal.
  double factor = 1.0;                    ///< Physical scale.
  double offset = 0.0;                    ///< Physical offset.
};

/**
 * @brief Map a payload length to its DLC.
 * @return DLC 0..15, or std::nullopt when @p length is not a CAN FD length.
 */
[[nodiscard]] std::optional<std::uint8_t> length_to_dlc(std::size_t length) noexcept;

/**
 * @brief Map a DLC to its payload length.
 * @param dlc DLC value.
 * @param fd true for CAN FD (DLC 9..15 select 12..64), false for classic CAN (9..15 mean 8).
 * @return Length, or std::nullopt when @p dlc > 15.
 */
[[nodiscard]] std::optional<std::uint8_t> dlc_to_length(std::uint8_t dlc, bool fd = true) noexcept;

/** @return true when @p length is a valid CAN FD payload length. */
[[nodiscard]] bool is_valid_length(std::size_t length) noexcept;

/**
 * @brief Validate a frame: identifier range, length, and FD-only flags.
 * @return true when the frame may be transmitted.
 */
[[nodiscard]] bool frame_is_valid(const Frame& frame) noexcept;

/**
 * @brief Check that a signal lies completely inside a payload of @p payload_length bytes.
 * @return true when start bit and length are consistent with the byte order.
 */
[[nodiscard]] bool signal_fits(const SignalLayout& signal, std::size_t payload_length) noexcept;

/**
 * @brief Check that signals fit and do not overlap in a payload.
 * @param signals Signal layouts.
 * @param payload_length Payload length (must be a valid CAN FD length).
 * @return true when all signals fit and occupy disjoint bits.
 */
[[nodiscard]] bool layout_is_valid(std::span<const SignalLayout> signals,
                                   std::size_t payload_length) noexcept;

/**
 * @brief Write a raw value into the signal's bits; other bits are preserved.
 * @param data Payload.
 * @param signal Signal layout.
 * @param raw Raw value; bits above the signal length must be zero for unsigned signals, and
 * must be a sign extension for signed signals (the low @p length bits are written).
 * @return false when the signal does not fit or @p raw is out of range.
 */
[[nodiscard]] bool pack_raw(std::span<std::uint8_t> data, const SignalLayout& signal,
                            std::uint64_t raw) noexcept;

/**
 * @brief Read a raw value; signed signals are sign-extended to 64 bits.
 * @return The raw bits (as unsigned, two's complement for signed), or std::nullopt when the
 * signal does not fit.
 */
[[nodiscard]] std::optional<std::uint64_t> unpack_raw(std::span<const std::uint8_t> data,
                                                      const SignalLayout& signal) noexcept;

/**
 * @brief Convert a physical value to the raw value (round to nearest).
 * @return Raw bits (two's complement for signed), or std::nullopt when out of the raw range or
 * the factor is 0.
 */
[[nodiscard]] std::optional<std::uint64_t> physical_to_raw(const SignalLayout& signal,
                                                           double physical) noexcept;

/** @brief Convert a raw value (as returned by unpack_raw) to the physical value. */
[[nodiscard]] double raw_to_physical(const SignalLayout& signal, std::uint64_t raw) noexcept;

/** @brief pack_raw(physical_to_raw(...)). */
[[nodiscard]] bool pack_physical(std::span<std::uint8_t> data, const SignalLayout& signal,
                                 double physical) noexcept;

/** @brief raw_to_physical(unpack_raw(...)). */
[[nodiscard]] std::optional<double> unpack_physical(std::span<const std::uint8_t> data,
                                                    const SignalLayout& signal) noexcept;

}  // namespace xverse::xcom_vehicle::codec::canfd

#endif  // XVERSE_XCOM_VEHICLE_CODEC_CANFD_HPP
