// CLOCK_MONOTONIC Clock (capability 026, T032).
#include "xverse/xcom_vehicle/posix/monotonic_clock.hpp"

#include <ctime>

namespace xverse::xcom_vehicle::posix {

std::uint64_t MonotonicClock::now_ms() const noexcept {
  timespec now{};
  if (::clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
    return 0U;
  }
  return static_cast<std::uint64_t>(now.tv_sec) * 1000U +
         static_cast<std::uint64_t>(now.tv_nsec) / 1000000U;
}

}  // namespace xverse::xcom_vehicle::posix
