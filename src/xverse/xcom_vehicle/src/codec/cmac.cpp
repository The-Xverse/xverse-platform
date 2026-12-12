/**
 * @file cmac.cpp
 * @brief AES-CMAC per NIST SP 800-38B.
 */

#include "xverse/xcom_vehicle/codec/cmac.hpp"

namespace xverse::xcom_vehicle::codec {
namespace {

// SP 800-38B section 6.1: left shift by one bit, XOR Rb (0x87) when the MSB was set.
AesBlock double_block(const AesBlock& in) noexcept {
  AesBlock out{};
  std::uint8_t carry = 0;
  for (std::size_t i = kAesBlockBytes; i-- > 0U;) {
    out[i] = static_cast<std::uint8_t>((in[i] << 1U) | carry);
    carry = static_cast<std::uint8_t>(in[i] >> 7U);
  }
  if (carry != 0U) {
    out[kAesBlockBytes - 1U] = static_cast<std::uint8_t>(out[kAesBlockBytes - 1U] ^ 0x87U);
  }
  return out;
}

void xor_into(AesBlock& target, const AesBlock& value) noexcept {
  for (std::size_t i = 0; i < kAesBlockBytes; ++i) {
    target[i] = static_cast<std::uint8_t>(target[i] ^ value[i]);
  }
}

}  // namespace

CmacAes128::CmacAes128(const Aes128& cipher) noexcept : cipher_(cipher) {}

void CmacAes128::update(std::span<const std::uint8_t> data) noexcept {
  for (const std::uint8_t byte : data) {
    if (buffered_ == kAesBlockBytes) {
      // More data follows, so the buffered block is not the last one.
      xor_into(chain_, buffer_);
      cipher_.encrypt_block(chain_, chain_);
      buffered_ = 0;
    }
    buffer_[buffered_++] = byte;
  }
}

void CmacAes128::finalize(std::span<std::uint8_t, kAesBlockBytes> mac) noexcept {
  AesBlock zero{};
  AesBlock l{};
  cipher_.encrypt_block(zero, l);
  const AesBlock k1 = double_block(l);
  AesBlock last = buffer_;
  if (buffered_ == kAesBlockBytes) {
    xor_into(last, k1);
  } else {
    last[buffered_] = 0x80U;
    for (std::size_t i = buffered_ + 1U; i < kAesBlockBytes; ++i) {
      last[i] = 0U;
    }
    xor_into(last, double_block(k1));
  }
  xor_into(chain_, last);
  cipher_.encrypt_block(chain_, chain_);
  for (std::size_t i = 0; i < kAesBlockBytes; ++i) {
    mac[i] = chain_[i];
  }
}

void aes_cmac(const Aes128& cipher, std::span<const std::uint8_t> message,
              std::span<std::uint8_t, kAesBlockBytes> mac) noexcept {
  CmacAes128 cmac(cipher);
  cmac.update(message);
  cmac.finalize(mac);
}

bool constant_time_equal(std::span<const std::uint8_t> a, std::span<const std::uint8_t> b) noexcept {
  if (a.size() != b.size()) {
    return false;
  }
  std::uint8_t diff = 0;
  for (std::size_t i = 0; i < a.size(); ++i) {
    diff = static_cast<std::uint8_t>(diff | (a[i] ^ b[i]));
  }
  return diff == 0U;
}

}  // namespace xverse::xcom_vehicle::codec
