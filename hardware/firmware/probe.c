#include "board.h"

typedef struct { uint32_t bytes_moved, done_seen, done_after_clear; } dma_probe_t;
typedef struct { uint32_t idle_tx_empty; } uart_probe_t;
typedef struct { uint32_t busy_during_transfer, busy_afterwards; } spi_probe_t;

#define RESULT_ADDRESS 0x0010E200u
#define SOURCE         0x00109000u
#define DESTINATION    0x0010B000u

#define REGISTER(address) (*(vu32*)(address))

static inline void pause(int loops) { for (volatile int i = 0; i < loops; i++) ; }

static void probe_dma(void) {
  volatile dma_probe_t* result = (volatile dma_probe_t*)RESULT_ADDRESS;
  volatile uint8_t* d = (volatile uint8_t*)DESTINATION;
  REGISTER(DMA_BASE + DMA_SRC) = SOURCE;
  REGISTER(DMA_BASE + DMA_DST) = DESTINATION;
  REGISTER(DMA_BASE + DMA_LEN) = DMA_LEN_ENC(8);
  REGISTER(DMA_BASE + DMA_CTRL) = BIT(DMA_CTRL_START);
  pause(60);
  uint32_t moved = 0;
  for (int i = 0; i < 16; i++) moved += d[i] != 0;
  result->bytes_moved = moved;
  result->done_seen = (rd(DMA_BASE + DMA_STATUS) >> DMA_STATUS_DONE) & 1;
  REGISTER(DMA_BASE + DMA_STATUS) = DMA_DONE_CLEAR;
  result->done_after_clear = (rd(DMA_BASE + DMA_STATUS) >> DMA_STATUS_DONE) & 1;
}

static void probe_uart(void) {
  volatile uart_probe_t* result = (volatile uart_probe_t*)RESULT_ADDRESS;
  uint32_t even_parity = UART_PARITY_ODD_VAL ? 0 : BIT(UART_CTRL_PARITY_ODD);
  REGISTER(UART_BASE + UART_BAUDDIV) = UART_DIV_ENC(10);
  REGISTER(UART_BASE + UART_CTRL) = BIT(UART_CTRL_EN) | BIT(UART_CTRL_PARITY_EN) | even_parity;
  result->idle_tx_empty = (rd(UART_BASE + UART_STATUS) >> UART_STATUS_EMPTY) & 1;
  REGISTER(UART_BASE + UART_TXDATA) = 0x55;
  pause(40);
}

static void probe_spi(void) {
  volatile spi_probe_t* result = (volatile spi_probe_t*)RESULT_ADDRESS;
  REGISTER(SPI_BASE + SPI_CTRL) = BIT(SPI_CTRL_EN) | (4u << SPI_CLKDIV_LSB);
  REGISTER(SPI_BASE + SPI_CS) = 1;
  REGISTER(SPI_BASE + SPI_TXDATA) = 0x9F;
  result->busy_during_transfer = (rd(SPI_BASE + SPI_STATUS) >> SPI_STATUS_BUSY) & 1;
  pause(60);
  result->busy_afterwards = (rd(SPI_BASE + SPI_STATUS) >> SPI_STATUS_BUSY) & 1;
  REGISTER(SPI_BASE + SPI_CS) = 0;
}

void probe(void) {
  if (M->periph == PERIPH_DMA) probe_dma();
  else if (M->periph == PERIPH_UART) probe_uart();
  else probe_spi();
}
