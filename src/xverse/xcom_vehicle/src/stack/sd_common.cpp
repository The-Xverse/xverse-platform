/**
 * @file sd_common.cpp
 * @brief Shared SOME/IP-SD stack helpers.
 */

#include "xverse/xcom_vehicle/stack/sd_common.hpp"

namespace xverse::xcom_vehicle::stack {

namespace sd = codec::someip_sd;

namespace {

bool is_multicast_address(const std::array<std::uint8_t, 4>& address) noexcept {
  return (address[0] & 0xF0U) == 0xE0U;
}

bool is_known_type(std::uint8_t type) noexcept {
  switch (static_cast<sd::OptionType>(type)) {
    case sd::OptionType::configuration:
    case sd::OptionType::load_balancing:
    case sd::OptionType::ipv4_endpoint:
    case sd::OptionType::ipv6_endpoint:
    case sd::OptionType::ipv4_multicast:
    case sd::OptionType::ipv6_multicast:
    case sd::OptionType::ipv4_sd_endpoint:
    case sd::OptionType::ipv6_sd_endpoint:
      return true;
  }
  return false;
}

}  // namespace

EntryOptions evaluate_entry_options(const sd::MessageView& view, const sd::Entry& entry) noexcept {
  EntryOptions result{};
  const bool all_exist = view.for_each_option(entry, [&](const sd::OptionView& option) {
    if (!is_known_type(option.type)) {
      if (!option.discardable) {
        result.references_valid = false;
      }
      return;
    }
    const auto type = static_cast<sd::OptionType>(option.type);
    if (type != sd::OptionType::ipv4_endpoint && type != sd::OptionType::ipv4_multicast) {
      return;  // known, not used by this profile (ignored per [PRS_SOMEIPSD_00231])
    }
    const auto ipv4 = sd::decode_ipv4_option(option);
    if (!ipv4 || (ipv4->protocol != sd::L4Protocol::udp && ipv4->protocol != sd::L4Protocol::tcp)) {
      result.references_valid = false;
      return;
    }
    if (type == sd::OptionType::ipv4_endpoint) {
      if (is_multicast_address(ipv4->address)) {
        result.references_valid = false;
        return;
      }
      if (ipv4->protocol == sd::L4Protocol::udp && !result.udp_endpoint) {
        result.udp_endpoint = Ipv4Endpoint{ipv4->address, ipv4->port};
      }
    } else {
      if (!is_multicast_address(ipv4->address) || ipv4->protocol != sd::L4Protocol::udp) {
        result.references_valid = false;
        return;
      }
      result.has_multicast = true;
    }
  });
  if (!all_exist) {
    result.references_valid = false;
  }
  return result;
}

bool find_matches(const sd::Entry& find, const ServiceIdentity& offered) noexcept {
  return (find.service_id == sd::kAnyService || find.service_id == offered.service_id) &&
         (find.instance_id == sd::kAnyInstance || find.instance_id == offered.instance_id) &&
         (find.major_version == sd::kAnyMajor || find.major_version == offered.major_version) &&
         (find.minor_version == sd::kAnyMinor || find.minor_version == offered.minor_version);
}

bool offer_matches(const sd::Entry& offer, const ServiceIdentity& required) noexcept {
  return offer.service_id == required.service_id &&
         (required.instance_id == sd::kAnyInstance || offer.instance_id == required.instance_id) &&
         (required.major_version == sd::kAnyMajor ||
          offer.major_version == required.major_version) &&
         (required.minor_version == sd::kAnyMinor ||
          offer.minor_version == required.minor_version);
}

}  // namespace xverse::xcom_vehicle::stack
