/**
 * @file secoc.hpp
 * @ingroup xcom_vehicle_codec
 * @brief SecOC Profile 1 ("24Bit-CMAC-8Bit-FV") transmit and receive processing.
 * @details Reference: AUTOSAR FO R24-11 PRS SecOC Protocol.
 *  - Profile 1 [PRS_SecOc_00610]: AES-128 CMAC (NIST SP 800-38B), 8 least significant
 *    freshness bits transmitted, 24 most significant MAC bits transmitted.
 *  - Secured PDU layout [PRS_SecOc_00125], [PRS_SecOc_00211]: Authentic PDU | truncated
 *    freshness (1 byte) | truncated MAC (3 bytes). No Secured I-PDU header (binding table v0.1).
 *  - DataToAuthenticator [PRS_SecOc_00208], [PRS_SecOc_00316]: Data ID (16 bit,
 *    [PRS_SecOc_00222]) | Authentic PDU | complete freshness value. All multi-byte values are
 *    big endian [PRS_SecOc_00101]; the freshness value is MSB-aligned in its array
 *    [PRS_SecOc_00105]. This implementation restricts the full freshness length to whole bytes
 *    (8..64 bits), for which MSB alignment and big-endian order coincide.
 *  - Creation order [PRS_SecOc_00200]: authenticator generated before the counter increments.
 *  - Verification [PRS_SecOc_00300]: reconstruct the expected freshness value, build the data,
 *    verify the truncated MAC. Reconstruction rule (freshness value manager behaviour, not
 *    normative text of the PRS): with L = last accepted value, if the received 8 bits are greater
 *    than the low 8 bits of L the upper part of L is kept, otherwise it is incremented by one; the
 *    candidate must be greater than L. On MAC failure, up to `verify_attempts` further candidates
 *    (upper part + 1 each) are tried ([PRS_SecOc_00306], [PRS_SecOc_00309]).
 *  - Resynchronization (implementation choice, review finding RF-001; freshness management is
 *    outside the PRS): when every reconstruction candidate fails MAC verification, up to
 *    `resync_windows` further candidates are tried, each with the same 8 received bits and the
 *    upper part advanced by one more truncation window (256 values). A loss of up to
 *    256 * resync_windows consecutive PDUs (plus the 255 the reconstruction rule covers) is
 *    therefore recovered by the next authentic PDU; such an acceptance is flagged
 *    `resynchronized`, and a verification failure after all resynchronization candidates is
 *    flagged `resync_exhausted`. Every candidate must still be greater than L and within the
 *    freshness length, so a replayed PDU (whose MAC binds a freshness value <= L) is rejected.
 *    Cost and security consequence: a PDU failing verification costs up to
 *    1 + verify_attempts + resync_windows CMAC computations, and since a forger can always reach
 *    the resynchronization path, a random forged PDU is accepted with probability up to
 *    (1 + verify_attempts + resync_windows) * 2^-24 on every reception: the 24-bit truncated MAC
 *    loses log2(1 + verify_attempts + resync_windows) bits of forgery margin (about 4.1 bits with
 *    the defaults 0 and 16, i.e. about 19.9 effective bits).
 *    Declared limitation: a gap beyond the windows, and a one-sided restart (for example a
 *    receiver restarted at L = 0 while the sender continues at 5000, which is more than
 *    16 windows ahead), are not recovered; that needs freshness-value synchronization (a
 *    freshness value manager with a synchronization message or a restart epoch), which is not
 *    implemented. Such PDUs keep failing with `resync_exhausted` set.
 *  - Replays reconstruct to a different freshness value and fail MAC verification.
 * Initial values (implementation choice): the transmitter's first freshness value is 1 and the
 * receiver's last accepted value is 0, so that the first PDU is accepted.
 * @ownership Tx/Rx objects own a copy of the expanded key and their freshness state.
 * @thread_safety Objects must not be used concurrently.
 * @failure All failures are reported as SecOcStatus values; nothing is delivered on failure.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_SECOC_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_SECOC_HPP

#include "xverse/xcom_vehicle/codec/aes128.hpp"

#include <cstddef>
#include <cstdint>
#include <span>

namespace xverse::xcom_vehicle::codec {

/** @brief Profile 1 truncation lengths in bits ([PRS_SecOc_00610]). */
inline constexpr std::size_t kSecOcP1FreshnessTruncBits = 8U;
inline constexpr std::size_t kSecOcP1MacTruncBits = 24U;
/** @brief Bytes appended to the Authentic PDU by Profile 1 (1 + 3). */
inline constexpr std::size_t kSecOcP1OverheadBytes = 4U;
/** @brief Default number of resynchronization windows tried by the receiver (RF-001). */
inline constexpr std::uint8_t kSecOcDefaultResyncWindows = 16U;

