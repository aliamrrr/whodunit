# The board

![The simulated board](images/board.svg)

## Parts

| Part | File | Role |
|---|---|---|
| Processor | Ibex, fetched by `make setup` | RISC-V core from lowRISC, pinned to one commit |
| DMA | `hardware/rtl/dma.sv` | Copies memory. Four states: `IDLE`, `SETUP`, `READ`, `WRITE` |
| UART | `hardware/rtl/uart.sv` | Sends bytes through a queue of 8, with optional parity |
| SPI | `hardware/rtl/spi.sv` | Mode 0, most significant bit first |
| System | `hardware/rtl/soc.sv` | Memory, address decoding and wiring |
| Drivers | `hardware/firmware/driver.c` | Polling and interrupt DMA, UART, flash read |
| Acceptance test | `hardware/firmware/test.c` | Runs one scenario and announces a verdict |
| Datasheet probe | `hardware/firmware/probe.c` | Checks the datasheet's basic claims without the drivers |
| Simulator | `hardware/simulator/main.cpp` | Drives the clock, plays the flash chip, records everything |

## Memory map

| Address | Contents |
|---|---|
| `0x00100000` | Firmware, then its data and stack |
| `0x00108000` | Source buffer |
| `0x0010A000` | Destination buffer |
| `0x0010C000` | Expected data |
| `0x0010E000` | Mailbox: the inputs of the scenario |
| `0x10000000` | DMA registers |
| `0x10001000` | UART registers |
| `0x10002000` | SPI registers |
| `0x10003000` | Simulator marks and exit code |

## Registers

One line of `datasheet.json` becomes one definition in `regs_gen.h`. The drivers use only those names, so correct firmware built from a wrong datasheet misbehaves, exactly as in real life.

| Offset | DMA | UART | SPI |
|---|---|---|---|
| `0x00` | `SRC` | `TXDATA` | `TXDATA` |
| `0x04` | `DST` | `STATUS` | `RXDATA` |
| `0x08` | `LEN` | `BAUDDIV` | `STATUS` |
| `0x0C` | `CTRL` | `CTRL` | `CTRL` |
| `0x10` | `STATUS` | | `CS` |

## The 50 faults

| Layer | Count | Examples |
|---|---|---|
| Chip | 13 | Byte counter only 6 bits wide, interrupt never raised, parity ignores bit 7 |
| Firmware | 13 | Length kept in 8 bits, stale `DONE` flag, address sent low byte first |
| Datasheet | 12 | Two bits swapped, length documented in words, wrong baud formula |
| Test | 12 | Checks one byte too many, does not wait, expects the wrong parity |

A case counts only if three things are true. The test fails with the fault in place. The healthy board passes the same test. The fault is a known edit to one layer, so blame is never a matter of opinion. `make cases` tries 3,000 scenarios and keeps 499.

## Limits

This is a digital simulation. It has no analog effects, no temperature and no electrical noise. One author wrote the faults and the experiments, so harder and independent faults would be a fairer test.
