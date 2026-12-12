/**
 * @file canfd.cpp
 * @brief CAN FD DLC table and DBC signal packing.
 */

#include "xverse/xcom_vehicle/codec/canfd.hpp"

namespace xverse::xcom_vehicle::codec::canfd {
namespace {

constexpr std::array<std::uint8_t, 16> kDlcToLength = {0,  1,  2,  3,  4,  5,  6,  7,
                                                       8, 12, 16, 20, 24, 32, 48, 64};

// Visit the frame bit positions of a signal from its LSB (value bit 0) to its MSB.
// Returns false (without visiting further) when a position falls outside the payload.
template <typename Visitor>
bool for_each_bit(const SignalLayout& signal, std::size_t payload_length, Visitor&& visit) noexcept {
  const std::size_t total_bits = payload_length * 8U;
  if (signal.length == 0U || signal.length > 64U) {
    return false;
  }
  if (signal.byte_order == ByteOrder::intel) {
    if (static_cast<std::size_t>(signal.start_bit) + signal.length > total_bits) {
      return false;
    }
    for (std::size_t i = 0; i < signal.length; ++i) {
      visit(i, static_cast<std::size_t>(signal.start_bit) + i);
    }
    return true;
  }
  // Motorola: positions from MSB (value bit length-1) down to LSB.
  std::array<std::uint16_t, 64> positions{};
  std::size_t pos = signal.start_bit;
  for (std::size_t k = 0; k < signal.length; ++k) {
    if (pos >= total_bits) {
      return false;
    }
    positions[k] = static_cast<std::uint16_t>(pos);
    pos = (pos % 8U == 0U) ? pos + 15U : pos - 1U;
  }
  for (std::size_t k = 0; k < signal.length; ++k) {
    visit(static_cast<std::size_t>(signal.length) - 1U - k, positions[k]);
  }
  return true;
}

constexpr double two_pow(unsigned n) noexcept {
  double value = 1.0;
  for (unsigned i = 0; i < n; ++i) {
    value *= 2.0;
  }
  return value;
}

constexpr std::uint64_t low_mask(unsigned bits) noexcept {
  return bits >= 64U ? ~std::uint64_t{0} : ((std::uint64_t{1} << bits) - 1U);
}

}  // namespace

std::optional<std::uint8_t> length_to_dlc(std::size_t length) noexcept {
  for (std::size_t dlc = 0; dlc < kDlcToLength.size(); ++dlc) {
    if (kDlcToLength[dlc] == length) {
      return static_cast<std::uint8_t>(dlc);
    }
  }
  return std::nullopt;
}

std::optional<std::uint8_t> dlc_to_length(std::uint8_t dlc, bool fd) noexcept {
  if (dlc >= kDlcToLength.size()) {
    return std::nullopt;
  }
  if (!fd && dlc > 8U) {
    return std::uint8_t{8};
  }
  return kDlcToLength[dlc];
}

bool is_valid_length(std::size_t length) noexcept { return length_to_dlc(length).has_value(); }

bool frame_is_valid(const Frame& frame) noexcept {
  if (frame.id > (frame.extended ? kMaxExtendedId : kMaxStandardId)) {
    return false;
  }
  if (!frame.fd) {
    return frame.length <= 8U && !frame.brs && !frame.esi;
  }
  return is_valid_length(frame.length);
}

bool signal_fits(const SignalLayout& signal, std::size_t payload_length) noexcept {
  return for_each_bit(signal, payload_length, [](std::size_t, std::size_t) {});
}

bool layout_is_valid(std::span<const SignalLayout> signals, std::size_t payload_length) noexcept {
  if (!is_valid_length(payload_length)) {
    return false;
  }
  std::array<std::uint64_t, kMaxPayloadBytes / 8U> used{};
  bool overlap = false;
  for (const SignalLayout& signal : signals) {
    const bool fits = for_each_bit(signal, payload_length, [&](std::size_t, std::size_t pos) {
      const std::uint64_t bit = std::uint64_t{1} << (pos % 64U);
      if ((used[pos / 64U] & bit) != 0U) {
        overlap = true;
      }
      used[pos / 64U] |= bit;
    });
    if (!fits || overlap) {
      return false;
    }
  }
  return true;
}

bool pack_raw(std::span<std::uint8_t> data, const SignalLayout& signal, std::uint64_t raw) noexcept {
  if (!signal_fits(signal, data.size())) {
    return false;
  }
  const unsigned n = signal.length;
  if (n < 64U) {
    if (signal.is_signed) {
      const auto value = static_cast<std::int64_t>(raw);
      const std::int64_t limit = std::int64_t{1} << (n - 1U);
      if (value < -limit || value >= limit) {
        return false;
      }
    } else if ((raw >> n) != 0U) {
      return false;
    }
  }
  const std::uint64_t bits = raw & low_mask(n);
  return for_each_bit(signal, data.size(), [&](std::size_t value_bit, std::size_t pos) {
    const auto mask = static_cast<std::uint8_t>(1U << (pos % 8U));
    if (((bits >> value_bit) & 1U) != 0U) {
      data[pos / 8U] = static_cast<std::uint8_t>(data[pos / 8U] | mask);
    } else {
      data[pos / 8U] = static_cast<std::uint8_t>(data[pos / 8U] & static_cast<std::uint8_t>(~mask));
    }
  });
}

std::optional<std::uint64_t> unpack_raw(std::span<const std::uint8_t> data,
                                        const SignalLayout& signal) noexcept {
  std::uint64_t bits = 0;
  const bool fits = for_each_bit(signal, data.size(), [&](std::size_t value_bit, std::size_t pos) {
    if (((data[pos / 8U] >> (pos % 8U)) & 1U) != 0U) {
      bits |= std::uint64_t{1} << value_bit;
    }
  });
  if (!fits) {
    return std::nullopt;
  }
  const unsigned n = signal.length;
  if (signal.is_signed && n < 64U && ((bits >> (n - 1U)) & 1U) != 0U) {
    bits |= ~low_mask(n);  // sign extension
  }
  return bits;
}

std::optional<std::uint64_t> physical_to_raw(const SignalLayout& signal, double physical) noexcept {
  if (signal.factor == 0.0 || signal.length == 0U || signal.length > 64U) {
    return std::nullopt;
  }
  const double scaled = (physical - signal.offset) / signal.factor;
  // Round half away from zero without <cmath>; range checks below reject NaN/inf.
  const unsigned n = signal.length;
  if (signal.is_signed) {
    const double limit = two_pow(n - 1U);
    if (!(scaled >= -limit - 0.5 && scaled < limit - 0.5)) {
      return std::nullopt;
    }
    // Work on the magnitude in uint64 so that 64-bit signals never overflow a signed cast.
    const double magnitude = (scaled >= 0.0 ? scaled : -scaled) + 0.5;
    if (!(magnitude < 2.0 * limit)) {
      return std::nullopt;
    }
    const auto rounded = static_cast<std::uint64_t>(magnitude);
    const auto bound = static_cast<std::uint64_t>(limit);
    if (scaled >= 0.0) {
      if (rounded >= bound) {
        return std::nullopt;
      }
      return rounded;
    }
    if (rounded > bound) {
      return std::nullopt;
    }
    return std::uint64_t{0} - rounded;  // two's complement of the magnitude
  }
  const double limit = two_pow(n);
  if (!(scaled >= -0.5 && scaled < limit - 0.5)) {
    return std::nullopt;
  }
  if (scaled < 0.0) {
    return std::uint64_t{0};
  }
  const double shifted = scaled + 0.5;
  if (!(shifted < limit)) {
    return std::nullopt;
  }
  return static_cast<std::uint64_t>(shifted);
}

double raw_to_physical(const SignalLayout& signal, std::uint64_t raw) noexcept {
  const double value = signal.is_signed ? static_cast<double>(static_cast<std::int64_t>(raw))
                                        : static_cast<double>(raw);
  return value * signal.factor + signal.offset;
}

bool pack_physical(std::span<std::uint8_t> data, const SignalLayout& signal,
                   double physical) noexcept {
  const auto raw = physical_to_raw(signal, physical);
  return raw.has_value() && pack_raw(data, signal, *raw);
}

std::optional<double> unpack_physical(std::span<const std::uint8_t> data,
                                      const SignalLayout& signal) noexcept {
  const auto raw = unpack_raw(data, signal);
  if (!raw) {
    return std::nullopt;
  }
  return raw_to_physical(signal, *raw);
}

}  // namespace xverse::xcom_vehicle::codec::canfd