/** @brief SecOC Profile 1 configuration. */
struct SecOcProfile1Config {
  std::uint16_t data_id = 0;                 ///< SecOCDataId (16 bit).
  std::uint8_t freshness_value_bits = 64;    ///< Full freshness length: 8..64, multiple of 8.
  std::uint8_t verify_attempts = 0;          ///< Additional candidates after a MAC failure.
  Aes128Key key{};                           ///< Demonstration key (no key management).
  /// Resynchronization candidates tried after all reconstruction candidates failed (0 = off);
  /// recovers losses of up to 256 * resync_windows PDUs (RF-001).
  std::uint8_t resync_windows = kSecOcDefaultResyncWindows;
};

/** @brief Result status of SecOC processing (SecOC verification result naming). */
enum class SecOcStatus : std::uint8_t {
  ok,                     ///< Secured PDU built / verification success.
  verification_failure,   ///< MAC mismatch (tampering, wrong key, or replay).
  freshness_failure,      ///< Freshness exhausted, or reconstruction not newer than last.
  wrong_input,            ///< Invalid configuration, too short input, or too small output.
};

/** @brief Result of a transmit operation. */
struct SecOcTxResult {
  SecOcStatus status = SecOcStatus::wrong_input;  ///< Outcome.
  std::size_t secured_length = 0;                 ///< Bytes written on success.
};

/** @brief Result of a receive operation. */
struct SecOcRxResult {
  SecOcStatus status = SecOcStatus::wrong_input;  ///< Outcome.
  std::size_t authentic_length = 0;               ///< Authentic PDU length on success.
  std::uint64_t freshness_value = 0;              ///< Accepted full freshness on success.
  bool resynchronized = false;    ///< ok only through a resynchronization candidate (RF-001).
  bool resync_exhausted = false;  ///< verification_failure after all resynchronization candidates.
};

/**
 * @brief Validate a Profile 1 configuration.
 * @return true when the freshness length is 8..64 bits and a multiple of 8.
 */
[[nodiscard]] bool secoc_profile1_config_is_valid(const SecOcProfile1Config& config) noexcept;

/**
 * @brief Compute the full 16-byte CMAC over DataToAuthenticator.
 * @param cipher Expanded key.
 * @param config Valid configuration (data ID and freshness length).
 * @param authentic Authentic PDU.
 * @param freshness Full freshness value.
 * @param mac Output tag.
 */
void secoc_profile1_mac(const Aes128& cipher, const SecOcProfile1Config& config,
                        std::span<const std::uint8_t> authentic, std::uint64_t freshness,
                        std::span<std::uint8_t, kAesBlockBytes> mac) noexcept;

/** @brief Transmit side: owns the freshness counter for one Secured PDU. */
class SecOcProfile1Tx final {
 public:
  /**
   * @brief Create a transmitter.
   * @param config Configuration (copied).
   * @param first_freshness Freshness value used for the first PDU.
   */
  explicit SecOcProfile1Tx(const SecOcProfile1Config& config,
                           std::uint64_t first_freshness = 1U) noexcept;

  /**
   * @brief Build Authentic PDU | FV(8) | MAC(24) and then increment the freshness counter.
   * @param authentic Authentic PDU.
   * @param secured Output buffer of at least authentic.size() + 4 bytes. It may start at the
   * same address as @p authentic (in-place trailer append); any other overlap is not allowed.
   * @return ok with the written length, wrong_input, or freshness_failure when exhausted.
   */
  [[nodiscard]] SecOcTxResult protect(std::span<const std::uint8_t> authentic,
                                      std::span<std::uint8_t> secured) noexcept;

  /** @return The freshness value that the next protect() will use. */
  [[nodiscard]] std::uint64_t next_freshness() const noexcept { return next_freshness_; }

 private:
  SecOcProfile1Config config_;
  Aes128 cipher_;
  std::uint64_t next_freshness_;
};

/** @brief Receive side: owns the last accepted freshness value for one Secured PDU. */
class SecOcProfile1Rx final {
 public:
  /**
   * @brief Create a receiver.
   * @param config Configuration (copied).
   * @param last_accepted Freshness value considered already accepted.
   */
  explicit SecOcProfile1Rx(const SecOcProfile1Config& config,
                           std::uint64_t last_accepted = 0U) noexcept;

  /**
   * @brief Verify a Secured PDU; on success the Authentic PDU is secured.first(length).
   * @param secured Received Secured PDU.
   * @return ok with authentic length and accepted freshness, or a failure status; the receiver
   * state changes only on success.
   */
  [[nodiscard]] SecOcRxResult verify(std::span<const std::uint8_t> secured) noexcept;

  /** @return The last accepted full freshness value. */
  [[nodiscard]] std::uint64_t last_accepted() const noexcept { return last_accepted_; }

 private:
  SecOcProfile1Config config_;
  Aes128 cipher_;
  std::uint64_t last_accepted_;
};

}  // namespace xverse::xcom_vehicle::codec

#endif  // XVERSE_XCOM_VEHICLE_CODEC_SECOC_HPP
