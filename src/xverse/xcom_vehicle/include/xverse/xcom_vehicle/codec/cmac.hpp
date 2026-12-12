/**
 * @file cmac.hpp
 * @ingroup xcom_vehicle_codec
 * @brief AES-CMAC (NIST SP 800-38B; RFC 4493 test vectors), streaming and one-shot forms.
 * @details Simulation grade, see aes128.hpp. Subkeys K1/K2 are derived per SP 800-38B
 * section 6.1; the final block is completed with K1 (full) or 10* padding and K2 (partial).
 * @ownership CmacAes128 references, but does not own, the cipher passed at construction.
 * @lifetime The referenced Aes128 must outlive the CmacAes128 object.
 * @thread_safety A CmacAes128 object must not be used concurrently.
 * @failure These operations cannot fail.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_CMAC_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_CMAC_HPP

#include "xverse/xcom_vehicle/codec/aes128.hpp"

#include <cstddef>
#include <cstdint>
#include <span>

namespace xverse::xcom_vehicle::codec {

/** @brief Incremental AES-CMAC computation. */
class CmacAes128 final {
 public:
  /**
   * @brief Start a MAC computation.
   * @param cipher Expanded AES-128 key; must outlive this object.
   */
  explicit CmacAes128(const Aes128& cipher) noexcept;

  /**
   * @brief Absorb more message bytes.
   * @param data Message fragment; may be empty.
   */
  void update(std::span<const std::uint8_t> data) noexcept;

  /**
   * @brief Produce the 128-bit MAC. The object must not be updated afterwards.
   * @param mac Output tag.
   */
  void finalize(std::span<std::uint8_t, kAesBlockBytes> mac) noexcept;

 private:
  const Aes128& cipher_;
  AesBlock chain_{};
  AesBlock buffer_{};
  std::size_t buffered_ = 0;
};

/**
 * @brief One-shot AES-CMAC.
 * @param cipher Expanded AES-128 key.
 * @param message Message bytes; may be empty.
 * @param mac Output tag.
 */
void aes_cmac(const Aes128& cipher, std::span<const std::uint8_t> message,
              std::span<std::uint8_t, kAesBlockBytes> mac) noexcept;

/**
 * @brief Compare two byte ranges without data-dependent early exit.
 * @return true when both ranges have equal length and content.
 */
[[nodiscard]] bool constant_time_equal(std::span<const std::uint8_t> a,
                                       std::span<const std::uint8_t> b) noexcept;

}  // namespace xverse::xcom_vehicle::codec

#endif  // XVERSE_XCOM_VEHICLE_CODEC_CMAC_HPP
