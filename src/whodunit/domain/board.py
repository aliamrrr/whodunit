from enum import IntEnum, StrEnum
from types import MappingProxyType

SOURCE_BUFFER = 0x108000
DESTINATION_BUFFER = 0x10A000
WARMUP_SOURCE = 0x109000
WARMUP_DESTINATION = 0x10B000
WARMUP_LENGTH = 16
EXPECTED_BUFFER = 0x10C000
MAILBOX = 0x10E000
MAILBOX_DESTINATION = 0x10E00C
TEST_INFO = 0x10E100
PROBE_RESULTS = 0x10E200

UART_PAGE = 0x1000
SPI_PAGE = 0x2000
MARK_REGISTER = 0x3000
SPI_CHIP_SELECT = 0x10
FLASH_READ_COMMAND = 0x03

MAX_CYCLES = 60_000


class Layer(StrEnum):
    CHIP = "chip"
    FIRMWARE = "firmware"
    DATASHEET = "datasheet"
    TEST = "test"


class Peripheral(IntEnum):
    DMA = 0
    UART = 1
    SPI = 2

    @property
    def block(self) -> str:
        return self.name.lower()

    @property
    def source_file(self) -> str:
        return f"{self.block}.sv"


class Parity(IntEnum):
    NONE = 0
    EVEN = 1
    ODD = 2

    @property
    def label(self) -> str:
        return self.name.lower()

    @property
    def opposite(self) -> "Parity":
        return Parity.NONE if self is Parity.NONE else Parity(3 - self)

    @classmethod
    def from_label(cls, label: str) -> "Parity":
        return cls[label.upper()]


CHIP_FILES = tuple(peripheral.source_file for peripheral in Peripheral)
LAYER_FILES = MappingProxyType(
    {
        Layer.CHIP: CHIP_FILES,
        Layer.FIRMWARE: ("driver.c",),
        Layer.DATASHEET: ("datasheet.json",),
        Layer.TEST: ("test.c", "test_setup.json"),
    }
)
