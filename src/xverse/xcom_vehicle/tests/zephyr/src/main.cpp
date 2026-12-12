// Runs every X-COM vehicle codec/stack suite on Zephyr and exits native_sim with the result.
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#if defined(CONFIG_ARCH_POSIX)
#include <posix_board_if.h>
#endif

int xcv_suite_codec_crc();
int xcv_suite_codec_e2e_p05();
int xcv_suite_codec_e2e_p11();
int xcv_suite_codec_crypto();
int xcv_suite_codec_secoc();
int xcv_suite_codec_someip();
int xcv_suite_codec_someip_sd();
int xcv_suite_codec_canfd();
int xcv_suite_stack_sd();
int xcv_suite_stack_protected_pdu();

int main() {
  using Suite = int (*)();
  constexpr Suite kSuites[] = {
      xcv_suite_codec_crc,     xcv_suite_codec_e2e_p05, xcv_suite_codec_e2e_p11,
      xcv_suite_codec_crypto,  xcv_suite_codec_secoc,   xcv_suite_codec_someip,
      xcv_suite_codec_someip_sd, xcv_suite_codec_canfd, xcv_suite_stack_sd,
      xcv_suite_stack_protected_pdu,
  };
  int failed = 0;
  for (const Suite suite : kSuites) {
    failed += suite() != 0 ? 1 : 0;
  }
  printk("XCV-ZEPHYR-RESULT suites=%u failed=%d board=%s\n",
         static_cast<unsigned>(sizeof(kSuites) / sizeof(kSuites[0])), failed, CONFIG_BOARD_TARGET);
#if defined(CONFIG_ARCH_POSIX)
  posix_exit(failed == 0 ? 0 : 1);
#endif
  return failed;
}
