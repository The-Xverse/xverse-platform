/**
 * @file protected_pdu.cpp
 * @brief E2E + SecOC protected-PDU pipeline.
 */

#include "xverse/xcom_vehicle/stack/protected_pdu.hpp"

namespace xverse::xcom_vehicle::stack {

bool protected_pdu_config_is_valid(const ProtectedPduConfig& config) noexcept {
  bool valid = true;
  if (config.e2e == E2EProfile::p05) {
    valid = codec::p05_config_is_valid(config.p05);
  } else if (config.e2e == E2EProfile::p11) {
    valid = codec::p11_config_is_valid(config.p11);
  }
  if (config.secoc) {
    valid = valid && codec::secoc_profile1_config_is_valid(config.secoc_config);
  }
  return valid;
}

std::size_t protected_pdu_length(const ProtectedPduConfig& config,
                                 std::size_t authentic_length) noexcept {
  return authentic_length + (config.secoc ? codec::kSecOcP1OverheadBytes : 0U);
}

ProtectedPduTx::ProtectedPduTx(const ProtectedPduConfig& config, std::uint64_t first_freshness) noexcept
    : config_(config) {
  if (config_.secoc) {
    secoc_.emplace(config_.secoc_config, first_freshness);
  }
}

PduTxResult ProtectedPduTx::protect(std::span<const std::uint8_t> authentic,
                                    std::span<std::uint8_t> out) noexcept {
  const std::size_t total = protected_pdu_length(config_, authentic.size());
  if (!protected_pdu_config_is_valid(config_) || out.size() < total) {
    ++counters_.tx_failed;
    return {};
  }
  for (std::size_t i = 0; i < authentic.size(); ++i) {
    out[i] = authentic[i];
  }
  const auto body = out.first(authentic.size());
  codec::E2EResult e2e = codec::E2EResult::ok;
  if (config_.e2e == E2EProfile::p05) {
    e2e = codec::p05_protect(config_.p05, p05_, body);
  } else if (config_.e2e == E2EProfile::p11) {
    e2e = codec::p11_protect(config_.p11, p11_, body);
  }
  if (e2e != codec::E2EResult::ok) {
    ++counters_.tx_failed;
    return {};
  }
  if (secoc_) {
    const auto result = secoc_->protect(body, out);  // in-place trailer append
    if (result.status != codec::SecOcStatus::ok) {
      ++counters_.tx_failed;
      return {};
    }
  }
  ++counters_.tx_protected;
  return {true, total};
}

ProtectedPduRx::ProtectedPduRx(const ProtectedPduConfig& config,
                               std::uint64_t last_accepted_freshness) noexcept
    : config_(config) {
  if (config_.secoc) {
    secoc_.emplace(config_.secoc_config, last_accepted_freshness);
  }
}

void ProtectedPduRx::count_e2e(codec::E2EStatus status) noexcept {
  switch (status) {
    case codec::E2EStatus::ok:
      ++counters_.rx_e2e_ok;
      break;
    case codec::E2EStatus::ok_some_lost:
      ++counters_.rx_e2e_ok_some_lost;
      break;
    case codec::E2EStatus::no_new_data:
      ++counters_.rx_e2e_no_new_data;
      break;
    case codec::E2EStatus::error:
      ++counters_.rx_e2e_error;
      break;
    case codec::E2EStatus::repeated:
      ++counters_.rx_e2e_repeated;
      break;
    case codec::E2EStatus::wrong_sequence:
      ++counters_.rx_e2e_wrong_sequence;
      break;
  }
}

PduRxResult ProtectedPduRx::check_e2e(std::span<const std::uint8_t> authentic, bool new_data) noexcept {
  PduRxResult result{};
  if (config_.e2e == E2EProfile::none) {
    result.delivered = new_data;
  } else {
    codec::E2EResult call = codec::E2EResult::wrong_input;
    codec::E2EStatus status = codec::E2EStatus::error;
    if (config_.e2e == E2EProfile::p05) {
      call = codec::p05_check(config_.p05, p05_, authentic, new_data);
      status = p05_.status;
    } else {
      call = codec::p11_check(config_.p11, p11_, authentic, new_data);
      status = p11_.status;
    }
    if (call != codec::E2EResult::ok) {
      ++counters_.rx_e2e_wrong_input;
      result.e2e = codec::E2EStatus::error;
    } else {
      count_e2e(status);
      result.e2e = status;
      result.delivered = new_data && codec::e2e_status_is_valid(status);
    }
  }
  if (result.delivered) {
    result.authentic = authentic;
    ++counters_.rx_delivered;
  } else if (new_data) {
    ++counters_.rx_rejected;
  }
  return result;
}

PduRxResult ProtectedPduRx::receive(std::span<const std::uint8_t> pdu) noexcept {
  std::span<const std::uint8_t> authentic = pdu;
  std::optional<codec::SecOcStatus> secoc_status{};
  if (secoc_) {
    const auto verified = secoc_->verify(pdu);
    secoc_status = verified.status;
    switch (verified.status) {
      case codec::SecOcStatus::ok:
        ++counters_.rx_secoc_ok;
        break;
      case codec::SecOcStatus::verification_failure:
        ++counters_.rx_secoc_verification_failure;
        break;
      case codec::SecOcStatus::freshness_failure:
        ++counters_.rx_secoc_freshness_failure;
        break;
      case codec::SecOcStatus::wrong_input:
        ++counters_.rx_secoc_wrong_input;
        break;
    }
    if (verified.resynchronized) {
      ++counters_.rx_secoc_resynchronized;
    }
    if (verified.resync_exhausted) {
      ++counters_.rx_secoc_resync_exhausted;
    }
    if (verified.status != codec::SecOcStatus::ok) {
      ++counters_.rx_rejected;
      PduRxResult rejected{};
      rejected.secoc = secoc_status;
      return rejected;
    }
    authentic = pdu.first(verified.authentic_length);
  }
  PduRxResult result = check_e2e(authentic, true);
  result.secoc = secoc_status;
  return result;
}

PduRxResult ProtectedPduRx::no_new_data() noexcept { return check_e2e({}, false); }

}  // namespace xverse::xcom_vehicle::stack
