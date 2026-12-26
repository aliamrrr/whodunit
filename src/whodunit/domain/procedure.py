from collections.abc import Sequence

from whodunit.domain.board import (
    FLASH_READ_COMMAND,
    SPI_CHIP_SELECT,
    SPI_PAGE,
    UART_PAGE,
    WARMUP_DESTINATION,
    WARMUP_LENGTH,
    WARMUP_SOURCE,
    Parity,
    Peripheral,
)
from whodunit.domain.datasheet import Datasheet, baud_divider, encoded_length
from whodunit.domain.observation import Recording, RegisterAccess
from whodunit.domain.scenario import Scenario

PAGE_SIZE = 0x1000
DMA_REGISTERS_END = 0x20
COPY_STARTED = 1
COPY_USED = 2


def audit_register_procedure(
    datasheet: Datasheet, scenario: Scenario, recording: Recording, requested_flash_address: int
) -> list[str]:
    if scenario.peripheral is Peripheral.DMA:
        return _audit_dma(datasheet, scenario, recording)
    if scenario.peripheral is Peripheral.UART:
        return _audit_uart(datasheet, scenario, recording.accesses)
    return _audit_spi(datasheet, scenario, recording, requested_flash_address)


def _bit(value: int, position: int) -> bool:
    return bool(value >> position & 1)


def _writes_in_page(accesses: Sequence[RegisterAccess], page: int) -> list[RegisterAccess]:
    return [access for access in accesses if access.is_write and page <= access.address < page + PAGE_SIZE]


def _first_value(writes: Sequence[RegisterAccess], address: int, default: int | None = 0) -> int | None:
    return next((write.value for write in writes if write.address == address), default)


def _audit_dma(datasheet: Datasheet, scenario: Scenario, recording: Recording) -> list[str]:
    dma, accesses, marks = datasheet["dma"], recording.accesses, recording.marks
    source, destination, length = WARMUP_SOURCE, WARMUP_DESTINATION, WARMUP_LENGTH
    if COPY_STARTED in marks:
        source, destination, length = scenario.source, recording.final_destination, scenario.length
    start = next(
        (
            i
            for i, access in enumerate(accesses)
            if i > marks.get(COPY_STARTED, -1)
            and access.is_write
            and access.address == dma["CTRL"]
            and _bit(access.value, dma["CTRL.START"])
        ),
        None,
    )
    if start is None:
        return ["START was never written"]
    before = accesses[:start]
    written = {a.address: a.value for a in before if a.is_write and a.address < DMA_REGISTERS_END}
    violations = []
    wanted_length = encoded_length(datasheet, length)
    if written.get(dma["LEN"]) != wanted_length:
        violations.append(f"LEN = {written.get(dma['LEN'])}, datasheet asks for {wanted_length}")
    if written.get(dma["SRC"]) != source:
        violations.append("SRC is wrong")
    if written.get(dma["DST"]) != destination:
        violations.append("DST is wrong")
    if not _done_was_cleared(dma, before):
        violations.append("DONE was not cleared before START")
    if COPY_USED in marks and not _completion_was_seen(dma, scenario, accesses[start : marks[COPY_USED]]):
        violations.append("copy was used before completion was seen")
    return violations


def _done_was_cleared(dma: Datasheet, before: Sequence[RegisterAccess]) -> bool:
    clear_value = 1 << dma["STATUS.DONE"] if dma["DONE_clear"] == "write 1" else 0
    previous_start = max((i for i, a in enumerate(before) if a.is_write and a.address == dma["CTRL"]), default=-1)
    return any(
        a.is_write and a.address == dma["STATUS"] and a.value == clear_value for a in before[previous_start + 1 :]
    )


def _completion_was_seen(dma: Datasheet, scenario: Scenario, during: Sequence[RegisterAccess]) -> bool:
    status = [access for access in during if access.address == dma["STATUS"]]
    polled = any(not access.is_write and _bit(access.value, dma["STATUS.DONE"]) for access in status)
    return polled or (scenario.interrupt and any(access.is_write for access in status))


def _audit_uart(datasheet: Datasheet, scenario: Scenario, accesses: Sequence[RegisterAccess]) -> list[str]:
    uart, writes = datasheet["uart"], _writes_in_page(accesses, UART_PAGE)
    violations = []
    divider = _first_value(writes, UART_PAGE + uart["BAUDDIV"], None)
    wanted_divider = baud_divider(datasheet, scenario.clocks_per_bit)
    if divider != wanted_divider:
        violations.append(f"BAUDDIV = {divider}, datasheet asks for {wanted_divider}")
    control = _first_value(writes, UART_PAGE + uart["CTRL"])
    wanted_control = _uart_control(uart, scenario)
    if control != wanted_control:
        violations.append(f"CTRL = {control}, datasheet asks for {wanted_control}")
    status, unchecked = None, 0
    for access in accesses:
        reads_status = access.address == UART_PAGE + uart["STATUS"] and not access.is_write
        sends_byte = access.address == UART_PAGE + uart["TXDATA"] and access.is_write
        switches_off = access.address == UART_PAGE + uart["CTRL"] and access.is_write and access.value == 0
        if reads_status:
            status = access.value
        elif sends_byte:
            unchecked += status is None or _bit(status, uart["STATUS.TX_FULL"])
            status = None
        elif switches_off and (status is None or not _bit(status, uart["STATUS.TX_EMPTY"])):
            violations.append("switched off before TX_EMPTY")
    if unchecked:
        violations.append(f"{unchecked} writes without checking TX_FULL")
    return violations


def _uart_control(uart: Datasheet, scenario: Scenario) -> int:
    control = 1 << uart["CTRL.EN"]
    if scenario.parity is not Parity.NONE:
        control |= 1 << uart["CTRL.PARITY_EN"]
        if (scenario.parity is Parity.ODD) == (uart["PARITY_ODD_value"] == 1):
            control |= 1 << uart["CTRL.PARITY_ODD"]
    return control


def _audit_spi(datasheet: Datasheet, scenario: Scenario, recording: Recording, address: int) -> list[str]:
    spi, writes = datasheet["spi"], _writes_in_page(recording.accesses, SPI_PAGE)
    violations = []
    control = _first_value(writes, SPI_PAGE + spi["CTRL"])
    wanted_control = 1 << spi["CTRL.EN"] | scenario.clock_divider << spi["CTRL.CLKDIV_lsb"]
    if control != wanted_control:
        violations.append(f"CTRL = {control}, datasheet asks for {wanted_control}")
    command = [write.value for write in writes if write.address == SPI_PAGE][:4]
    if command != [FLASH_READ_COMMAND, address >> 16 & 0xFF, address >> 8 & 0xFF, address & 0xFF]:
        violations.append("command bytes are in the wrong order")
    selections = [write.value for write in writes if write.address == SPI_PAGE + SPI_CHIP_SELECT]
    if selections != [1, 0] and recording.finished:
        violations.append("chip select toggles during the command")
    early = _early_reads(spi, recording.accesses)
    if early:
        violations.append(f"{early} reads of RXDATA before BUSY cleared")
    return violations


def _early_reads(spi: Datasheet, accesses: Sequence[RegisterAccess]) -> int:
    status: int | None = 1
    early = 0
    for access in accesses:
        if access.address == SPI_PAGE and access.is_write:
            status = None
        elif access.address == SPI_PAGE + spi["STATUS"] and not access.is_write:
            status = access.value
        elif access.address == SPI_PAGE + spi["RXDATA"] and not access.is_write:
            early += status is None or _bit(status, spi["STATUS.BUSY"])
    return early
