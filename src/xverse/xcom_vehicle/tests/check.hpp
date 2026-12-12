/**
 * @file check.hpp
 * @brief Minimal header-only test macros shared by the Linux and Zephyr test runners.
 * @details No exceptions, RTTI or heap use; results are printed with printf. Each suite is a
 * function returning 0 on success; XCV_TEST_MAIN adds a main() unless XCV_NO_MAIN is defined
 * (the Zephyr runner links all suites into one image).
 */

#ifndef XVERSE_XCOM_VEHICLE_TESTS_CHECK_HPP
#define XVERSE_XCOM_VEHICLE_TESTS_CHECK_HPP

#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <span>

namespace xcv_test {

struct State {
  const char* suite = "";
  unsigned long checks = 0;
  unsigned long failures = 0;
};

inline State g_state{};

inline void begin(const char* suite) noexcept {
  g_state = State{suite, 0U, 0U};
  std::printf("[ RUN      ] %s\n", suite);
}

inline int end() noexcept {
  std::printf("[ %s ] %s: %lu checks, %lu failures\n",
              g_state.failures == 0U ? "      OK" : "  FAILED", g_state.suite, g_state.checks,
              g_state.failures);
  return g_state.failures == 0U ? 0 : 1;
}

inline void check(bool ok, const char* expr, const char* file, int line) noexcept {
  ++g_state.checks;
  if (!ok) {
    ++g_state.failures;
    std::printf("FAIL %s:%d: %s\n", file, line, expr);
  }
}

inline void check_eq(unsigned long actual, unsigned long expected, const char* actual_expr,
                     const char* expected_expr, const char* file, int line) noexcept {
  ++g_state.checks;
  if (actual != expected) {
    ++g_state.failures;
    std::printf("FAIL %s:%d: %s == %s (0x%lx != 0x%lx)\n", file, line, actual_expr,
                expected_expr, actual, expected);
  }
}

inline void check_bytes(std::span<const std::uint8_t> actual, std::span<const std::uint8_t> expected,
                        const char* expr, const char* file, int line) noexcept {
  ++g_state.checks;
  bool equal = actual.size() == expected.size();
  for (std::size_t i = 0; equal && i < actual.size(); ++i) {
    equal = actual[i] == expected[i];
  }
  if (!equal) {
    ++g_state.failures;
    std::printf("FAIL %s:%d: %s\n  actual:  ", file, line, expr);
    for (const auto byte : actual) {
      std::printf("%02x", static_cast<unsigned>(byte));
    }
    std::printf("\n  expected:");
    for (const auto byte : expected) {
      std::printf("%02x", static_cast<unsigned>(byte));
    }
    std::printf("\n");
  }
}

}  // namespace xcv_test

#define XCV_CHECK(cond) ::xcv_test::check(static_cast<bool>(cond), #cond, __FILE__, __LINE__)
#define XCV_CHECK_EQ(actual, expected)                                                       \
  ::xcv_test::check_eq(static_cast<unsigned long>(actual), static_cast<unsigned long>(expected), \
                       #actual, #expected, __FILE__, __LINE__)
#define XCV_CHECK_BYTES(actual, expected)                                                   \
  ::xcv_test::check_bytes(std::span<const std::uint8_t>(actual),                            \
                          std::span<const std::uint8_t>(expected), #actual " == " #expected, \
                          __FILE__, __LINE__)

#ifdef XCV_NO_MAIN
#define XCV_TEST_MAIN(suite_function)
#else
#define XCV_TEST_MAIN(suite_function) \
  int main() { return suite_function(); }
#endif

#endif  // XVERSE_XCOM_VEHICLE_TESTS_CHECK_HPP
