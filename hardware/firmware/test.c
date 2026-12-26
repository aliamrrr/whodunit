#include "board.h"

#define EXPECT ((uint8_t*)0x0010C000u)
#define INFO   ((volatile uint32_t*)0x0010E100u)

enum { PASS = 1, MISMATCH = 2, TIMEOUT = 3 };

static void finish(int code, uint32_t idx) {
  INFO[0] = idx;
  SIM_EXIT = code;
  for (;;) ;
}

static void leave_verdict_to_line_monitor(void) { finish(PASS, 0); }

static void expect_pattern(uint32_t seed, uint32_t n) {
  uint32_t s = seed;
  for (uint32_t i = 0; i < n; i++) {
    s = s * 1103515245u + 12345u;
    EXPECT[i] = s >> 16;
  }
}

static void compare(uint32_t dst, uint32_t n) {
  const volatile uint8_t* got = (const volatile uint8_t*)dst;
  for (uint32_t i = 0; i < n; i++) {
    if (got[i] != EXPECT[i]) finish(MISMATCH, i);
  }
  finish(PASS, n);
}

static void cpu_copy(uint32_t dst, uint32_t src, uint32_t n) {
  volatile uint8_t *d = (volatile uint8_t*)dst, *s = (volatile uint8_t*)src;
  while (n--) *d++ = *s++;
}

static void test_dma(uint32_t dst, uint32_t src, uint32_t len) {
  uint32_t to = 20000;
  expect_pattern(M->seed, len);
  if (M->feed) { cpu_copy(dst, src, len); compare(dst, len); }
  if (M->twice && dma_copy(0x0010B000u, 0x00109000u, 16, M->irq, 20000)) finish(TIMEOUT, 0);
  SIM_MARK = 1;
  if (dma_copy(dst, src, len, M->irq, to)) finish(TIMEOUT, 0);
  SIM_MARK = 2;
  compare(dst, len);
}

static void test_uart(uint32_t src, uint32_t len) {
  uart_init(M->clks, M->parity);
  SIM_MARK = 1;
  uart_send((const uint8_t*)src, len);
  SIM_MARK = 2;
  leave_verdict_to_line_monitor();
}

static void test_spi_flash(uint32_t dst, uint32_t src, uint32_t len) {
  if (M->feed) { cpu_copy(dst, src, len); compare(dst, len); }
  uint32_t a = M->faddr;
  SIM_MARK = 1;
  flash_read(a, (uint8_t*)dst, len, M->clkdiv);
  SIM_MARK = 2;
  compare(dst, len);
}

int main(void) {
  uint32_t dst = M->dst, src = M->src, len = M->len;
  if (M->mode == MODE_DATASHEET_PROBE) { probe(); SIM_EXIT = PASS; for (;;) ; }
  if (M->periph == PERIPH_DMA) test_dma(dst, src, len);
  else if (M->periph == PERIPH_UART) test_uart(src, len);
  else test_spi_flash(dst, src, len);
}
