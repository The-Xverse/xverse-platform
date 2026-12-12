// SomeIpProvider (capability 026, T031). See someip_provider.hpp.
#include "xverse/xcom_vehicle/providers/someip_provider.hpp"

#include <poll.h>

namespace xverse::xcom_vehicle::providers {
namespace {

bool is_zero(const std::array<std::uint8_t, 4>& address) noexcept {
  return address[0] == 0U && address[1] == 0U && address[2] == 0U && address[3] == 0U;
}

bool same_service(const stack::ServiceIdentity& a, const stack::ServiceIdentity& b) noexcept {
  return a.service_id == b.service_id && a.instance_id == b.instance_id;
}

bool add_eventgroup(std::array<std::uint16_t, SomeIpProvider::kMaximumEventgroups>& groups, std::size_t& count,
                    std::uint16_t id) noexcept {
  for (std::size_t i = 0; i < count; ++i) {
    if (groups[i] == id) return true;
  }
  if (count == groups.size()) return false;
  groups[count++] = id;
  return true;
}

}  // namespace

// --- SD node port ------------------------------------------------------------------------------

bool SomeIpProvider::SdNodePort::open(const SomeIpNodeConfig& node) noexcept {
  posix::UdpPortConfig unicast{};
  unicast.local = {node.unicast_address, node.sd_multicast.port};
  unicast.multicast_interface_address = node.unicast_address;
  unicast.multicast_loop = node.multicast_loop;
  unicast.bind_device = node.bind_device;
  posix::UdpPortConfig group{};
  group.local = node.sd_multicast;
  group.join_multicast = true;
  group.multicast_group = node.sd_multicast.address;
  group.multicast_interface_address = node.unicast_address;
  group.multicast_loop = node.multicast_loop;
  group.bind_device = node.bind_device;
  if (!unicast_.open(unicast) || !multicast_.open(group)) {
    close();
    return false;
  }
  return true;
}

void SomeIpProvider::SdNodePort::close() noexcept {
  unicast_.close();
  multicast_.close();
}

bool SomeIpProvider::SdNodePort::send_to(const stack::Ipv4Endpoint& destination,
                                         std::span<const std::uint8_t> payload) noexcept {
  return unicast_.send_to(destination, payload);
}

std::optional<stack::ReceivedDatagram> SomeIpProvider::SdNodePort::try_receive(
    std::span<std::uint8_t> buffer) noexcept {
  if (auto received = unicast_.try_receive(buffer)) {
    return received;
  }
  return multicast_.try_receive(buffer);
}

// --- provider ----------------------------------------------------------------------------------

SomeIpProvider::SomeIpProvider(const xcom::ProviderDescriptor& descriptor, const SomeIpNodeConfig& node,
                               std::span<const SomeIpRouteBinding> bindings,
                               const ProviderRuntimeOptions& options) noexcept
    : detail::SomeIpBase(descriptor, bindings, options), node_(node) {
  node_valid_ = !is_zero(node_.unicast_address) && node_.sd_multicast.is_multicast() &&
                node_.sd_multicast.port != 0U;
  plan_entities();
}

SomeIpProvider::~SomeIpProvider() { release_all(); }

void SomeIpProvider::plan_entities() noexcept {
  for (const SomeIpRouteBinding& entry : bindings()) {
    if (entry.role != RouteRole::receive) {
      std::size_t slot = kNone;
      for (std::size_t i = 0; i < servers_.size(); ++i) {
        if (servers_[i].planned && same_service(servers_[i].service, entry.service)) {
          slot = i;
          break;
        }
        if (!servers_[i].planned && slot == kNone) {
          slot = i;
        }
      }
      if (slot != kNone) {
        ServerEntity& server = servers_[slot];
        if (!server.planned) {
          server.planned = true;
          server.service = entry.service;
          server.endpoint = entry.service_endpoint;
        } else if (server.endpoint != entry.service_endpoint ||
                   server.service.major_version != entry.service.major_version ||
                   server.service.minor_version != entry.service.minor_version) {
          server.consistent = false;
        }
        if (!add_eventgroup(server.eventgroups, server.eventgroup_count, entry.eventgroup_id)) {
          server.consistent = false;
        }
      }
    }
    if (entry.role != RouteRole::transmit) {
      std::size_t slot = kNone;
      for (std::size_t i = 0; i < clients_.size(); ++i) {
        if (clients_[i].planned && same_service(clients_[i].service, entry.service)) {
          slot = i;
          break;
        }
        if (!clients_[i].planned && slot == kNone) {
          slot = i;
        }
      }
      if (slot != kNone) {
        ClientEntity& client = clients_[slot];
        if (!client.planned) {
          client.planned = true;
          client.service = entry.service;
          client.endpoint = entry.event_endpoint;
        } else if (client.endpoint != entry.event_endpoint ||
                   client.service.major_version != entry.service.major_version ||
                   client.service.minor_version != entry.service.minor_version) {
          client.consistent = false;
        }
        if (!add_eventgroup(client.eventgroups, client.eventgroup_count, entry.eventgroup_id)) {
          client.consistent = false;
        }
      }
    }
  }
}

std::size_t SomeIpProvider::find_server(const SomeIpRouteBinding& entry) const noexcept {
  for (std::size_t i = 0; i < servers_.size(); ++i) {
    if (servers_[i].planned && same_service(servers_[i].service, entry.service)) {
      return servers_[i].consistent ? i : kNone;
    }
  }
  return kNone;
}

std::size_t SomeIpProvider::find_client(const SomeIpRouteBinding& entry) const noexcept {
  for (std::size_t i = 0; i < clients_.size(); ++i) {
    if (clients_[i].planned && same_service(clients_[i].service, entry.service)) {
      return clients_[i].consistent ? i : kNone;
    }
  }
  return kNone;
}

bool SomeIpProvider::validate_entry(const SomeIpRouteBinding& entry, std::size_t& authentic_length,
                                    std::size_t& pdu_length) const noexcept {
  if (!node_valid_ || entry.service.service_id == 0xFFFFU || entry.service.service_id == 0U) {
    return false;
  }
  if (entry.role != RouteRole::receive) {
    if (entry.service.instance_id == 0xFFFFU || entry.service.major_version == 0xFFU ||
        entry.service.minor_version == 0xFFFFFFFFU || is_zero(entry.service_endpoint.address) ||
        entry.service_endpoint.is_multicast() || entry.service_endpoint.port == 0U ||
        find_server(entry) == kNone) {
      return false;
    }
  }
  if (entry.role != RouteRole::transmit) {
    if (is_zero(entry.event_endpoint.address) || entry.event_endpoint.is_multicast() ||
        entry.event_endpoint.port == 0U || find_client(entry) == kNone) {
      return false;
    }
  }
  const std::size_t trailer = entry.protection.secoc ? codec::kSecOcP1OverheadBytes : 0U;
  if (entry.payload_length <= trailer || entry.payload_length > kMaximumPduBytes ||
      entry.payload_length + codec::someip::kHeaderBytes > stack::kSdBufferBytes) {
    return false;
  }
  pdu_length = entry.payload_length;
  authentic_length = entry.payload_length - trailer;
  return true;
}

bool SomeIpProvider::acquire_sd() noexcept {
  if (sd_users_ == 0U && !sd_port_.open(node_)) {
    return false;
  }
  ++sd_users_;
  return true;
}

void SomeIpProvider::release_sd() noexcept {
  if (sd_users_ > 0U && --sd_users_ == 0U) {
    sd_port_.close();
  }
}

bool SomeIpProvider::open_route(std::size_t index) noexcept {
  const Route& route = route_at(index);
  const SomeIpRouteBinding& entry = *route.entry;
  RouteResources& held = resources_[index];
  if (!acquire_sd()) {
    return false;
  }
  held.sd = true;
  if (route.transmits()) {
    const std::size_t slot = find_server(entry);
    if (slot == kNone) return false;
    ServerEntity& server = servers_[slot];
    if (server.active_routes == 0U) {
      posix::UdpPortConfig port{};
      port.local = server.endpoint;
      port.bind_device = node_.bind_device;
      if (!server.port.open(port)) return false;
      stack::SdServerConfig config{};
      config.service = server.service;
      config.offer_ttl_s = node_.offer_ttl_s;
      config.service_endpoint = server.endpoint;
      config.eventgroups = std::span<const std::uint16_t>(server.eventgroups.data(), server.eventgroup_count);
      config.timing = node_.timing;
      config.sd_multicast = node_.sd_multicast;
      config.random_seed = static_cast<std::uint32_t>(instance_id() * 131U + slot + 1U);
      server.server.emplace(config, sd_port_, server.port, clock_, sd_sessions_);
      server.server->start();
    }
    ++server.active_routes;
    held.server = slot;
  }
  if (route.receives()) {
    const std::size_t slot = find_client(entry);
    if (slot == kNone) return false;
    ClientEntity& client = clients_[slot];
    if (client.active_routes == 0U) {
      posix::UdpPortConfig port{};
      port.local = client.endpoint;
      port.bind_device = node_.bind_device;
      if (!client.port.open(port)) return false;
      stack::SdClientConfig config{};
      config.service = client.service;
      config.eventgroups = std::span<const std::uint16_t>(client.eventgroups.data(), client.eventgroup_count);
      config.subscribe_ttl_s = node_.subscribe_ttl_s;
      config.event_endpoint = client.endpoint;
      config.timing = node_.timing;
      config.subscribe_retry_max = node_.subscribe_retry_max;
      config.subscribe_retry_delay_ms = node_.subscribe_retry_delay_ms;
      config.sd_multicast = node_.sd_multicast;
      config.random_seed = static_cast<std::uint32_t>(instance_id() * 137U + slot + 7U);
      client.client.emplace(config, sd_port_, client.port, clock_, sd_sessions_);
      client.client->start();
    }
    ++client.active_routes;
    held.client = slot;
  }
  if (entry.role == RouteRole::transmit_receive && node_.activation_wait_ms > 0U) {
    const std::uint64_t deadline = clock_.now_ms() + node_.activation_wait_ms;
    for (;;) {
      pump();
      if (clients_[held.client].client->subscription(entry.eventgroup_id) == stack::SubscriptionState::subscribed) {
        break;
      }
      if (clock_.now_ms() >= deadline) {
        return false;
      }
      wait_readable(index, 5);
    }
  }
  return true;
}

void SomeIpProvider::close_route(std::size_t index) noexcept {
  RouteResources& held = resources_[index];
  if (held.client != kNone) {
    ClientEntity& client = clients_[held.client];
    if (client.active_routes > 0U && --client.active_routes == 0U) {
      if (client.client) client.client->stop();
      client.client.reset();
      client.port.close();
    }
    held.client = kNone;
  }
  if (held.server != kNone) {
    ServerEntity& server = servers_[held.server];
    if (server.active_routes > 0U && --server.active_routes == 0U) {
      if (server.server) server.server->stop();
      server.server.reset();
      server.port.close();
    }
    held.server = kNone;
  }
  if (held.sd) {
    release_sd();
    held.sd = false;
  }
}

detail::TxStatus SomeIpProvider::transmit(std::size_t index, std::span<const std::uint8_t> pdu) noexcept {
  const Route& route = route_at(index);
  const SomeIpRouteBinding& entry = *route.entry;
  const RouteResources& held = resources_[index];
  if (held.server == kNone || !servers_[held.server].server) {
    return detail::TxStatus::failed;
  }
  Server& server = *servers_[held.server].server;
  const std::uint32_t failures_before = server.counters().send_failures;
  const std::size_t sent = server.send_event(entry.event_id, entry.eventgroup_id, pdu);
  if (sent == 0U && server.counters().send_failures != failures_before) {
    return detail::TxStatus::failed;
  }
  if (sent == 0U) {
    return detail::TxStatus::no_subscribers;  // RF-012
  }
  const bool loops = sent > 0U && held.client != kNone && clients_[held.client].client &&
                     clients_[held.client].client->subscription(entry.eventgroup_id) ==
                         stack::SubscriptionState::subscribed;
  return loops ? detail::TxStatus::sent : detail::TxStatus::sent_no_loop;
}

void SomeIpProvider::pump() noexcept {
  if (sd_port_.is_open()) {
    while (const auto received = sd_port_.try_receive(sd_buffer_)) {
      const std::span<const std::uint8_t> datagram(sd_buffer_.data(), received->length);
      for (auto& server : servers_) {
        if (server.server) server.server->handle_datagram(*received, datagram);
      }
      for (auto& client : clients_) {
        if (client.client) client.client->handle_datagram(*received, datagram);
      }
    }
  }
  for (auto& server : servers_) {
    if (!server.server) continue;
    server.server->tick();
    while (server.port.try_receive(event_buffer_)) {
      // Requests/methods are not bound in v0.1; datagrams to the service endpoint are discarded.
    }
  }
  for (std::size_t slot = 0; slot < clients_.size(); ++slot) {
    ClientEntity& client = clients_[slot];
    if (!client.client) continue;
    client.client->tick();
    while (const auto message = client.client->receive_event(event_buffer_)) {
      for (std::size_t index = 0; index < kMaximumRoutes; ++index) {
        const Route& route = route_at(index);
        if (resources_[index].client == slot && route.entry != nullptr &&
            route.entry->event_id == message->header.method_id) {
          deliver(index, message->payload);
        }
      }
    }
  }
}

void SomeIpProvider::wait_readable(std::size_t index, int timeout_ms) noexcept {
  std::array<pollfd, 4> fds{};
  nfds_t count = 0;
  const auto add = [&fds, &count](int fd) {
    if (fd >= 0 && count < fds.size()) fds[count++] = pollfd{fd, POLLIN, 0};
  };
  add(sd_port_.unicast_fd());
  add(sd_port_.multicast_fd());
  if (resources_[index].client != kNone) add(clients_[resources_[index].client].port.fd());
  if (count > 0U) {
    static_cast<void>(::poll(fds.data(), count, timeout_ms));
  }
}

std::uint32_t SomeIpProvider::wire_id(std::size_t index) const noexcept {
  const SomeIpRouteBinding& entry = *route_at(index).entry;
  return (static_cast<std::uint32_t>(entry.service.service_id) << 16U) | entry.event_id;
}

void SomeIpProvider::poll() noexcept {
  const std::lock_guard lock(mutex());
  pump();
}

std::size_t SomeIpProvider::open_socket_count() const noexcept {
  const std::lock_guard lock(mutex());
  std::size_t count = (sd_port_.unicast_fd() >= 0 ? 1U : 0U) + (sd_port_.multicast_fd() >= 0 ? 1U : 0U);
  for (const auto& server : servers_) count += server.port.fd() >= 0 ? 1U : 0U;
  for (const auto& client : clients_) count += client.port.fd() >= 0 ? 1U : 0U;
  return count;
}

std::optional<stack::SdServerCounters> SomeIpProvider::server_counters(std::uint16_t service_id,
                                                                       std::uint16_t instance_id) const noexcept {
  const std::lock_guard lock(mutex());
  for (const auto& server : servers_) {
    if (server.server && server.service.service_id == service_id && server.service.instance_id == instance_id) {
      return server.server->counters();
    }
  }
  return std::nullopt;
}

std::optional<stack::SdClientCounters> SomeIpProvider::client_counters(std::uint16_t service_id,
                                                                       std::uint16_t instance_id) const noexcept {
  const std::lock_guard lock(mutex());
  for (const auto& client : clients_) {
    if (client.client && client.service.service_id == service_id && client.service.instance_id == instance_id) {
      return client.client->counters();
    }
  }
  return std::nullopt;
}

stack::SubscriptionState SomeIpProvider::subscription(std::uint16_t service_id, std::uint16_t instance_id,
                                                      std::uint16_t eventgroup_id) const noexcept {
  const std::lock_guard lock(mutex());
  for (const auto& client : clients_) {
    if (client.client && client.service.service_id == service_id && client.service.instance_id == instance_id) {
      return client.client->subscription(eventgroup_id);
    }
  }
  return stack::SubscriptionState::not_subscribed;
}

}  // namespace xverse::xcom_vehicle::providers
