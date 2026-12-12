/**
 * @file e2e_p05.hpp
 * @ingroup xcom_vehicle_codec
 * @brief AUTOSAR E2E Profile 5: protect and check.
 * @details Reference: AUTOSAR FO R24-11 PRS E2E Protocol, section 6.8.
 *  - Header: 16-bit CRC little endian at Offset, 8-bit counter at Offset+2 ([PRS_E2E_00877],
 *    section 6.8.1).
 *  - Counter starts at 0 and wraps 0xFF -> 0 ([PRS_E2E_00397]).
 *  - CRC: CRC-16 CCITT-FALSE ([PRS_E2E_00400]) over Data[0..Offset), Data[Offset+2..Length),
 *    then Data ID low byte, then Data ID high byte ([PRS_E2E_00401], Figure 6.79).
 *  - Check: generic "Do Checks" step ([PRS_E2E_00416] referring to Figure 6.21).
 * Implementation choices where the PRS leaves room (documented, not normative):
 *  - The check state counter starts at 0xFF so that a first received counter 0 yields ok. The
 *    PRS defines the member but not its initial value.
 *  - State counter is updated for every outcome reached after a CRC/Data ID match (ok,
 *    ok_some_lost, repeated, wrong_sequence) and not for error/no_new_data, following the
 *    position of "State->Counter = ReceivedCounter" in Figure 6.21.
 *  - Input verification requires Length == DataLength/8 (Profile 5 has a fixed length,
 *    [PRS_E2E_00881]).
 * @ownership Functions modify only the caller-owned data and state objects passed in.
 * @thread_safety A state object must not be used concurrently.
 * @failure Invalid configuration or length returns E2EResult::wrong_input without side effects.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_E2E_P05_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_E2E_P05_HPP

#include "xverse/xcom_vehicle/codec/e2e_status.hpp"

#include <cstdint>
#include <span>

namespace xverse::xcom_vehicle::codec {

/** @brief Profile 5 configuration ([PRS_E2E_00881]). */
struct P05Config {
  std::uint16_t data_id = 0;             ///< System-unique Data ID (implicitly transmitted).
  std::uint32_t offset_bits = 0;         ///< Bit offset of the header; multiple of 8.
  std::uint32_t data_length_bits = 24;   ///< Data length in bits; 24 <= value <= 4096*8.
  std::uint8_t max_delta_counter = 1;    ///< Maximum accepted counter gap.
};

/** @brief Profile 5 protect state ([PRS_E2E_00878]). */
struct P05ProtectState {
  std::uint8_t counter = 0;  ///< Counter used for the next protected data.
};

/** @brief Profile 5 check state ([PRS_E2E_00879]). */
struct P05CheckState {
  std::uint8_t counter = 0xFFU;           ///< Counter of the previously accepted data.
  E2EStatus status = E2EStatus::error;    ///< Status of the most recent check cycle.
};

/** @brief Header size in bytes (CRC 2 + counter 1). */
inline constexpr std::uint32_t kP05HeaderBytes = 3U;

/**
 * @brief Validate a Profile 5 configuration.
 * @param config Configuration to validate.
 * @return true when offset and length satisfy [PRS_E2E_00881].
 */
[[nodiscard]] bool p05_config_is_valid(const P05Config& config) noexcept;

/**
 * @brief E2E_P05Protect: write counter and CRC into @p data, then increment the counter.
 * @param config Valid configuration.
 * @param state Sender state, advanced on success.
 * @param data Data of exactly data_length_bits/8 bytes; header bytes are overwritten.
 * @return ok, or wrong_input when the configuration or length is invalid.
 */
[[nodiscard]] E2EResult p05_protect(const P05Config& config, P05ProtectState& state,
                                    std::span<std::uint8_t> data) noexcept;

/**
 * @brief E2E_P05Check: evaluate received data and update @p state.
 * @param config Valid configuration.
 * @param state Receiver state; status and counter are updated on E2EResult::ok.
 * @param data Received data; ignored when @p new_data_available is false.
 * @param new_data_available false reports no_new_data without inspecting data.
 * @return ok (consult state.status), or wrong_input (state unchanged).
 */
[[nodiscard]] E2EResult p05_check(const P05Config& config, P05CheckState& state,
                                  std::span<const std::uint8_t> data,
                                  bool new_data_available = true) noexcept;

}  // namespace xverse::xcom_vehicle::codec

#endif  // XVERSE_XCOM_VEHICLE_CODEC_E2E_P05_HPP
