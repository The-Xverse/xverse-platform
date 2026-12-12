/**
 * @file aes128.hpp
 * @ingroup xcom_vehicle_codec
 * @brief AES-128 block encryption (FIPS-197), forward direction only.
 * @details Simulation-grade implementation for SecOC emulation (ADR-0022 section 5): table-based
 * S-box, no side-channel resistance, no key management. Verified against FIPS-197 Appendix C.1.
 * @ownership The cipher owns a copy of its expanded key schedule.
 * @lifetime The key schedule lives as long as the object; destroy it to discard the key copy.
 * @thread_safety encrypt_block is const and reentrant.
 * @failure These operations cannot fail.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_AES128_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_AES128_HPP

#include <array>
#include <cstddef>
#include <cstdint>
#include <span>

namespace xverse::xcom_vehicle::codec {

/** @brief AES block size and AES-128 key size in bytes. */
inline constexpr std::size_t kAesBlockBytes = 16U;
inline constexpr std::size_t kAes128KeyBytes = 16U;

/** @brief AES-128 key type. */
using Aes128Key = std::array<std::uint8_t, kAes128KeyBytes>;
/** @brief One AES block. */
using AesBlock = std::array<std::uint8_t, kAesBlockBytes>;

/** @brief AES-128 forward cipher with an expanded key schedule (FIPS-197 sections 5.1, 5.2). */
class Aes128 final {
 public:
  /**
   * @brief Expand @p key into the 11 round keys.
   * @param key 128-bit cipher key.
   */
  explicit Aes128(const Aes128Key& key) noexcept;

  /**
   * @brief Encrypt one block.
   * @param input Plaintext block.
   * @param output Ciphertext block; may alias @p input.
   */
  void encrypt_block(std::span<const std::uint8_t, kAesBlockBytes> input,
                     std::span<std::uint8_t, kAesBlockBytes> output) const noexcept;

 private:
  std::array<std::uint8_t, 176> round_keys_{};
};

}  // namespace xverse::xcom_vehicle::codec

#endif  // XVERSE_XCOM_VEHICLE_CODEC_AES128_HPP
