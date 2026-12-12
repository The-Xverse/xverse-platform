/**
 * @file someip_sd.hpp
 * @ingroup xcom_vehicle_codec
 * @brief SOME/IP Service Discovery message codec: header, entries and IPv4 options.
 * @details Reference: AUTOSAR FO R24-11 PRS SOME/IP Service Discovery Protocol, section 5.1.2.
 *  - SOME/IP header for SD [PRS_SOMEIPSD_00251]: Message ID 0xFFFF8100 ([PRS_SOMEIPSD_00250],
 *    [PRS_SOMEIPSD_00152]), Client ID 0 ([PRS_SOMEIPSD_00154]), protocol version 1
 *    ([PRS_SOMEIPSD_00161]), interface version 1 ([PRS_SOMEIPSD_00162]), message type
 *    NOTIFICATION ([PRS_SOMEIPSD_00163]), return code E_OK ([PRS_SOMEIPSD_00164]); session ID
 *    starts at 1, never 0 ([PRS_SOMEIPSD_00158], [PRS_SOMEIPSD_00159]).
 *  - SD header: flags (Reboot 0x80 [PRS_SOMEIPSD_00254], Unicast 0x40 [PRS_SOMEIPSD_00259]; other
 *    bits sent as 0 and ignored [PRS_SOMEIPSD_00702]), 24 reserved bits [PRS_SOMEIPSD_00261],
 *    entries array and options array each preceded by a uint32 byte length
 *    [PRS_SOMEIPSD_00265].
 *  - Entries: 16 bytes. Service entries [PRS_SOMEIPSD_00268]: type, index 1st/2nd option run,
 *    number of options 1/2 (4 bits each), service ID, instance ID, major version, TTL (24 bit),
 *    minor version (32 bit). Eventgroup entries [PRS_SOMEIPSD_00270]: as above but reserved (12
 *    bit), counter (4 bit), eventgroup ID (16 bit) in place of the minor version.
 *  - Entry types: FindService 0x00 [PRS_SOMEIPSD_00351], OfferService 0x01 (StopOffer = TTL 0)
 *    [PRS_SOMEIPSD_00356], [PRS_SOMEIPSD_00364], SubscribeEventgroup 0x06 (StopSubscribe =
 *    TTL 0) [PRS_SOMEIPSD_00386], [PRS_SOMEIPSD_00389], SubscribeEventgroupAck 0x07 (Nack =
 *    TTL 0) [PRS_SOMEIPSD_00391], [PRS_SOMEIPSD_00394].
 *  - Options start with Length (uint16, bytes after the Type field), Type (uint8) and a byte
 *    holding the discardable flag in its most significant bit [PRS_SOMEIPSD_00273],
 *    [PRS_SOMEIPSD_00276]. IPv4 Endpoint (0x04) and IPv4 Multicast (0x14) options have length 9:
 *    flags, IPv4 address (4), reserved (1), L4 protocol (TCP 0x06, UDP 0x11), port (2)
 *    [PRS_SOMEIPSD_00307], [PRS_SOMEIPSD_00326]. IPv4 SD Endpoint (0x24) has the same layout
 *    [PRS_SOMEIPSD_00552]. Unknown option types are skipped by their length.
 *  - Receiver checks: at least 12 SD bytes [PRS_SOMEIPSD_00125]; entries array within the
 *    message [PRS_SOMEIPSD_00803]; referenced options exist [PRS_SOMEIPSD_00130]; empty runs
 *    ignore their index [PRS_SOMEIPSD_00834].
 * @ownership MessageView references, but does not own, the received buffer.
 * @lifetime Views and option bodies are valid while the source buffer is unchanged.
 * @thread_safety Reentrant; a MessageBuilder must not be used concurrently.
 * @failure Parsing returns ParseStatus; building returns std::nullopt/false on capacity limits.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_SOMEIP_SD_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_SOMEIP_SD_HPP

#include "xverse/xcom_vehicle/codec/someip.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

namespace xverse::xcom_vehicle::codec::someip_sd {

inline constexpr std::uint16_t kServiceId = 0xFFFFU;   ///< [PRS_SOMEIPSD_00250]
inline constexpr std::uint16_t kMethodId = 0x8100U;    ///< [PRS_SOMEIPSD_00152]
inline constexpr std::uint16_t kDefaultPort = 30490U;  ///< SD_PORT default (Table 6.1)
inline constexpr std::uint8_t kFlagReboot = 0x80U;     ///< [PRS_SOMEIPSD_00254]
inline constexpr std::uint8_t kFlagUnicast = 0x40U;    ///< [PRS_SOMEIPSD_00259]
inline constexpr std::size_t kEntryBytes = 16U;        ///< [PRS_SOMEIPSD_00268]
inline constexpr std::size_t kMinSdBytes = 12U;        ///< [PRS_SOMEIPSD_00125]
inline constexpr std::uint32_t kTtlInfinite = 0xFFFFFFU;
inline constexpr std::uint32_t kTtlMax = 0xFFFFFFU;
inline constexpr std::uint16_t kAnyService = 0xFFFFU;   ///< [PRS_SOMEIPSD_00825]
inline constexpr std::uint16_t kAnyInstance = 0xFFFFU;  ///< [PRS_SOMEIPSD_00351]
inline constexpr std::uint8_t kAnyMajor = 0xFFU;        ///< [PRS_SOMEIPSD_00351]
inline constexpr std::uint32_t kAnyMinor = 0xFFFFFFFFU; ///< [PRS_SOMEIPSD_00351]
inline constexpr std::uint16_t kIpv4OptionLength = 0x0009U;

/** @brief Entry type field values. */
enum class EntryType : std::uint8_t {
  find_service = 0x00U,
  offer_service = 0x01U,
  subscribe_eventgroup = 0x06U,
  subscribe_eventgroup_ack = 0x07U,
};

