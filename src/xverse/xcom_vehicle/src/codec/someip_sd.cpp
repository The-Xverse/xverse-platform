/**
 * @file someip_sd.cpp
 * @brief SOME/IP-SD message codec (PRS SOME/IP-SD Protocol R24-11 section 5.1.2).
 */

#include "xverse/xcom_vehicle/codec/someip_sd.hpp"

#include "xverse/xcom_vehicle/codec/bytes.hpp"

namespace xverse::xcom_vehicle::codec::someip_sd {
namespace {

constexpr std::size_t kOptionHeaderBytes = 3U;  // Length (2) + Type (1)
constexpr std::size_t kIpv4OptionTotalBytes = kOptionHeaderBytes + kIpv4OptionLength;

bool is_ipv4_option_type(std::uint8_t type) noexcept {
  return type == static_cast<std::uint8_t>(OptionType::ipv4_endpoint) ||
         type == static_cast<std::uint8_t>(OptionType::ipv4_multicast) ||
         type == static_cast<std::uint8_t>(OptionType::ipv4_sd_endpoint);
}

}  // namespace

void encode_entry(const Entry& entry, std::span<std::uint8_t, kEntryBytes> out) noexcept {
  out[0] = entry.type;
  out[1] = entry.index_first;
  out[2] = entry.index_second;
  out[3] = static_cast<std::uint8_t>(((entry.count_first & 0x0FU) << 4U) |
                                     (entry.count_second & 0x0FU));
  store_be16(out, 4U, entry.service_id);
  store_be16(out, 6U, entry.instance_id);
  out[8] = entry.major_version;
  store_be24(out, 9U, entry.ttl & kTtlMax);
  if (entry.is_eventgroup_entry()) {
    out[12] = 0U;                                               // reserved (8 of 12 bits)
    out[13] = static_cast<std::uint8_t>(entry.counter & 0x0FU); // reserved 4 bits | counter
    store_be16(out, 14U, entry.eventgroup_id);
  } else {
    store_be32(out, 12U, entry.minor_version);
  }
}

Entry decode_entry(std::span<const std::uint8_t, kEntryBytes> in) noexcept {
  Entry entry{};
  entry.type = in[0];
  entry.index_first = in[1];
  entry.index_second = in[2];
  entry.count_first = static_cast<std::uint8_t>(in[3] >> 4U);
  entry.count_second = static_cast<std::uint8_t>(in[3] & 0x0FU);
  entry.service_id = load_be16(in, 4U);
  entry.instance_id = load_be16(in, 6U);
  entry.major_version = in[8];
  entry.ttl = load_be24(in, 9U);
  if (entry.is_eventgroup_entry()) {
    entry.counter = static_cast<std::uint8_t>(in[13] & 0x0FU);
    entry.eventgroup_id = load_be16(in, 14U);
  } else {
    entry.minor_version = load_be32(in, 12U);
  }
  return entry;
}

std::optional<Ipv4Option> decode_ipv4_option(const OptionView& option) noexcept {
  if (!is_ipv4_option_type(option.type) || option.length != kIpv4OptionLength ||
      option.body.size() != kIpv4OptionLength - 1U) {
    return std::nullopt;
  }
  Ipv4Option result{};
  for (std::size_t i = 0; i < 4U; ++i) {
    result.address[i] = option.body[i];
  }
  // body[4] is reserved.
  result.protocol = static_cast<L4Protocol>(option.body[5]);
  result.port = load_be16(option.body, 6U);
  return result;
}

ParseStatus MessageView::parse(const someip::Message& message, MessageView& out) noexcept {
  const someip::Header& header = message.header;
  if (header.service_id != kServiceId || header.method_id != kMethodId ||
      header.protocol_version != someip::kProtocolVersion ||
      header.message_type != someip::MessageType::notification) {
    return ParseStatus::not_sd;
  }
  const std::span<const std::uint8_t> sd = message.payload;
  if (sd.size() < kMinSdBytes) {
    return ParseStatus::too_short;
  }
  const std::uint32_t entries_length = load_be32(sd, 4U);
  const std::size_t entries_start = 8U;
  if (entries_length % kEntryBytes != 0U || entries_length > sd.size() - entries_start ||
      sd.size() - entries_start - entries_length < 4U) {
    return ParseStatus::bad_entries_length;
  }
  const std::size_t options_length_pos = entries_start + entries_length;
  const std::uint32_t options_length = load_be32(sd, options_length_pos);
  const std::size_t options_start = options_length_pos + 4U;
  if (options_length > sd.size() - options_start) {
    return ParseStatus::bad_options_length;
  }
  const auto options = sd.subspan(options_start, options_length);
  std::size_t count = 0;
  std::size_t pos = 0;
  while (pos < options.size()) {
    if (options.size() - pos < kOptionHeaderBytes + 1U) {
      return ParseStatus::bad_option;
    }
    const std::uint16_t length = load_be16(options, pos);
    if (length == 0U || length > options.size() - pos - kOptionHeaderBytes) {
      return ParseStatus::bad_option;
    }
    pos += kOptionHeaderBytes + length;
    ++count;
  }
  out.header_ = header;
  out.flags_ = sd[0];
  out.entries_ = sd.subspan(entries_start, entries_length);
  out.options_ = options;
  out.option_count_ = count;
  return ParseStatus::ok;
}

Entry MessageView::entry(std::size_t index) const noexcept {
  return decode_entry(entries_.subspan(index * kEntryBytes).first<kEntryBytes>());
}

std::optional<OptionView> MessageView::option(std::size_t index) const noexcept {
  if (index >= option_count_) {
    return std::nullopt;
  }
  std::size_t pos = 0;
  for (std::size_t i = 0; i < index; ++i) {
    pos += kOptionHeaderBytes + load_be16(options_, pos);
  }
  OptionView view{};
  view.length = load_be16(options_, pos);
  view.type = options_[pos + 2U];
  view.discardable = (options_[pos + 3U] & 0x80U) != 0U;
  view.body = options_.subspan(pos + 4U, view.length - 1U);
  return view;
}

std::optional<std::size_t> encode_message(std::span<const Entry> entries,
                                          std::span<const Ipv4Option> options,
                                          std::span<const OptionType> option_types,
                                          std::uint16_t session_id, std::uint8_t flags,
                                          std::span<std::uint8_t> out) noexcept {
  if (options.size() != option_types.size()) {
    return std::nullopt;
  }
  const std::size_t entries_length = entries.size() * kEntryBytes;
  const std::size_t options_length = options.size() * kIpv4OptionTotalBytes;
  const std::size_t sd_length = kMinSdBytes + entries_length + options_length;
  const std::size_t total = someip::kHeaderBytes + sd_length;
  if (out.size() < total) {
    return std::nullopt;
  }
  someip::Header header{};
  header.service_id = kServiceId;
  header.method_id = kMethodId;
  header.length = static_cast<std::uint32_t>(sd_length) + someip::kLengthCoveredHeaderBytes;
  header.client_id = 0U;
  header.session_id = session_id;
  header.protocol_version = someip::kProtocolVersion;
  header.interface_version = 0x01U;
  header.message_type = someip::MessageType::notification;
  header.return_code = someip::ReturnCode::ok;
  if (!someip::encode_header(header, out)) {
    return std::nullopt;
  }
  auto sd = out.subspan(someip::kHeaderBytes, sd_length);
  sd[0] = static_cast<std::uint8_t>(flags & (kFlagReboot | kFlagUnicast));
  sd[1] = 0U;
  sd[2] = 0U;
  sd[3] = 0U;
  store_be32(sd, 4U, static_cast<std::uint32_t>(entries_length));
  std::size_t pos = 8U;
  for (const Entry& entry : entries) {
    encode_entry(entry, sd.subspan(pos).first<kEntryBytes>());
    pos += kEntryBytes;
  }
  store_be32(sd, pos, static_cast<std::uint32_t>(options_length));
  pos += 4U;
  for (std::size_t i = 0; i < options.size(); ++i) {
    store_be16(sd, pos, kIpv4OptionLength);
    sd[pos + 2U] = static_cast<std::uint8_t>(option_types[i]);
    sd[pos + 3U] = 0U;  // discardable 0, reserved bits 0
    for (std::size_t b = 0; b < 4U; ++b) {
      sd[pos + 4U + b] = options[i].address[b];
    }
    sd[pos + 8U] = 0U;  // reserved
    sd[pos + 9U] = static_cast<std::uint8_t>(options[i].protocol);
    store_be16(sd, pos + 10U, options[i].port);
    pos += kIpv4OptionTotalBytes;
  }
  return total;
}

}  // namespace xverse::xcom_vehicle::codec::someip_sd
