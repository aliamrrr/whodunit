#pragma once
#include <stdint.h>
#include "regs_gen.h"

typedef volatile uint32_t vu32;

#define DMA_BASE  0x10000000u
#define UART_BASE 0x10001000u
#define SPI_BASE  0x10002000u
#define SIM_MARK  (*(vu32*)0x10003000u)
#define SIM_EXIT  (*(vu32*)0x10003004u)

enum { PERIPH_DMA = 0, PERIPH_UART = 1, PERIPH_SPI = 2 };
enum { PARITY_NONE = 0, PARITY_EVEN = 1, PARITY_ODD = 2 };
enum { MODE_ACCEPTANCE_TEST = 0, MODE_DATASHEET_PROBE = 1 };

typedef struct {
  uint32_t mode, periph, src, dst, len, seed, irq, twice, clks, parity, clkdiv, faddr, slow, feed;
} mbox_t;
#define M ((volatile mbox_t*)0x0010E000u)

static inline void lag(void) {
  if (M->slow) for (volatile int i = 0; i < 40; i++) ;
}
static inline void wr(uint32_t a, uint32_t v) { *(vu32*)a = v; lag(); }
static inline uint32_t rd(uint32_t a) { return *(vu32*)a; }
#define BIT(n) (1u << (n))

int  dma_copy(uint32_t dst, uint32_t src, uint32_t len, int irq, uint32_t timeout);
void dma_start(uint32_t dst, uint32_t src, uint32_t len, int irq);
int  dma_wait(int irq, uint32_t timeout);
void uart_init(uint32_t clks_per_bit, int parity);
void uart_send(const uint8_t* p, uint32_t n);
void flash_read(uint32_t addr, uint8_t* out, uint32_t n, uint32_t clkdiv);
void probe(void);