/** @brief Option type field values (section 5.1.2.4). */
enum class OptionType : std::uint8_t {
  configuration = 0x01U,
  load_balancing = 0x02U,
  ipv4_endpoint = 0x04U,
  ipv6_endpoint = 0x06U,
  ipv4_multicast = 0x14U,
  ipv6_multicast = 0x16U,
  ipv4_sd_endpoint = 0x24U,
  ipv6_sd_endpoint = 0x26U,
};

/** @brief Transport protocol (IANA numbers). */
enum class L4Protocol : std::uint8_t { tcp = 0x06U, udp = 0x11U };

/** @brief One 16-byte entry, service or eventgroup form. */
struct Entry {
  std::uint8_t type = 0;               ///< Raw type (see EntryType); unknown types are kept.
  std::uint8_t index_first = 0;        ///< Index first option run.
  std::uint8_t index_second = 0;       ///< Index second option run.
  std::uint8_t count_first = 0;        ///< Number of options 1 (0..15).
  std::uint8_t count_second = 0;       ///< Number of options 2 (0..15).
  std::uint16_t service_id = 0;        ///< Service ID.
  std::uint16_t instance_id = 0;       ///< Instance ID.
  std::uint8_t major_version = 0;      ///< Major version.
  std::uint32_t ttl = 0;               ///< TTL in seconds (24 bit).
  std::uint32_t minor_version = 0;     ///< Service entries only.
  std::uint8_t counter = 0;            ///< Eventgroup entries only (4 bit).
  std::uint16_t eventgroup_id = 0;     ///< Eventgroup entries only.

  /** @return true for FindService/OfferService types. */
  [[nodiscard]] constexpr bool is_service_entry() const noexcept { return type <= 0x01U; }
  /** @return true for Subscribe/SubscribeAck types. */
  [[nodiscard]] constexpr bool is_eventgroup_entry() const noexcept {
    return type == 0x06U || type == 0x07U;
  }
  /** @return true when the type matches @p expected. */
  [[nodiscard]] constexpr bool is(EntryType expected) const noexcept {
    return type == static_cast<std::uint8_t>(expected);
  }
};

/** @brief IPv4 endpoint, multicast or SD endpoint option content. */
struct Ipv4Option {
  std::array<std::uint8_t, 4> address{};  ///< IPv4 address in network order.
  L4Protocol protocol = L4Protocol::udp;  ///< Transport protocol.
  std::uint16_t port = 0;                 ///< Port number.

  /** @return true when all fields are equal. */
  [[nodiscard]] constexpr bool operator==(const Ipv4Option&) const noexcept = default;
};

/** @brief Raw view of one option. */
struct OptionView {
  std::uint16_t length = 0;                 ///< Length field (bytes after Type).
  std::uint8_t type = 0;                    ///< Raw type.
  bool discardable = false;                 ///< Discardable flag.
  std::span<const std::uint8_t> body{};     ///< length - 1 bytes after the flags byte.
};

/** @brief Parsing outcome. */
enum class ParseStatus : std::uint8_t {
  ok,
  not_sd,             ///< SOME/IP header is not an SD message (ID, version or type mismatch).
  too_short,          ///< Fewer than 12 SD bytes ([PRS_SOMEIPSD_00125]).
  bad_entries_length, ///< Entries array exceeds the message or is not a multiple of 16.
  bad_options_length, ///< Options length field missing or exceeding the message.
  bad_option,         ///< An option length runs past the options array or is 0.
};

/**
 * @brief Encode one entry into 16 bytes.
 * @param entry Entry; service fields or eventgroup fields are used according to its type.
 * @param out Destination of exactly 16 bytes.
 */
void encode_entry(const Entry& entry, std::span<std::uint8_t, kEntryBytes> out) noexcept;

