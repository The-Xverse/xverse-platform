/**
 * @file sd_common.hpp
 * @ingroup xcom_vehicle_stack
 * @brief Shared SOME/IP-SD stack types: timing, service identity, option evaluation.
 * @details Timing parameters follow PRS SOME/IP-SD R24-11 Table 6.1 (INITIAL_DELAY_MIN/MAX,
 * REPETITIONS_BASE_DELAY, REPETITIONS_MAX, CYCLIC_OFFER_DELAY, REQUEST_RESPONSE_DELAY,
 * SUBSCRIBE_RETRY_MAX/DELAY, SD_PORT, SD_MULTICAST_IP).
 * @ownership Plain values; functions read caller-owned views.
 * @thread_safety Reentrant.
 * @failure Functions report failures through their result types.
 */

#ifndef XVERSE_XCOM_VEHICLE_STACK_SD_COMMON_HPP
#define XVERSE_XCOM_VEHICLE_STACK_SD_COMMON_HPP

#include "xverse/xcom_vehicle/codec/someip_sd.hpp"
#include "xverse/xcom_vehicle/stack/io_port.hpp"

#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xverse::xcom_vehicle::stack {

/** @brief Size of the internal SD transmit/receive buffers (UDP payload, IPv4 MTU 1500). */
inline constexpr std::size_t kSdBufferBytes = 1472U;

/** @brief SD timing configuration (milliseconds unless noted). */
struct SdTiming {
  std::uint32_t initial_delay_min_ms = 0;            ///< INITIAL_DELAY_MIN
  std::uint32_t initial_delay_max_ms = 0;            ///< INITIAL_DELAY_MAX
  std::uint32_t repetitions_base_delay_ms = 100;     ///< REPETITIONS_BASE_DELAY
  std::uint8_t repetitions_max = 3;                  ///< REPETITIONS_MAX
  std::uint32_t cyclic_offer_delay_ms = 1000;        ///< CYCLIC_OFFER_DELAY (0: no cyclic offers)
  std::uint32_t request_response_delay_min_ms = 0;   ///< REQUEST_RESPONSE_DELAY minimum
  std::uint32_t request_response_delay_max_ms = 0;   ///< REQUEST_RESPONSE_DELAY maximum
};

/** @brief Service instance identity and versions. */
struct ServiceIdentity {
  std::uint16_t service_id = 0;     ///< Service ID.
  std::uint16_t instance_id = 0;    ///< Instance ID (client: 0xFFFF = any).
  std::uint8_t major_version = 0;   ///< Major version (client: 0xFF = any).
  std::uint32_t minor_version = 0;  ///< Minor version (client: 0xFFFFFFFF = any).
};

/** @brief SD send/announcement phases ([PRS_SOMEIPSD_00395]). */
enum class SdPhase : std::uint8_t { down, initial_wait, repetition, main };

/** @brief Default SD multicast group used by the profile (configurable). */
inline constexpr Ipv4Endpoint kDefaultSdMulticast{{224U, 224U, 224U, 245U},
                                                  codec::someip_sd::kDefaultPort};

/** @brief Result of evaluating the options referenced by one entry. */
struct EntryOptions {
  bool references_valid = true;            ///< All referenced options exist and are acceptable.
  std::optional<Ipv4Endpoint> udp_endpoint;///< First IPv4 Endpoint option with UDP.
  bool has_multicast = false;              ///< An IPv4 Multicast option is referenced.
};

/**
 * @brief Evaluate the options referenced by @p entry ([PRS_SOMEIPSD_00130], [PRS_SOMEIPSD_00231]).
 * @details Invalid when a referenced option is missing, an IPv4 option has a wrong length or an
 * L4 protocol other than TCP/UDP, an endpoint option carries a multicast address, a multicast
 * option carries a unicast address, or a non-discardable option has an unknown type. Options of
 * known but unused types (configuration, load balancing, TCP endpoints, IPv6) are accepted and
 * ignored.
 * @param view Message containing the entry.
 * @param entry Entry whose runs are evaluated.
 * @return Evaluation result.
 */
[[nodiscard]] EntryOptions evaluate_entry_options(const codec::someip_sd::MessageView& view,
                                                  const codec::someip_sd::Entry& entry) noexcept;

/**
 * @brief FindService matching ([PRS_SOMEIPSD_00825]).
 * @return true when @p find selects @p offered (wildcards 0xFFFF/0xFFFF/0xFF/0xFFFFFFFF).
 */
[[nodiscard]] bool find_matches(const codec::someip_sd::Entry& find,
                                const ServiceIdentity& offered) noexcept;

/**
 * @brief Initial OfferService matching on the client ([PRS_SOMEIPSD_00826]).
 * @return true when @p offer satisfies @p required (wildcards in @p required).
 */
[[nodiscard]] bool offer_matches(const codec::someip_sd::Entry& offer,
                                 const ServiceIdentity& required) noexcept;

/**
 * @brief Convert a duration in seconds (24-bit TTL) to an absolute deadline.
 * @return Deadline in ms, or UINT64_MAX for the infinite TTL 0xFFFFFF.
 */
[[nodiscard]] constexpr std::uint64_t ttl_deadline(std::uint64_t now_ms, std::uint32_t ttl_s) noexcept {
  return ttl_s >= codec::someip_sd::kTtlInfinite ? ~std::uint64_t{0}
                                                 : now_ms + static_cast<std::uint64_t>(ttl_s) * 1000U;
}

}  // namespace xverse::xcom_vehicle::stack

#endif  // XVERSE_XCOM_VEHICLE_STACK_SD_COMMON_HPP
