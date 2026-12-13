// C ABI over the freestanding codec (capability 026, contracts/capi.md v0.2, T033, amendment A-01).
// Handles are heap objects created with nothrow new; each carries a type tag so that a handle
// of the wrong kind passed through an untyped void* (for example from ctypes) is rejected.
#include "xverse/xcom_vehicle/capi/xcv_capi.h"

#include "xverse/xcom_vehicle/codec/canfd.hpp"
#include "xverse/xcom_vehicle/codec/e2e_p05.hpp"
#include "xverse/xcom_vehicle/codec/e2e_p11.hpp"
#include "xverse/xcom_vehicle/codec/secoc.hpp"
#include "xverse/xcom_vehicle/codec/someip.hpp"

#include <cstdint>
#include <cstring>
#include <limits>
#include <new>
#include <span>

#ifndef XCV_SOURCE_REVISION
#define XCV_SOURCE_REVISION "unknown"
#endif

namespace {

namespace codec = xverse::xcom_vehicle::codec;
namespace canfd = xverse::xcom_vehicle::codec::canfd;
namespace someip = xverse::xcom_vehicle::codec::someip;

constexpr std::uint32_t kTagP11 = 0x58503131U;    // "XP11"
constexpr std::uint32_t kTagP05 = 0x58503035U;    // "XP05"
constexpr std::uint32_t kTagSecOc = 0x58534331U;  // "XSC1"
constexpr std::uint32_t kTagDead = 0U;

static_assert(static_cast<int>(codec::E2EStatus::ok) == XCV_E2E_OK);
static_assert(static_cast<int>(codec::E2EStatus::no_new_data) == XCV_E2E_NO_NEW_DATA);
static_assert(static_cast<int>(codec::E2EStatus::error) == XCV_E2E_ERROR);
static_assert(static_cast<int>(codec::E2EStatus::repeated) == XCV_E2E_REPEATED);
static_assert(static_cast<int>(codec::E2EStatus::ok_some_lost) == XCV_E2E_OK_SOME_LOST);
static_assert(static_cast<int>(codec::E2EStatus::wrong_sequence) == XCV_E2E_WRONG_SEQUENCE);

struct P11Handle {
  std::uint32_t tag = kTagP11;
  codec::P11Config config{};
  codec::P11ProtectState protect{};
  codec::P11CheckState check{};
};

struct P05Handle {
  std::uint32_t tag = kTagP05;
  codec::P05Config config{};
  codec::P05ProtectState protect{};
  codec::P05CheckState check{};
};

struct SecOcHandle {
  SecOcHandle(const codec::SecOcProfile1Config& config, std::uint64_t initial) noexcept
      : tx(config, initial + 1U), rx(config, initial) {}
  std::uint32_t tag = kTagSecOc;
  codec::SecOcProfile1Tx tx;
  codec::SecOcProfile1Rx rx;
};

template <typename Handle>
Handle* cast(void* handle, std::uint32_t tag) noexcept {
  auto* typed = static_cast<Handle*>(handle);
  return typed != nullptr && typed->tag == tag ? typed : nullptr;
}

template <typename Handle>
void destroy(void* handle, std::uint32_t tag) noexcept {
  if (Handle* typed = cast<Handle>(handle, tag)) {
    typed->tag = kTagDead;
    delete typed;
  }
}

int check_status(codec::E2EResult result, codec::E2EStatus status) noexcept {
  return result == codec::E2EResult::ok ? static_cast<int>(status) : XCV_E_INPUT;
}

void store_header(const someip::Header& header, uint16_t* service, uint16_t* method, uint32_t* payload_length,
                  uint16_t* client, uint16_t* session, uint8_t* interface_version, uint8_t* message_type,
                  uint8_t* return_code) noexcept {
  if (service != nullptr) *service = header.service_id;
  if (method != nullptr) *method = header.method_id;
  if (payload_length != nullptr) *payload_length = header.length - someip::kLengthCoveredHeaderBytes;
  if (client != nullptr) *client = header.client_id;
  if (session != nullptr) *session = header.session_id;
  if (interface_version != nullptr) *interface_version = header.interface_version;
  if (message_type != nullptr) *message_type = static_cast<uint8_t>(header.message_type);
  if (return_code != nullptr) *return_code = static_cast<uint8_t>(header.return_code);
}

bool make_signal(std::uint16_t start_bit, std::uint8_t bit_length, int motorola, int is_signed,
                 canfd::SignalLayout& signal) noexcept {
  if (bit_length == 0U || bit_length > 64U) {
    return false;
  }
  signal.start_bit = start_bit;
  signal.length = bit_length;
  signal.byte_order = motorola != 0 ? canfd::ByteOrder::motorola : canfd::ByteOrder::intel;
  signal.is_signed = is_signed != 0;
  return true;
}

}  // namespace