/**
 * @brief Decode one 16-byte entry; reserved bits of eventgroup entries are ignored.
 * @param in Source bytes.
 * @return The entry.
 */
[[nodiscard]] Entry decode_entry(std::span<const std::uint8_t, kEntryBytes> in) noexcept;

/**
 * @brief Interpret an option as an IPv4 endpoint/multicast/SD endpoint option.
 * @param option Raw option.
 * @return The content when the type is 0x04, 0x14 or 0x24 and the length is 9.
 */
[[nodiscard]] std::optional<Ipv4Option> decode_ipv4_option(const OptionView& option) noexcept;

/** @brief Validated view of a received SD message. */
class MessageView final {
 public:
  /**
   * @brief Validate the SD part of a decoded SOME/IP message.
   * @param message Decoded SOME/IP message (see someip::MessageReader).
   * @param out View on success.
   * @return Parsing status.
   */
  [[nodiscard]] static ParseStatus parse(const someip::Message& message, MessageView& out) noexcept;

  /** @return SOME/IP header (session ID is used for reboot detection). */
  [[nodiscard]] const someip::Header& header() const noexcept { return header_; }
  /** @return Raw flags byte. */
  [[nodiscard]] std::uint8_t flags() const noexcept { return flags_; }
  /** @return Reboot flag. */
  [[nodiscard]] bool reboot() const noexcept { return (flags_ & kFlagReboot) != 0U; }
  /** @return Unicast flag. */
  [[nodiscard]] bool unicast() const noexcept { return (flags_ & kFlagUnicast) != 0U; }
  /** @return Number of entries. */
  [[nodiscard]] std::size_t entry_count() const noexcept { return entries_.size() / kEntryBytes; }
  /** @return Entry @p index (< entry_count()). */
  [[nodiscard]] Entry entry(std::size_t index) const noexcept;
  /** @return Number of options. */
  [[nodiscard]] std::size_t option_count() const noexcept { return option_count_; }
  /** @return Option @p index, or std::nullopt when it does not exist. */
  [[nodiscard]] std::optional<OptionView> option(std::size_t index) const noexcept;

  /**
   * @brief Visit the options referenced by @p entry (both runs, empty runs skipped).
   * @param entry Entry from this message.
   * @param visit Callable taking (const OptionView&).
   * @return false when a referenced option does not exist ([PRS_SOMEIPSD_00130]).
   */
  template <typename Visitor>
  [[nodiscard]] bool for_each_option(const Entry& entry, Visitor&& visit) const noexcept {
    const std::uint8_t indices[2] = {entry.index_first, entry.index_second};
    const std::uint8_t counts[2] = {entry.count_first, entry.count_second};
    for (std::size_t run = 0; run < 2U; ++run) {
      for (std::size_t i = 0; i < counts[run]; ++i) {
        const auto option_view = option(static_cast<std::size_t>(indices[run]) + i);
        if (!option_view) {
          return false;
        }
        visit(*option_view);
      }
    }
    return true;
  }

 private:
  someip::Header header_{};
  std::uint8_t flags_ = 0;
  std::span<const std::uint8_t> entries_{};
  std::span<const std::uint8_t> options_{};
  std::size_t option_count_ = 0;
};

/** @brief Build a FindService entry ([PRS_SOMEIPSD_00351]); TTL is set to @p ttl. */
[[nodiscard]] constexpr Entry make_find_service(std::uint16_t service, std::uint16_t instance,
                                                std::uint8_t major, std::uint32_t minor,
                                                std::uint32_t ttl) noexcept {
  Entry entry{};
  entry.type = static_cast<std::uint8_t>(EntryType::find_service);
  entry.service_id = service;
  entry.instance_id = instance;
  entry.major_version = major;
  entry.minor_version = minor;
  entry.ttl = ttl;
  return entry;
}

/** @brief Build an OfferService entry; TTL 0 makes it a StopOffer ([PRS_SOMEIPSD_00364]). */
[[nodiscard]] constexpr Entry make_offer_service(std::uint16_t service, std::uint16_t instance,
                                                 std::uint8_t major, std::uint32_t minor,
                                                 std::uint32_t ttl) noexcept {
  Entry entry = make_find_service(service, instance, major, minor, ttl);
  entry.type = static_cast<std::uint8_t>(EntryType::offer_service);
  return entry;
}

/** @brief Build a SubscribeEventgroup entry; TTL 0 makes it a StopSubscribe. */
[[nodiscard]] constexpr Entry make_subscribe(std::uint16_t service, std::uint16_t instance,
                                             std::uint8_t major, std::uint16_t eventgroup,
                                             std::uint32_t ttl, std::uint8_t counter = 0) noexcept {
  Entry entry{};
  entry.type = static_cast<std::uint8_t>(EntryType::subscribe_eventgroup);
  entry.service_id = service;
  entry.instance_id = instance;
  entry.major_version = major;
  entry.eventgroup_id = eventgroup;
  entry.ttl = ttl;
  entry.counter = counter;
  return entry;
}

