/**
 * @file secoc.cpp
 * @brief SecOC Profile 1 (PRS SecOC Protocol R24-11 [PRS_SecOc_00610]).
 */

#include "xverse/xcom_vehicle/codec/secoc.hpp"

#include "xverse/xcom_vehicle/codec/cmac.hpp"

#include <array>

namespace xverse::xcom_vehicle::codec {
namespace {

constexpr std::size_t kMacTruncBytes = kSecOcP1MacTruncBits / 8U;

std::uint64_t freshness_max(const SecOcProfile1Config& config) noexcept {
  return config.freshness_value_bits >= 64U
             ? ~std::uint64_t{0}
             : ((std::uint64_t{1} << config.freshness_value_bits) - 1U);
}

/** @return A receive result with @p status and every other member at its default. */
SecOcRxResult rx_result(SecOcStatus status) noexcept {
  SecOcRxResult result{};
  result.status = status;
  return result;
}

}  // namespace

bool secoc_profile1_config_is_valid(const SecOcProfile1Config& config) noexcept {
  return config.freshness_value_bits >= 8U && config.freshness_value_bits <= 64U &&
         config.freshness_value_bits % 8U == 0U;
}

void secoc_profile1_mac(const Aes128& cipher, const SecOcProfile1Config& config,
                        std::span<const std::uint8_t> authentic, std::uint64_t freshness,
                        std::span<std::uint8_t, kAesBlockBytes> mac) noexcept {
  CmacAes128 cmac(cipher);
  const std::array<std::uint8_t, 2> data_id{static_cast<std::uint8_t>(config.data_id >> 8U),
                                            static_cast<std::uint8_t>(config.data_id)};
  cmac.update(data_id);
  cmac.update(authentic);
  std::array<std::uint8_t, 8> fv{};
  const std::size_t fv_bytes = config.freshness_value_bits / 8U;
  for (std::size_t i = 0; i < fv_bytes; ++i) {
    fv[i] = static_cast<std::uint8_t>(freshness >> (8U * (fv_bytes - 1U - i)));
  }
  cmac.update(std::span<const std::uint8_t>(fv.data(), fv_bytes));
  cmac.finalize(mac);
}

SecOcProfile1Tx::SecOcProfile1Tx(const SecOcProfile1Config& config,
                                 std::uint64_t first_freshness) noexcept
    : config_(config), cipher_(config.key), next_freshness_(first_freshness) {}

SecOcTxResult SecOcProfile1Tx::protect(std::span<const std::uint8_t> authentic,
                                       std::span<std::uint8_t> secured) noexcept {
  if (!secoc_profile1_config_is_valid(config_) ||
      secured.size() < authentic.size() + kSecOcP1OverheadBytes) {
    return {SecOcStatus::wrong_input, 0U};
  }
  if (next_freshness_ > freshness_max(config_) || next_freshness_ == 0U) {
    return {SecOcStatus::freshness_failure, 0U};  // counter exhausted (wrapped)
  }
  AesBlock mac{};
  secoc_profile1_mac(cipher_, config_, authentic, next_freshness_, mac);  // 1. authenticator
  std::size_t pos = authentic.size();                                     // 2. construct PDU
  if (secured.data() != authentic.data()) {
    for (std::size_t i = 0; i < authentic.size(); ++i) {
      secured[i] = authentic[i];
    }
  }
  secured[pos++] = static_cast<std::uint8_t>(next_freshness_ & 0xFFU);  // 8 LSB of FV
  for (std::size_t i = 0; i < kMacTruncBytes; ++i) {                     // 24 MSB of MAC
    secured[pos++] = mac[i];
  }
  ++next_freshness_;  // 3. increment ([PRS_SecOc_00200])
  return {SecOcStatus::ok, pos};
}

SecOcProfile1Rx::SecOcProfile1Rx(const SecOcProfile1Config& config,
                                 std::uint64_t last_accepted) noexcept
    : config_(config), cipher_(config.key), last_accepted_(last_accepted) {}

SecOcRxResult SecOcProfile1Rx::verify(std::span<const std::uint8_t> secured) noexcept {
  if (!secoc_profile1_config_is_valid(config_) || secured.size() < kSecOcP1OverheadBytes) {
    return rx_result(SecOcStatus::wrong_input);
  }
  const std::size_t authentic_length = secured.size() - kSecOcP1OverheadBytes;
  const auto authentic = secured.first(authentic_length);
  const std::uint8_t received_fv = secured[authentic_length];
  const auto received_mac = secured.subspan(authentic_length + 1U, kMacTruncBytes);

  const std::uint64_t upper = last_accepted_ & ~std::uint64_t{0xFFU};
  const auto last_low = static_cast<std::uint8_t>(last_accepted_ & 0xFFU);
  std::uint64_t candidate_upper = upper;
  if (received_fv <= last_low) {
    candidate_upper += 0x100U;
    if (candidate_upper < upper) {
      return rx_result(SecOcStatus::freshness_failure);  // 64-bit wrap
    }
  }
  const std::uint64_t max = freshness_max(config_);
  // Reconstruction candidates first ([PRS_SecOc_00306]), then the resynchronization windows
  // (RF-001): every candidate keeps the received 8 bits and advances the upper part by 0x100.
  const unsigned reconstruction = static_cast<unsigned>(config_.verify_attempts) + 1U;
  const unsigned total = reconstruction + config_.resync_windows;
  for (unsigned attempt = 0; attempt < total; ++attempt) {
    const std::uint64_t candidate = candidate_upper | received_fv;
    if (candidate > max || candidate <= last_accepted_ || candidate_upper < upper) {
      if (attempt < reconstruction) {
        return rx_result(SecOcStatus::freshness_failure);
      }
      break;  // the resynchronization windows reach beyond the freshness range
    }
    AesBlock mac{};
    secoc_profile1_mac(cipher_, config_, authentic, candidate, mac);
    if (constant_time_equal(std::span<const std::uint8_t>(mac.data(), kMacTruncBytes),
                            received_mac)) {
      last_accepted_ = candidate;
      SecOcRxResult result = rx_result(SecOcStatus::ok);
      result.authentic_length = authentic_length;
      result.freshness_value = candidate;
      result.resynchronized = attempt >= reconstruction;
      return result;
    }
    candidate_upper += 0x100U;
  }
  SecOcRxResult result = rx_result(SecOcStatus::verification_failure);
  result.resync_exhausted = config_.resync_windows > 0U;
  return result;
}

}  // namespace xverse::xcom_vehicle::codec