extern "C" {

void* xcv_e2e_p11_create(uint16_t data_id, int nibble_mode, uint16_t crc_offset_bits,
                         uint16_t counter_offset_bits, uint16_t nibble_offset_bits,
                         uint8_t max_delta_counter, uint16_t data_length) {
  if ((nibble_mode != 0 && nibble_mode != 1) || data_length > 0xFFFFU / 8U) {
    return nullptr;
  }
  codec::P11Config config{};
  config.data_id = data_id;
  config.data_id_mode = nibble_mode == 1 ? codec::P11DataIdMode::nibble : codec::P11DataIdMode::both;
  config.crc_offset_bits = crc_offset_bits;
  config.counter_offset_bits = counter_offset_bits;
  config.data_id_nibble_offset_bits = nibble_offset_bits;
  config.data_length_bits = static_cast<std::uint16_t>(data_length * 8U);
  config.max_delta_counter = max_delta_counter;
  if (!codec::p11_config_is_valid(config)) {
    return nullptr;
  }
  auto* handle = new (std::nothrow) P11Handle{};
  if (handle != nullptr) {
    handle->config = config;
  }
  return handle;
}

int xcv_e2e_p11_protect(void* h, uint8_t* data, size_t length) {
  P11Handle* handle = cast<P11Handle>(h, kTagP11);
  if (handle == nullptr || data == nullptr) {
    return XCV_E_INPUT;
  }
  return codec::p11_protect(handle->config, handle->protect, std::span<std::uint8_t>(data, length)) ==
                 codec::E2EResult::ok
             ? XCV_OK
             : XCV_E_INPUT;
}

int xcv_e2e_p11_check(void* h, uint8_t* data, size_t length, int new_data) {
  P11Handle* handle = cast<P11Handle>(h, kTagP11);
  if (handle == nullptr || (new_data != 0 && data == nullptr)) {
    return XCV_E_INPUT;
  }
  const std::span<const std::uint8_t> view =
      data == nullptr ? std::span<const std::uint8_t>{} : std::span<const std::uint8_t>(data, length);
  const auto result = codec::p11_check(handle->config, handle->check, view, new_data != 0);
  return check_status(result, handle->check.status);
}

void xcv_e2e_p11_destroy(void* h) { destroy<P11Handle>(h, kTagP11); }

void* xcv_e2e_p05_create(uint16_t data_id, uint16_t offset_bits, uint8_t max_delta_counter,
                         uint16_t data_length) {
  codec::P05Config config{};
  config.data_id = data_id;
  config.offset_bits = offset_bits;
  config.data_length_bits = static_cast<std::uint32_t>(data_length) * 8U;
  config.max_delta_counter = max_delta_counter;
  if (!codec::p05_config_is_valid(config)) {
    return nullptr;
  }
  auto* handle = new (std::nothrow) P05Handle{};
  if (handle != nullptr) {
    handle->config = config;
  }
  return handle;
}

int xcv_e2e_p05_protect(void* h, uint8_t* data, size_t length) {
  P05Handle* handle = cast<P05Handle>(h, kTagP05);
  if (handle == nullptr || data == nullptr) {
    return XCV_E_INPUT;
  }
  return codec::p05_protect(handle->config, handle->protect, std::span<std::uint8_t>(data, length)) ==
                 codec::E2EResult::ok
             ? XCV_OK
             : XCV_E_INPUT;
}

int xcv_e2e_p05_check(void* h, uint8_t* data, size_t length, int new_data) {
  P05Handle* handle = cast<P05Handle>(h, kTagP05);
  if (handle == nullptr || (new_data != 0 && data == nullptr)) {
    return XCV_E_INPUT;
  }
  const std::span<const std::uint8_t> view =
      data == nullptr ? std::span<const std::uint8_t>{} : std::span<const std::uint8_t>(data, length);
  const auto result = codec::p05_check(handle->config, handle->check, view, new_data != 0);
  return check_status(result, handle->check.status);
}

void xcv_e2e_p05_destroy(void* h) { destroy<P05Handle>(h, kTagP05); }

void* xcv_secoc_p1_create(uint16_t data_id, const uint8_t key[16], uint64_t initial_freshness) {
  if (key == nullptr || initial_freshness == std::numeric_limits<std::uint64_t>::max()) {
    return nullptr;
  }
  codec::SecOcProfile1Config config{};
  config.data_id = data_id;
  config.freshness_value_bits = 64U;
  config.verify_attempts = 0U;
  std::memcpy(config.key.data(), key, config.key.size());
  if (!codec::secoc_profile1_config_is_valid(config)) {
    return nullptr;
  }
  return new (std::nothrow) SecOcHandle(config, initial_freshness);
}

int xcv_secoc_p1_protect(void* h, const uint8_t* authentic, size_t length, uint8_t* secured,
                         size_t capacity, size_t* secured_length) {
  SecOcHandle* handle = cast<SecOcHandle>(h, kTagSecOc);
  if (handle == nullptr || secured == nullptr || secured_length == nullptr ||
      (authentic == nullptr && length != 0U)) {
    return XCV_E_INPUT;
  }
  *secured_length = 0U;
  // The codec permits in-place append only when both buffers start at the same address.
  if (authentic != nullptr && authentic != secured && length != 0U) {
    const auto a = reinterpret_cast<std::uintptr_t>(authentic);
    const auto s = reinterpret_cast<std::uintptr_t>(secured);
    const bool overlap = a < s + capacity && s < a + length;
    if (overlap) {
      return XCV_E_INPUT;
    }
  }
  const std::span<const std::uint8_t> input =
      authentic == nullptr ? std::span<const std::uint8_t>{} : std::span<const std::uint8_t>(authentic, length);
  const auto result = handle->tx.protect(input, std::span<std::uint8_t>(secured, capacity));
  if (result.status != codec::SecOcStatus::ok) {
    return XCV_E_INPUT;
  }
  *secured_length = result.secured_length;
  return XCV_OK;
}

int xcv_secoc_p1_verify(void* h, const uint8_t* secured, size_t length, size_t* authentic_length) {
  SecOcHandle* handle = cast<SecOcHandle>(h, kTagSecOc);
  if (handle == nullptr || secured == nullptr || authentic_length == nullptr) {
    return XCV_E_INPUT;
  }
  *authentic_length = 0U;
  const auto result = handle->rx.verify(std::span<const std::uint8_t>(secured, length));
  switch (result.status) {
    case codec::SecOcStatus::ok:
      *authentic_length = result.authentic_length;
      return XCV_SECOC_OK;
    case codec::SecOcStatus::verification_failure:
      return XCV_SECOC_MAC_FAILED;
    case codec::SecOcStatus::freshness_failure:
      return XCV_SECOC_FRESHNESS_FAILED;
    case codec::SecOcStatus::wrong_input:
      break;
  }
  return XCV_SECOC_INPUT;
}

void xcv_secoc_p1_destroy(void* h) { destroy<SecOcHandle>(h, kTagSecOc); }

int xcv_secoc_p1_rx_freshness(void* h, uint64_t* last_accepted) {
  const SecOcHandle* handle = cast<SecOcHandle>(h, kTagSecOc);
  if (handle == nullptr || last_accepted == nullptr) {
    return XCV_E_INPUT;
  }
  *last_accepted = handle->rx.last_accepted();
  return XCV_OK;
}

int xcv_signal_pack(uint8_t* data, size_t length, uint16_t start_bit, uint8_t bit_length, int motorola,
                    int is_signed, int64_t raw) {
  canfd::SignalLayout signal{};
  if (data == nullptr || !make_signal(start_bit, bit_length, motorola, is_signed, signal)) {
    return XCV_E_INPUT;
  }
  return canfd::pack_raw(std::span<std::uint8_t>(data, length), signal, static_cast<std::uint64_t>(raw))
             ? XCV_OK
             : XCV_E_INPUT;
}

int xcv_signal_unpack(const uint8_t* data, size_t length, uint16_t start_bit, uint8_t bit_length,
                      int motorola, int is_signed, int64_t* raw) {
  canfd::SignalLayout signal{};
  if (data == nullptr || raw == nullptr || !make_signal(start_bit, bit_length, motorola, is_signed, signal)) {
    return XCV_E_INPUT;
  }
  const auto value = canfd::unpack_raw(std::span<const std::uint8_t>(data, length), signal);
  if (!value) {
    return XCV_E_INPUT;
  }
  *raw = static_cast<std::int64_t>(*value);
  return XCV_OK;
}

int xcv_canfd_length_to_dlc(size_t length) {
  const auto dlc = canfd::length_to_dlc(length);
  return dlc ? static_cast<int>(*dlc) : XCV_E_INPUT;
}

size_t xcv_canfd_dlc_to_length(uint8_t dlc) {
  const auto length = canfd::dlc_to_length(dlc, true);
  return length ? static_cast<size_t>(*length) : 0U;
}

int xcv_someip_encode_header(uint8_t out[16], uint16_t service, uint16_t method, uint32_t length,
                             uint16_t client, uint16_t session, uint8_t interface_version,
                             uint8_t message_type, uint8_t return_code) {
  if (out == nullptr || length > std::numeric_limits<std::uint32_t>::max() - someip::kLengthCoveredHeaderBytes) {
    return XCV_E_INPUT;
  }
  someip::Header header{};
  header.service_id = service;
  header.method_id = method;
  header.length = length + someip::kLengthCoveredHeaderBytes;
  header.client_id = client;
  header.session_id = session;
  header.interface_version = interface_version;
  header.message_type = static_cast<someip::MessageType>(message_type);
  header.return_code = static_cast<someip::ReturnCode>(return_code);
  return someip::encode_header(header, std::span<std::uint8_t>(out, someip::kHeaderBytes)) ? XCV_OK
                                                                                            : XCV_E_INPUT;
}

int xcv_someip_decode_header(const uint8_t* data, size_t length, uint16_t* service, uint16_t* method,
                             uint32_t* payload_length, uint16_t* client, uint16_t* session,
                             uint8_t* interface_version, uint8_t* message_type, uint8_t* return_code) {
  if (data == nullptr) {
    return XCV_E_INPUT;
  }
  someip::Message message{};
  std::size_t consumed = 0U;
  if (someip::decode_message(std::span<const std::uint8_t>(data, length), message, consumed) !=
      someip::DecodeStatus::ok) {
    return XCV_E_INPUT;
  }
  store_header(message.header, service, method, payload_length, client, session, interface_version,
               message_type, return_code);
  return XCV_OK;
}

int xcv_someip_decode_next(const uint8_t* data, size_t length, size_t offset, size_t* consumed,
                           uint16_t* service, uint16_t* method, uint32_t* payload_length, uint16_t* client,
                           uint16_t* session, uint8_t* interface_version, uint8_t* message_type,
                           uint8_t* return_code) {
  if (consumed == nullptr) {
    return XCV_E_INPUT;
  }
  *consumed = 0U;
  if (data == nullptr || offset >= length) {
    return XCV_E_INPUT;
  }
  someip::Message message{};
  std::size_t size = 0U;
  const someip::DecodeStatus status =
      someip::decode_message(std::span<const std::uint8_t>(data + offset, length - offset), message, size);
  if (status != someip::DecodeStatus::ok && status != someip::DecodeStatus::wrong_protocol_version) {
    return XCV_E_INPUT;  // size error: the rest of the datagram cannot be delimited
  }
  store_header(message.header, service, method, payload_length, client, session, interface_version,
               message_type, return_code);
  *consumed = size;
  return status == someip::DecodeStatus::ok ? XCV_OK : XCV_SOMEIP_WRONG_PROTOCOL_VERSION;
}

const char* xcv_version(void) {
  return "xverse.xcom.vehicle 0.1.0; capi 0.2; source " XCV_SOURCE_REVISION;
}

}  // extern "C"
