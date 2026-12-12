/**
 * @file e2e_p11.hpp
 * @ingroup xcom_vehicle_codec
 * @brief AUTOSAR E2E Profile 11: protect and check, Data ID modes BOTH and NIBBLE.
 * @details Reference: AUTOSAR FO R24-11 PRS E2E Protocol, section 6.12.
 *  - Control fields: 4-bit counter, 8-bit CRC-8 SAE J1850, 16-bit or 12-bit Data ID
 *    ([PRS_E2E_00888], [PRS_E2E_00508]).
 *  - Counter 0..0x0E, wraps to 0; 0x0F is never sent ([PRS_E2E_00504], Figure 6.99).
 *  - Data ID modes ([PRS_E2E_00583], [PRS_E2E_00505], [PRS_E2E_00506]): BOTH puts low then high
 *    Data ID byte before the data in the CRC; NIBBLE writes the low nibble of the Data ID high byte
 *    at DataIDNibbleOffset and uses low byte, then 0x00, before the data. The CRC byte itself is
 *    never covered.
 *  - CRC computation follows Figure 6.97 (start value 0xFF with first-call false on every call
 *    and a final XOR with 0xFF, i.e. effective register start 0x00 and final XOR 0x00).
 *  - Nibble positions: an offset o addresses byte o/8, bit shift o%8 (bit 0 = least significant),
 *    which reproduces the variant 11A/11C layouts ([PRS_E2E_00540], [PRS_E2E_00541]).
 *  - Check: section 6.12.3, "Do Checks" Figure 6.110 (delta computed with wrap-around at 0x0E).
 * Implementation choices where the PRS leaves room (documented, not normative):
 *  - A received counter 0x0F (never produced by a conforming sender) is reported as error.
 *  - The check state counter starts at 0x0E so that a first received counter 0 yields ok.
 *  - State counter is updated for ok, ok_some_lost, repeated and wrong_sequence only.
 *  - MaxNoNewOrRepeatedData and SyncCounterInit appear only in the example configuration table
 *    (Table 6.46); they are not members of [PRS_E2E_00893] and are not used by section 6.12.3, so
 *    they are not part of this configuration (they belong to the legacy Profile 1/2 state logic).
 *  - Input verification requires Length == DataLength/8 (Figures 6.94 and 6.106).
 * @ownership Functions modify only the caller-owned data and state objects passed in.
 * @thread_safety A state object must not be used concurrently.
 * @failure Invalid configuration or length returns E2EResult::wrong_input without side effects.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_E2E_P11_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_E2E_P11_HPP

#include "xverse/xcom_vehicle/codec/e2e_status.hpp"

#include <cstdint>
#include <span>

namespace xverse::xcom_vehicle::codec {

/** @brief Inclusion mode of the Data ID in the CRC ([PRS_E2E_00583]). */
enum class P11DataIdMode : std::uint8_t {
  both,    ///< E2E_P11_DATAID_BOTH: 16-bit Data ID, implicitly transmitted.
  nibble,  ///< E2E_P11_DATAID_NIBBLE: 12-bit Data ID, high-byte low nibble transmitted.
};

/** @brief Profile 11 configuration ([PRS_E2E_00893]). */
struct P11Config {
  std::uint16_t data_id = 0;                        ///< Data ID (<= 0x0FFF in nibble mode).
  P11DataIdMode data_id_mode = P11DataIdMode::both; ///< Data ID mode.
  std::uint16_t crc_offset_bits = 0;                ///< CRC bit offset; multiple of 8.
  std::uint16_t counter_offset_bits = 8;            ///< Counter bit offset; multiple of 4.
  std::uint16_t data_id_nibble_offset_bits = 12;    ///< Nibble bit offset; multiple of 4.
  std::uint16_t data_length_bits = 64;              ///< Length in bits; multiple of 8, <= 256.
  std::uint8_t max_delta_counter = 1;               ///< Maximum accepted counter gap.
};

/** @brief Profile 11 protect state ([PRS_E2E_00889]). */
struct P11ProtectState {
  std::uint8_t counter = 0;  ///< Counter used for the next protected data (0..0x0E).
};

/** @brief Profile 11 check state ([PRS_E2E_00891]). */
struct P11CheckState {
  std::uint8_t counter = 0x0EU;          ///< Counter of the previously accepted data.
  E2EStatus status = E2EStatus::error;   ///< Status of the most recent check cycle.
};

/** @brief Largest counter value; the counter wraps modulo 15. */
inline constexpr std::uint8_t kP11MaxCounter = 0x0EU;

/**
 * @brief Validate a Profile 11 configuration.
 * @param config Configuration to validate.
 * @return true when offsets, length and Data ID satisfy [PRS_E2E_00893] and the header fields
 * (CRC byte, counter nibble, Data ID nibble in nibble mode) lie inside the data without overlap.
 */
[[nodiscard]] bool p11_config_is_valid(const P11Config& config) noexcept;

/**
 * @brief E2E_P11Protect: write Data ID nibble (nibble mode), counter and CRC; increment counter.
 * @param config Valid configuration.
 * @param state Sender state, advanced on success.
 * @param data Data of exactly data_length_bits/8 bytes; header fields are overwritten.
 * @return ok, or wrong_input when the configuration or length is invalid.
 */
[[nodiscard]] E2EResult p11_protect(const P11Config& config, P11ProtectState& state,
                                    std::span<std::uint8_t> data) noexcept;

/**
 * @brief E2E_P11Check: evaluate received data and update @p state.
 * @param config Valid configuration.
 * @param state Receiver state; status and counter are updated on E2EResult::ok.
 * @param data Received data; ignored when @p new_data_available is false.
 * @param new_data_available false reports no_new_data without inspecting data.
 * @return ok (consult state.status), or wrong_input (state unchanged).
 */
[[nodiscard]] E2EResult p11_check(const P11Config& config, P11CheckState& state,
                                  std::span<const std::uint8_t> data,
                                  bool new_data_available = true) noexcept;

}  // namespace xverse::xcom_vehicle::codec

#endif  // XVERSE_XCOM_VEHICLE_CODEC_E2E_P11_HPP
