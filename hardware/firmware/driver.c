#include "board.h"

typedef uint32_t len_t;
static volatile int dma_flag;

void dma_isr(void) {
  *(vu32*)(DMA_BASE + DMA_STATUS) = DMA_DONE_CLEAR;
  dma_flag = 1;
}

void dma_start(uint32_t dst, uint32_t src, uint32_t len, int irq) {
  len_t n = (len_t)len;
  wr(DMA_BASE + DMA_STATUS, DMA_DONE_CLEAR);
  dma_flag = 0;
  wr(DMA_BASE + DMA_SRC, src);
  wr(DMA_BASE + DMA_DST, dst);
  wr(DMA_BASE + DMA_LEN, DMA_LEN_ENC(n));
  wr(DMA_BASE + DMA_CTRL, BIT(DMA_CTRL_START) | (irq ? BIT(DMA_CTRL_IRQ_EN) : 0));
}

int dma_wait(int irq, uint32_t timeout) {
  while (timeout--) {
    if (irq) { if (dma_flag) return 0; }
    else if (rd(DMA_BASE + DMA_STATUS) & BIT(DMA_STATUS_DONE)) return 0;
  }
  return -1;
}

int dma_copy(uint32_t dst, uint32_t src, uint32_t len, int irq, uint32_t timeout) {
  dma_start(dst, src, len, irq);
  return dma_wait(irq, timeout);
}

void uart_init(uint32_t clks, int parity) {
  uint32_t div = UART_DIV_ENC(clks);
  uint32_t odd = parity == PARITY_ODD;
  wr(UART_BASE + UART_BAUDDIV, div);
  wr(UART_BASE + UART_CTRL,
     BIT(UART_CTRL_EN)
     | (parity != PARITY_NONE ? BIT(UART_CTRL_PARITY_EN) : 0)
     | ((parity != PARITY_NONE && odd == UART_PARITY_ODD_VAL) ? BIT(UART_CTRL_PARITY_ODD) : 0));
}

void uart_send(const uint8_t* p, uint32_t n) {
  for (uint32_t i = 0; i < n; i++) {
    while (rd(UART_BASE + UART_STATUS) & BIT(UART_STATUS_FULL)) ;
    wr(UART_BASE + UART_TXDATA, p[i]);
  }
  while (!(rd(UART_BASE + UART_STATUS) & BIT(UART_STATUS_EMPTY))) ;
  wr(UART_BASE + UART_CTRL, 0);
}

static uint8_t spi_xfer(uint8_t b) {
  wr(SPI_BASE + SPI_TXDATA, b);
  while (rd(SPI_BASE + SPI_STATUS) & BIT(SPI_STATUS_BUSY)) ;
  return (uint8_t)rd(SPI_BASE + SPI_RXDATA);
}

void flash_read(uint32_t a, uint8_t* out, uint32_t n, uint32_t clkdiv) {
  wr(SPI_BASE + SPI_CTRL, BIT(SPI_CTRL_EN) | (clkdiv << SPI_CLKDIV_LSB));
  wr(SPI_BASE + SPI_CS, 1);
  spi_xfer(0x03);
  spi_xfer(a >> 16); spi_xfer(a >> 8); spi_xfer(a);
  for (uint32_t i = 0; i < n; i++) out[i] = spi_xfer(0xFF);
  wr(SPI_BASE + SPI_CS, 0);
}
