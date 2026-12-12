/**
 * @file protected_pdu.hpp
 * @ingroup xcom_vehicle_stack
 * @brief Protected-PDU pipeline: transmit = E2E protect then SecOC; receive = SecOC verify then
 * E2E check, with per-status counters (spec FR-011).
 * @details The E2E header lives inside the Authentic PDU at the configured offsets; SecOC
 * (Profile 1) appends its 4-byte trailer to the Authentic PDU. On reception, a SecOC failure
 * discards the PDU before E2E evaluation (the E2E state does not advance); E2E statuses other
 * than ok/ok_some_lost reject the PDU. Rejected PDUs are never returned as valid data.
 * @ownership The pipeline owns copies of its configuration and protection state.
 * @thread_safety Objects must not be used concurrently.
 * @failure Failures are reported in PduTxResult/PduRxResult and counted.
 */

#ifndef XVERSE_XCOM_VEHICLE_STACK_PROTECTED_PDU_HPP
#define XVERSE_XCOM_VEHICLE_STACK_PROTECTED_PDU_HPP

#include "xverse/xcom_vehicle/codec/e2e_p05.hpp"
#include "xverse/xcom_vehicle/codec/e2e_p11.hpp"
#include "xverse/xcom_vehicle/codec/e2e_status.hpp"
#include "xverse/xcom_vehicle/codec/secoc.hpp"

#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xverse::xcom_vehicle::stack {

/** @brief E2E profile selection. */
enum class E2EProfile : std::uint8_t { none, p05, p11 };

/** @brief Pipeline configuration. */
struct ProtectedPduConfig {
  E2EProfile e2e = E2EProfile::none;     ///< E2E profile, or none.
  codec::P05Config p05{};                ///< Used when e2e == p05.
  codec::P11Config p11{};                ///< Used when e2e == p11.
  bool secoc = false;                    ///< Append/verify SecOC Profile 1.
  codec::SecOcProfile1Config secoc_config{};  ///< Used when secoc is true.
};

/** @brief Counters per outcome. */
struct ProtectedPduCounters {
  std::uint32_t tx_protected = 0;
  std::uint32_t tx_failed = 0;
  std::uint32_t rx_secoc_ok = 0;
  std::uint32_t rx_secoc_verification_failure = 0;
  std::uint32_t rx_secoc_freshness_failure = 0;
  std::uint32_t rx_secoc_wrong_input = 0;
  std::uint32_t rx_e2e_ok = 0;
  std::uint32_t rx_e2e_ok_some_lost = 0;
  std::uint32_t rx_e2e_no_new_data = 0;
  std::uint32_t rx_e2e_error = 0;
  std::uint32_t rx_e2e_repeated = 0;
  std::uint32_t rx_e2e_wrong_sequence = 0;
  std::uint32_t rx_e2e_wrong_input = 0;
  std::uint32_t rx_delivered = 0;
  std::uint32_t rx_rejected = 0;
  /// SecOC acceptances that needed a resynchronization window (loss > 255 PDUs, RF-001).
  std::uint32_t rx_secoc_resynchronized = 0;
  /// SecOC verification failures after all resynchronization windows: a desynchronized
  /// freshness value (gap beyond the windows, one-sided restart) or a forged/replayed PDU.
  std::uint32_t rx_secoc_resync_exhausted = 0;
};

/** @brief Transmit result. */
struct PduTxResult {
  bool ok = false;          ///< true when @p out holds a protected PDU.
  std::size_t length = 0;   ///< Protected PDU length.
};

/** @brief Receive result. */
struct PduRxResult {
  bool delivered = false;                           ///< true only for valid data.
  std::optional<codec::E2EStatus> e2e{};            ///< E2E status when evaluated.
  std::optional<codec::SecOcStatus> secoc{};        ///< SecOC status when evaluated.
  std::span<const std::uint8_t> authentic{};        ///< Authentic PDU; empty unless delivered.
};

/**
 * @brief Validate a pipeline configuration.
 * @return true when the selected E2E and SecOC configurations are valid.
 */
[[nodiscard]] bool protected_pdu_config_is_valid(const ProtectedPduConfig& config) noexcept;

/**
 * @brief Bytes of the protected PDU for an Authentic PDU of @p authentic_length.
 * @return authentic_length (+4 with SecOC).
 */
[[nodiscard]] std::size_t protected_pdu_length(const ProtectedPduConfig& config,
                                               std::size_t authentic_length) noexcept;

/** @brief Sender side of one protected PDU. */
class ProtectedPduTx final {
 public:
  /**
   * @param config Configuration (copied).
   * @param first_freshness First SecOC freshness value.
   */
  explicit ProtectedPduTx(const ProtectedPduConfig& config, std::uint64_t first_freshness = 1U) noexcept;

  /**
   * @brief Copy @p authentic into @p out, apply E2E protect in place, then append SecOC.
   * @param authentic Authentic PDU including space for the E2E header.
   * @param out Output buffer; must not overlap @p authentic.
   * @return Result; on failure @p out content is unspecified.
   */
  [[nodiscard]] PduTxResult protect(std::span<const std::uint8_t> authentic,
                                    std::span<std::uint8_t> out) noexcept;

  /** @return Counters. */
  [[nodiscard]] const ProtectedPduCounters& counters() const noexcept { return counters_; }

 private:
  ProtectedPduConfig config_;
  codec::P05ProtectState p05_{};
  codec::P11ProtectState p11_{};
  std::optional<codec::SecOcProfile1Tx> secoc_{};
  ProtectedPduCounters counters_{};
};

/** @brief Receiver side of one protected PDU. */
class ProtectedPduRx final {
 public:
  /**
   * @param config Configuration (copied).
   * @param last_accepted_freshness Initial SecOC last-accepted freshness value.
   */
  explicit ProtectedPduRx(const ProtectedPduConfig& config,
                          std::uint64_t last_accepted_freshness = 0U) noexcept;

  /**
   * @brief Verify SecOC, then check E2E.
   * @param pdu Received protected PDU.
   * @return Result; authentic references @p pdu when delivered.
   */
  [[nodiscard]] PduRxResult receive(std::span<const std::uint8_t> pdu) noexcept;

  /**
   * @brief Report a cycle without new data to the E2E check (E2E statuses only).
   * @return Result with e2e == no_new_data when an E2E profile is configured.
   */
  [[nodiscard]] PduRxResult no_new_data() noexcept;

  /** @return Counters. */
  [[nodiscard]] const ProtectedPduCounters& counters() const noexcept { return counters_; }

 private:
  [[nodiscard]] PduRxResult check_e2e(std::span<const std::uint8_t> authentic, bool new_data) noexcept;
  void count_e2e(codec::E2EStatus status) noexcept;

  ProtectedPduConfig config_;
  codec::P05CheckState p05_{};
  codec::P11CheckState p11_{};
  std::optional<codec::SecOcProfile1Rx> secoc_{};
  ProtectedPduCounters counters_{};
};

}  // namespace xverse::xcom_vehicle::stack

#endif  // XVERSE_XCOM_VEHICLE_STACK_PROTECTED_PDU_HPP