/**
 * @brief Build the Ack (or, with @p accept false, the Nack) answering @p subscribe
 * ([PRS_SOMEIPSD_00391], [PRS_SOMEIPSD_00394]). No options are referenced.
 */
[[nodiscard]] constexpr Entry make_subscribe_answer(const Entry& subscribe, bool accept) noexcept {
  Entry entry = make_subscribe(subscribe.service_id, subscribe.instance_id,
                               subscribe.major_version, subscribe.eventgroup_id,
                               accept ? subscribe.ttl : 0U, subscribe.counter);
  entry.type = static_cast<std::uint8_t>(EntryType::subscribe_eventgroup_ack);
  return entry;
}

/**
 * @brief Write an SD message (SOME/IP header included) from entries and options.
 * @param entries Entries in sending order.
 * @param options IPv4 options with their types (index i is option index i).
 * @param option_types Option type per option (same size as @p options).
 * @param session_id Session ID for the SOME/IP header (1..0xFFFF).
 * @param flags SD flags byte.
 * @param out Destination buffer.
 * @return Bytes written, or std::nullopt when @p out is too small or the inputs are inconsistent.
 */
[[nodiscard]] std::optional<std::size_t> encode_message(std::span<const Entry> entries,
                                                        std::span<const Ipv4Option> options,
                                                        std::span<const OptionType> option_types,
                                                        std::uint16_t session_id,
                                                        std::uint8_t flags,
                                                        std::span<std::uint8_t> out) noexcept;

/**
 * @brief Fixed-capacity SD message assembler with option de-duplication.
 * @tparam MaxEntries Entry capacity.
 * @tparam MaxOptions Option capacity.
 */
template <std::size_t MaxEntries, std::size_t MaxOptions>
class MessageBuilder final {
 public:
  /** @brief Remove all entries and options. */
  void clear() noexcept {
    entry_count_ = 0;
    option_count_ = 0;
  }

  /** @return true when no entry has been added. */
  [[nodiscard]] bool empty() const noexcept { return entry_count_ == 0U; }

  /**
   * @brief Add or reuse an IPv4 option.
   * @param type ipv4_endpoint, ipv4_multicast or ipv4_sd_endpoint.
   * @param option Option content.
   * @return Option index, or std::nullopt when the capacity is exhausted.
   */
  [[nodiscard]] std::optional<std::uint8_t> add_option(OptionType type,
                                                       const Ipv4Option& option) noexcept {
    for (std::size_t i = 0; i < option_count_; ++i) {
      if (option_types_[i] == type && options_[i] == option) {
        return static_cast<std::uint8_t>(i);
      }
    }
    if (option_count_ >= MaxOptions || option_count_ > 0xFFU) {
      return std::nullopt;
    }
    options_[option_count_] = option;
    option_types_[option_count_] = type;
    return static_cast<std::uint8_t>(option_count_++);
  }

  /**
   * @brief Append an entry.
   * @param entry Entry with option runs already set.
   * @return false when the capacity is exhausted.
   */
  [[nodiscard]] bool add_entry(const Entry& entry) noexcept {
    if (entry_count_ >= MaxEntries) {
      return false;
    }
    entries_[entry_count_++] = entry;
    return true;
  }

  /**
   * @brief Append an entry whose first option run is a single IPv4 option.
   * @return false when either capacity is exhausted.
   */
  [[nodiscard]] bool add_entry_with_option(Entry entry, OptionType type,
                                           const Ipv4Option& option) noexcept {
    const auto index = add_option(type, option);
    if (!index) {
      return false;
    }
    entry.index_first = *index;
    entry.count_first = 1U;
    return add_entry(entry);
  }

  /**
   * @brief Serialize into @p out.
   * @return Bytes written, or std::nullopt when @p out is too small.
   */
  [[nodiscard]] std::optional<std::size_t> serialize(std::uint16_t session_id, std::uint8_t flags,
                                                     std::span<std::uint8_t> out) const noexcept {
    return encode_message(std::span<const Entry>(entries_.data(), entry_count_),
                          std::span<const Ipv4Option>(options_.data(), option_count_),
                          std::span<const OptionType>(option_types_.data(), option_count_),
                          session_id, flags, out);
  }

 private:
  std::array<Entry, MaxEntries> entries_{};
  std::array<Ipv4Option, MaxOptions> options_{};
  std::array<OptionType, MaxOptions> option_types_{};
  std::size_t entry_count_ = 0;
  std::size_t option_count_ = 0;
};

}  // namespace xverse::xcom_vehicle::codec::someip_sd

#endif  // XVERSE_XCOM_VEHICLE_CODEC_SOMEIP_SD_HPP
