// Shared helpers of the capability-026 provider tests (T030, T031). Test code: heap and
// exceptions are allowed here; the providers themselves use neither.
#ifndef XVERSE_XCOM_VEHICLE_TESTS_PROVIDER_TEST_SUPPORT_HPP
#define XVERSE_XCOM_VEHICLE_TESTS_PROVIDER_TEST_SUPPORT_HPP

#include "core_matrix/test_support.hpp"
#include "xverse/xcom/provider.hpp"
#include "xverse/xcom_vehicle/codec/canfd.hpp"

#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <functional>
#include <net/if.h>
#include <optional>
#include <string_view>
#include <thread>
#include <vector>

namespace xcvt {

using namespace xverse::xcom;  // NOLINT(google-build-using-namespace): test-local brevity

inline constexpr std::uint8_t kEventInteractions =
    interaction_capability_bit(InteractionKind::message_event) |
    interaction_capability_bit(InteractionKind::signal_state_update);

inline ProviderDescriptor descriptor(std::string_view provider_id, std::size_t maximum_payload,
                                     std::size_t routes = 4U, std::size_t queue = 8U,
                                     std::uint8_t interactions = kEventInteractions,
                                     std::uint8_t delivery = delivery_capability_bit(DeliveryCapability::best_effort)) {
  return *ProviderDescriptor::create(
              {provider_id, "1.0.0", "source.xverse.xcom-vehicle.tests", interactions, delivery,
               static_cast<std::uint8_t>(ordering_capability_bit(OrderingCapability::per_route_fifo) |
                                         ordering_capability_bit(OrderingCapability::unordered)),
               maximum_payload, routes, queue})
              .value();
}

inline const char* can_interface() {
  const char* name = std::getenv("XCV_CAN_IF");
  return name != nullptr && name[0] != '\0' ? name : "vcan0";
}

inline bool can_available() { return ::if_nametoindex(can_interface()) != 0U; }

inline std::vector<std::uint8_t> bytes_of(const CommunicationItem& item) {
  std::vector<std::uint8_t> out;
  for (const std::byte b : item.payload().bytes()) out.push_back(std::to_integer<std::uint8_t>(b));
  return out;
}

inline std::vector<std::byte> to_bytes(const std::vector<std::uint8_t>& in) {
  std::vector<std::byte> out;
  for (const std::uint8_t b : in) out.push_back(std::byte{b});
  return out;
}

inline Result<CommunicationItem> make_item(const test::CoreStackFixture& fixture, unsigned sequence,
                                           const std::vector<std::uint8_t>& payload) {
  const auto bytes = to_bytes(payload);
  return fixture.item_with_payload(sequence, bytes);
}

/// Receive until @p count items arrived or @p timeout_ms elapsed; @p idle runs between polls.
inline std::vector<std::vector<std::uint8_t>> receive_items(test::CoreStackFixture& fixture, std::size_t count,
                                                            int timeout_ms, const std::function<void()>& idle,
                                                            std::vector<OriginKind>* origins = nullptr) {
  std::vector<std::vector<std::uint8_t>> items;
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout_ms);
  while (items.size() < count && std::chrono::steady_clock::now() < deadline) {
    const auto received = fixture.receive();
    if (received.has_value()) {
      items.push_back(bytes_of(*received.value()));
      if (origins != nullptr) origins->push_back(received.value()->origin());
      continue;
    }
    if (idle) idle();
    std::this_thread::sleep_for(std::chrono::milliseconds(2));
  }
  return items;
}

/// Poll @p condition with @p step between attempts.
inline bool eventually(const std::function<bool()>& condition, int timeout_ms, const std::function<void()>& step) {
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout_ms);
  while (std::chrono::steady_clock::now() < deadline) {
    if (step) step();
    if (condition()) return true;
    std::this_thread::sleep_for(std::chrono::milliseconds(2));
  }
  return condition();
}

}  // namespace xcvt

#endif  // XVERSE_XCOM_VEHICLE_TESTS_PROVIDER_TEST_SUPPORT_HPP
