/**
 * @file e2e_status.hpp
 * @ingroup xcom_vehicle_codec
 * @brief AUTOSAR E2E check status and function result types shared by Profiles 5 and 11.
 * @details Status names follow AUTOSAR FO R24-11 PRS E2E Protocol [PRS_E2E_00880] (Profile 5)
 * and [PRS_E2E_00892] (Profile 11). Function results follow the protect/check return values
 * E2E_E_OK and E2E_E_INPUTERR_WRONG (Figures 6.78, 6.82, 6.93, 6.105); the null-input result has
 * no equivalent because spans cannot be null with a non-zero length.
 * @thread_safety Plain value types.
 * @failure Not applicable.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_E2E_STATUS_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_E2E_STATUS_HPP

#include <cstdint>

namespace xverse::xcom_vehicle::codec {

/** @brief Result of one E2E check cycle (E2E_PXXSTATUS_*). */
enum class E2EStatus : std::uint8_t {
  ok,              ///< Checks passed, counter incremented by exactly 1 (state type OK).
  no_new_data,     ///< Check invoked without new data (state type Error).
  error,           ///< CRC, Data ID or other non-counter failure (state type Error).
  repeated,        ///< Checks passed but the counter repeated (state type Error).
  ok_some_lost,    ///< Checks passed, counter gap within MaxDeltaCounter (state type OK).
  wrong_sequence,  ///< Checks passed but the counter gap exceeded MaxDeltaCounter (Error).
};

/** @brief Function-level result of protect/check calls. */
enum class E2EResult : std::uint8_t {
  ok,           ///< E2E_E_OK: the function ran; for check, consult the status.
  wrong_input,  ///< E2E_E_INPUTERR_WRONG: configuration or length mismatch; nothing done.
};

/**
 * @brief Whether a status allows the received data to be used as valid.
 * @param status Check status.
 * @return true only for the OK-type statuses ok and ok_some_lost.
 */
[[nodiscard]] constexpr bool e2e_status_is_valid(E2EStatus status) noexcept {
  return status == E2EStatus::ok || status == E2EStatus::ok_some_lost;
}

}  // namespace xverse::xcom_vehicle::codec

#endif  // XVERSE_XCOM_VEHICLE_CODEC_E2E_STATUS_HPP
