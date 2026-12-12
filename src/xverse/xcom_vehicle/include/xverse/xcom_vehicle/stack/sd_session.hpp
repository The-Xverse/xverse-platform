/**
 * @file sd_session.hpp
 * @ingroup xcom_vehicle_stack
 * @brief SOME/IP-SD session ID and reboot flag bookkeeping for sending and receiving.
 * @details Reference: AUTOSAR FO R24-11 PRS SOME/IP-SD.
 *  - Session ID incremented per SD message, starting at 1, never 0, 1 after wrap
 *    ([PRS_SOMEIPSD_00157], [PRS_SOMEIPSD_00158], [PRS_SOMEIPSD_00159]).
 *  - Reboot flag 1 from start-up until the first wrap ([PRS_SOMEIPSD_00255]).
 *  - Separate state for multicast and for each unicast peer when sending; per peer and per
 *    multicast/unicast when receiving ([PRS_SOMEIPSD_00256], [PRS_SOMEIPSD_00631] and its note).
 *  - Reboot detection rule ([PRS_SOMEIPSD_00258]).
 * Capacity: tables hold MaxPeers relations; when full the least recently used relation is
 * replaced. A replaced sending relation restarts at session 1 with reboot=1, which the peer may
 * interpret as a reboot (documented limitation of the fixed capacity).
 * @ownership Plain value state.
 * @thread_safety Not thread-safe.
 * @failure Cannot fail.
 */

#ifndef XVERSE_XCOM_VEHICLE_STACK_SD_SESSION_HPP
#define XVERSE_XCOM_VEHICLE_STACK_SD_SESSION_HPP

#include "xverse/xcom_vehicle/stack/io_port.hpp"

#include <array>
#include <cstddef>
#include <cstdint>

namespace xverse::xcom_vehicle::stack {

/** @brief Session ID and reboot flag to put in one outgoing SD message. */
struct SdSessionStamp {
  std::uint16_t session_id = 1;  ///< SOME/IP session ID.
  bool reboot = true;            ///< SD reboot flag.
};

/** @brief Sending session state of one relation. */
class SdTxSession final {
 public:
  /** @return The stamp for the next message, then advance (wrap 0xFFFF -> 1 clears reboot). */
  [[nodiscard]] constexpr SdSessionStamp take() noexcept {
    const SdSessionStamp stamp{next_, reboot_};
    if (next_ == 0xFFFFU) {
      next_ = 1U;
      reboot_ = false;
    } else {
      ++next_;
    }
    return stamp;
  }

 private:
  std::uint16_t next_ = 1U;
  bool reboot_ = true;
};

/**
 * @brief Sending sessions: one multicast relation plus fixed-capacity unicast relations.
 * @tparam MaxPeers Unicast relation capacity (>= 1).
 */
template <std::size_t MaxPeers>
class SdTxSessionTable final {
  static_assert(MaxPeers >= 1U, "at least one unicast relation is required");

 public:
  /** @return Stamp for a multicast message. */
  [[nodiscard]] SdSessionStamp take_multicast() noexcept { return multicast_.take(); }

  /** @return Stamp for a unicast message to @p peer. */
  [[nodiscard]] SdSessionStamp take_unicast(const Ipv4Endpoint& peer) noexcept {
    ++use_clock_;
    std::size_t victim = 0;
    for (std::size_t i = 0; i < MaxPeers; ++i) {
      if (slots_[i].used && slots_[i].peer == peer) {
        slots_[i].last_use = use_clock_;
        return slots_[i].session.take();
      }
      if (!slots_[i].used) {
        victim = i;
      } else if (slots_[victim].used && slots_[i].last_use < slots_[victim].last_use) {
        victim = i;
      }
    }
    slots_[victim] = Slot{};
    slots_[victim].used = true;
    slots_[victim].peer = peer;
    slots_[victim].last_use = use_clock_;
    return slots_[victim].session.take();
  }

 private:
  struct Slot {
    bool used = false;
    Ipv4Endpoint peer{};
    SdTxSession session{};
    std::uint64_t last_use = 0;
  };
  SdTxSession multicast_{};
  std::array<Slot, MaxPeers> slots_{};
  std::uint64_t use_clock_ = 0;
};

/**
 * @brief Receiving sessions per peer and per multicast/unicast, with reboot detection.
 * @tparam MaxPeers Relation capacity (each peer may use two relations).
 */
template <std::size_t MaxPeers>
class SdRxSessionTable final {
  static_assert(MaxPeers >= 1U, "at least one relation is required");

 public:
  /**
   * @brief Record a received SD message and report whether the peer rebooted.
   * @param peer Sender endpoint.
   * @param via_multicast true when received on the multicast group.
   * @param session_id Received session ID.
   * @param reboot Received reboot flag.
   * @return true when a reboot is detected ([PRS_SOMEIPSD_00258]); false for the first message
   * of an unknown relation.
   */
  [[nodiscard]] bool observe(const Ipv4Endpoint& peer, bool via_multicast,
                             std::uint16_t session_id, bool reboot) noexcept {
    ++use_clock_;
    std::size_t victim = 0;
    for (std::size_t i = 0; i < MaxPeers * 2U; ++i) {
      Slot& slot = slots_[i];
      if (slot.used && slot.peer == peer && slot.via_multicast == via_multicast) {
        const bool detected = (!slot.reboot && reboot) ||
                              (slot.reboot && reboot && slot.session_id >= session_id);
        slot.reboot = reboot;
        slot.session_id = session_id;
        slot.last_use = use_clock_;
        return detected;
      }
      if (!slot.used) {
        victim = i;
      } else if (slots_[victim].used && slot.last_use < slots_[victim].last_use) {
        victim = i;
      }
    }
    slots_[victim] = Slot{true, peer, via_multicast, session_id, reboot, use_clock_};
    return false;
  }

 private:
  struct Slot {
    bool used = false;
    Ipv4Endpoint peer{};
    bool via_multicast = false;
    std::uint16_t session_id = 0;
    bool reboot = false;
    std::uint64_t last_use = 0;
  };
  std::array<Slot, MaxPeers * 2U> slots_{};
  std::uint64_t use_clock_ = 0;
};

}  // namespace xverse::xcom_vehicle::stack

#endif  // XVERSE_XCOM_VEHICLE_STACK_SD_SESSION_HPP
