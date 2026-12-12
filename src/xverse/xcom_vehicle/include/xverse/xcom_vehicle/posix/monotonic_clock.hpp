/**
 * @file monotonic_clock.hpp
 * @ingroup xcom_vehicle_posix
 * @brief CLOCK_MONOTONIC implementation of stack::Clock (T032).
 * @thread_safety Stateless; safe from any thread.
 * @failure clock_gettime(CLOCK_MONOTONIC) cannot fail on Linux; 0 is returned if it does.
 */

#ifndef XVERSE_XCOM_VEHICLE_POSIX_MONOTONIC_CLOCK_HPP
#define XVERSE_XCOM_VEHICLE_POSIX_MONOTONIC_CLOCK_HPP

#include "xverse/xcom_vehicle/stack/io_port.hpp"

#include <cstdint>

namespace xverse::xcom_vehicle::posix {

/** @brief Monotonic millisecond clock (CLOCK_MONOTONIC). */
class MonotonicClock final : public stack::Clock {
 public:
  MonotonicClock() noexcept = default;
  ~MonotonicClock() = default;
  [[nodiscard]] std::uint64_t now_ms() const noexcept override;
};

}  // namespace xverse::xcom_vehicle::posix

#endif  // XVERSE_XCOM_VEHICLE_POSIX_MONOTONIC_CLOCK_HPP
