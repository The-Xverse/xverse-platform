// T008: SOME/IP-SD codec: entries, options, flags, malformed input (spec FR-006).
#include "check.hpp"

#include "xverse/xcom_vehicle/codec/someip.hpp"
#include "xverse/xcom_vehicle/codec/someip_sd.hpp"

#include <array>
#include <cstdint>

namespace {

namespace someip = xverse::xcom_vehicle::codec::someip;
namespace sd = xverse::xcom_vehicle::codec::someip_sd;

constexpr sd::Ipv4Option kEndpoint{{192, 168, 1, 10}, sd::L4Protocol::udp, 30000};

bool parse(std::span<const std::uint8_t> bytes, sd::MessageView& view, sd::ParseStatus& status) {
  someip::Message message{};
  std::size_t consumed = 0;
  if (someip::decode_message(bytes, message, consumed) != someip::DecodeStatus::ok) {
    return false;
  }
  status = sd::MessageView::parse(message, view);
  return status == sd::ParseStatus::ok;
}

void offer_golden_bytes() {
  sd::MessageBuilder<4, 4> builder;
  const auto offer = sd::make_offer_service(0x1234, 0x5678, 0x01, 0x0000000A, 3);
  XCV_CHECK(builder.add_entry_with_option(offer, sd::OptionType::ipv4_endpoint, kEndpoint));
  std::array<std::uint8_t, 128> out{};
  const auto length = builder.serialize(1, sd::kFlagReboot | sd::kFlagUnicast, out);
  XCV_CHECK(length.has_value());
  XCV_CHECK_EQ(*length, 56U);
  const std::array<std::uint8_t, 56> expected = {
      0xff, 0xff, 0x81, 0x00, 0x00, 0x00, 0x00, 0x30,  // Message ID, Length 48
      0x00, 0x00, 0x00, 0x01, 0x01, 0x01, 0x02, 0x00,  // Client 0, Session 1, 1, 1, NOTIF, E_OK
      0xc0, 0x00, 0x00, 0x00,                          // Reboot | Unicast, reserved
      0x00, 0x00, 0x00, 0x10,                          // entries length 16
      0x01, 0x00, 0x00, 0x10, 0x12, 0x34, 0x56, 0x78,  // Offer, idx 0/0, #opt 1/0, svc, inst
      0x01, 0x00, 0x00, 0x03, 0x00, 0x00, 0x00, 0x0a,  // major 1, TTL 3, minor 10
      0x00, 0x00, 0x00, 0x0c,                          // options length 12
      0x00, 0x09, 0x04, 0x00, 0xc0, 0xa8, 0x01, 0x0a,  // len 9, IPv4 endpoint, 192.168.1.10
      0x00, 0x11, 0x75, 0x30};                         // reserved, UDP, port 30000
  XCV_CHECK_BYTES(std::span<const std::uint8_t>(out.data(), *length), expected);

  sd::MessageView view{};
  sd::ParseStatus status{};
  XCV_CHECK(parse(std::span<const std::uint8_t>(out.data(), *length), view, status));
  XCV_CHECK(view.reboot());
  XCV_CHECK(view.unicast());
  XCV_CHECK_EQ(view.header().session_id, 1U);
  XCV_CHECK_EQ(view.entry_count(), 1U);
  XCV_CHECK_EQ(view.option_count(), 1U);
  const auto entry = view.entry(0);
  XCV_CHECK(entry.is(sd::EntryType::offer_service));
  XCV_CHECK_EQ(entry.service_id, 0x1234U);
  XCV_CHECK_EQ(entry.instance_id, 0x5678U);
  XCV_CHECK_EQ(entry.major_version, 1U);
  XCV_CHECK_EQ(entry.ttl, 3U);
  XCV_CHECK_EQ(entry.minor_version, 10U);
  unsigned visited = 0;
  XCV_CHECK(view.for_each_option(entry, [&](const sd::OptionView& option) {
    const auto ipv4 = sd::decode_ipv4_option(option);
    XCV_CHECK(ipv4.has_value() && *ipv4 == kEndpoint);
    XCV_CHECK(!option.discardable);
    ++visited;
  }));
  XCV_CHECK_EQ(visited, 1U);
}

void eventgroup_entries() {
  auto subscribe = sd::make_subscribe(0x1234, 0x5678, 1, 0x0001, sd::kTtlInfinite, 3);
  subscribe.index_first = 0;
  subscribe.count_first = 1;
  std::array<std::uint8_t, 16> bytes{};
  sd::encode_entry(subscribe, bytes);
  const std::array<std::uint8_t, 16> expected = {0x06, 0x00, 0x00, 0x10, 0x12, 0x34, 0x56, 0x78,
                                                 0x01, 0xff, 0xff, 0xff, 0x00, 0x03, 0x00, 0x01};
  XCV_CHECK_BYTES(bytes, expected);
  const auto decoded = sd::decode_entry(bytes);
  XCV_CHECK(decoded.is(sd::EntryType::subscribe_eventgroup));
  XCV_CHECK(decoded.is_eventgroup_entry() && !decoded.is_service_entry());
  XCV_CHECK_EQ(decoded.counter, 3U);
  XCV_CHECK_EQ(decoded.eventgroup_id, 1U);
  XCV_CHECK_EQ(decoded.ttl, 0xFFFFFFU);

  // Reserved bits are ignored on reception.
  auto noisy = bytes;
  noisy[12] = 0xAB;
  noisy[13] = 0xC3;
  XCV_CHECK_EQ(sd::decode_entry(noisy).counter, 3U);

  const auto ack = sd::make_subscribe_answer(decoded, true);
  XCV_CHECK(ack.is(sd::EntryType::subscribe_eventgroup_ack));
  XCV_CHECK_EQ(ack.ttl, 0xFFFFFFU);
  XCV_CHECK_EQ(ack.counter, 3U);
  XCV_CHECK_EQ(ack.count_first, 0U);
  const auto nack = sd::make_subscribe_answer(decoded, false);
  XCV_CHECK(nack.is(sd::EntryType::subscribe_eventgroup_ack));
  XCV_CHECK_EQ(nack.ttl, 0U);

  const auto find = sd::make_find_service(0x1234, sd::kAnyInstance, sd::kAnyMajor, sd::kAnyMinor, 0);
  sd::encode_entry(find, bytes);
  const std::array<std::uint8_t, 16> find_bytes = {0x00, 0x00, 0x00, 0x00, 0x12, 0x34, 0xff, 0xff,
                                                   0xff, 0x00, 0x00, 0x00, 0xff, 0xff, 0xff, 0xff};
  XCV_CHECK_BYTES(bytes, find_bytes);
}

void multiple_entries_and_option_dedup() {
  sd::MessageBuilder<4, 4> builder;
  XCV_CHECK(builder.add_entry(sd::make_find_service(0x1111, 0xFFFF, 0xFF, 0xFFFFFFFF, 3)));
  XCV_CHECK(builder.add_entry_with_option(sd::make_offer_service(0x2222, 1, 1, 0, 3),
                                          sd::OptionType::ipv4_endpoint, kEndpoint));
  XCV_CHECK(builder.add_entry_with_option(sd::make_offer_service(0x3333, 1, 1, 0, 3),
                                          sd::OptionType::ipv4_endpoint, kEndpoint));
  const sd::Ipv4Option multicast{{239, 1, 2, 3}, sd::L4Protocol::udp, 40000};
  XCV_CHECK(builder.add_entry_with_option(sd::make_subscribe_answer(
                                              sd::make_subscribe(0x2222, 1, 1, 5, 3), true),
                                          sd::OptionType::ipv4_multicast, multicast));
  XCV_CHECK(!builder.add_entry(sd::make_offer_service(0x4444, 1, 1, 0, 3)));  // capacity 4
  std::array<std::uint8_t, 256> out{};
  const auto length = builder.serialize(7, sd::kFlagUnicast, out);
  XCV_CHECK(length.has_value());
  sd::MessageView view{};
  sd::ParseStatus status{};
  XCV_CHECK(parse(std::span<const std::uint8_t>(out.data(), *length), view, status));
  XCV_CHECK(!view.reboot());
  XCV_CHECK_EQ(view.entry_count(), 4U);
  XCV_CHECK_EQ(view.option_count(), 2U);  // shared endpoint option written once
  XCV_CHECK_EQ(view.entry(1).index_first, view.entry(2).index_first);
  const auto mc = view.option(view.entry(3).index_first);
  XCV_CHECK(mc.has_value() && mc->type == static_cast<std::uint8_t>(sd::OptionType::ipv4_multicast));
  XCV_CHECK(sd::decode_ipv4_option(*mc).has_value() && *sd::decode_ipv4_option(*mc) == multicast);
}

// Hand-built SD message: header + sd payload given as bytes.
template <std::size_t N>
std::size_t build_raw(std::array<std::uint8_t, 128>& out, const std::array<std::uint8_t, N>& sd_payload,
                      std::uint16_t method = 0x8100) {
  someip::Header header{};
  header.service_id = 0xFFFF;
  header.method_id = method;
  header.session_id = 1;
  header.interface_version = 1;
  header.message_type = someip::MessageType::notification;
  return *someip::encode_message(header, sd_payload, out);
}

void malformed_and_unknown_options() {
  std::array<std::uint8_t, 128> out{};
  sd::MessageView view{};
  sd::ParseStatus status{};

  // Too short (11 SD bytes).
  const std::array<std::uint8_t, 11> too_short{};
  XCV_CHECK(!parse(std::span<const std::uint8_t>(out.data(), build_raw(out, too_short)), view, status));
  XCV_CHECK(status == sd::ParseStatus::too_short);

  // Entries length not a multiple of 16.
  std::array<std::uint8_t, 12> bad_entries{};
  bad_entries[7] = 4;
  XCV_CHECK(!parse(std::span<const std::uint8_t>(out.data(), build_raw(out, bad_entries)), view, status));
  XCV_CHECK(status == sd::ParseStatus::bad_entries_length);

  // Entries array exceeding the message ([PRS_SOMEIPSD_00803]).
  std::array<std::uint8_t, 12> long_entries{};
  long_entries[7] = 16;
  XCV_CHECK(!parse(std::span<const std::uint8_t>(out.data(), build_raw(out, long_entries)), view, status));
  XCV_CHECK(status == sd::ParseStatus::bad_entries_length);

  // Options array exceeding the message.
  std::array<std::uint8_t, 12> long_options{};
  long_options[11] = 1;
  XCV_CHECK(!parse(std::span<const std::uint8_t>(out.data(), build_raw(out, long_options)), view, status));
  XCV_CHECK(status == sd::ParseStatus::bad_options_length);

  // Option length running past the options array.
  std::array<std::uint8_t, 16> overrun{};
  overrun[11] = 4;
  overrun[13] = 9;     // option length 9, only 1 byte follows the type
  overrun[14] = 0x04;
  XCV_CHECK(!parse(std::span<const std::uint8_t>(out.data(), build_raw(out, overrun)), view, status));
  XCV_CHECK(status == sd::ParseStatus::bad_option);

  // Option length 0.
  std::array<std::uint8_t, 16> zero_len{};
  zero_len[11] = 4;
  zero_len[14] = 0x04;
  XCV_CHECK(!parse(std::span<const std::uint8_t>(out.data(), build_raw(out, zero_len)), view, status));
  XCV_CHECK(status == sd::ParseStatus::bad_option);

  // Not an SD message (method ID).
  const std::array<std::uint8_t, 12> empty_sd{};
  XCV_CHECK(!parse(std::span<const std::uint8_t>(out.data(), build_raw(out, empty_sd, 0x8101)), view, status));
  XCV_CHECK(status == sd::ParseStatus::not_sd);

  // Empty but valid message.
  XCV_CHECK(parse(std::span<const std::uint8_t>(out.data(), build_raw(out, empty_sd)), view, status));
  XCV_CHECK_EQ(view.entry_count(), 0U);
  XCV_CHECK_EQ(view.option_count(), 0U);

  // One offer referencing options 0..1 (run 1) and index 5 with count 0 (ignored, 00834);
  // option 0 has an unknown discardable type 0x77 that is skipped by its length.
  const std::array<std::uint8_t, 47> exact = {
      0x40, 0, 0, 0,  0, 0, 0, 16,                                        // flags, entries len
      0x01, 0x00, 0x05, 0x20, 0x12, 0x34, 0x00, 0x01, 0x01, 0x00, 0x00, 0x05, 0, 0, 0, 0,
      0, 0, 0, 19,                                                        // options length
      0x00, 0x04, 0x77, 0x80, 0xAA, 0xBB, 0xCC,                           // unknown, discardable
      0x00, 0x09, 0x04, 0x00, 10, 0, 0, 1, 0x00, 0x11, 0x12, 0x34};       // IPv4 endpoint
  XCV_CHECK(parse(std::span<const std::uint8_t>(out.data(), build_raw(out, exact)), view, status));
  XCV_CHECK_EQ(view.option_count(), 2U);
  const auto unknown = view.option(0);
  XCV_CHECK(unknown.has_value() && unknown->type == 0x77U && unknown->discardable &&
            unknown->body.size() == 3U);
  XCV_CHECK(!sd::decode_ipv4_option(*unknown).has_value());
  const auto endpoint = sd::decode_ipv4_option(*view.option(1));
  XCV_CHECK(endpoint.has_value() && endpoint->port == 0x1234U && endpoint->address[0] == 10U);
  unsigned visited = 0;
  XCV_CHECK(view.for_each_option(view.entry(0), [&](const sd::OptionView&) { ++visited; }));
  XCV_CHECK_EQ(visited, 2U);
  XCV_CHECK(!view.option(2).has_value());

  // An entry referencing a missing option is detected.
  auto entry = view.entry(0);
  entry.index_second = 1;
  entry.count_second = 2;  // options 1..2, option 2 missing
  XCV_CHECK(!view.for_each_option(entry, [](const sd::OptionView&) {}));
}

}  // namespace

int xcv_suite_codec_someip_sd() {
  xcv_test::begin("codec.someip_sd");
  offer_golden_bytes();
  eventgroup_entries();
  multiple_entries_and_option_dedup();
  malformed_and_unknown_options();
  return xcv_test::end();
}

XCV_TEST_MAIN(xcv_suite_codec_someip_sd)
