/**
 * @file sd_instantiations.cpp
 * @brief Explicit instantiations of the header-only SD state machines.
 * @details Compiles every member of representative SdServer/SdClient/session-table
 * instantiations into the freestanding stack archive, so the archive symbol check
 * (cmake/check_freestanding.cmake) also covers the template code paths.
 */

#include "xverse/xcom_vehicle/stack/sd_session.hpp"
#include "xverse/xcom_vehicle/stack/someip_sd_client.hpp"
#include "xverse/xcom_vehicle/stack/someip_sd_server.hpp"

namespace xverse::xcom_vehicle::stack {

template class SdTxSessionTable<8>;
template class SdRxSessionTable<8>;
template class SdServer<4>;
template class SdClient<2>;

}  // namespace xverse::xcom_vehicle::stack
