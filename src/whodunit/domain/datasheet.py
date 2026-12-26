import json
from collections.abc import Mapping
from typing import Any

from whodunit.domain.errors import PatchRejected

BLOCKS = ("dma", "uart", "spi")
ALLOWED_WORDS = {
    "LEN_unit": ("bytes", "bytes minus one", "words"),
    "DONE_clear": ("write 0", "write 1"),
    "BAUDDIV_formula": ("clocks per bit", "clocks per bit - 1"),
}
LENGTH_ENCODING = {"bytes": "(n)", "bytes minus one": "((n) - 1)", "words": "(((n) + 3) / 4)"}
HIGHEST_NUMBER = 31

Datasheet = Mapping[str, Any]


def parse_datasheet(text: str, reference: Datasheet) -> Datasheet:
    try:
        document = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise PatchRejected(f"datasheet.json is not valid JSON: {error}") from None
    if not isinstance(document, dict):
        raise PatchRejected("datasheet.json must stay an object")
    for block in BLOCKS:
        _check_block(block, document.get(block), reference[block])
    return document


def _check_block(name: str, block: Any, reference: Mapping[str, Any]) -> None:
    if not isinstance(block, dict) or set(block) != set(reference):
        raise PatchRejected(f"the {name} section must keep the same entries")
    for key, value in block.items():
        words = ALLOWED_WORDS.get(key)
        if words and value not in words:
            raise PatchRejected(f"{key} must be one of {sorted(words)}")
        if not words and not (type(value) is int and 0 <= value <= HIGHEST_NUMBER):
            raise PatchRejected(f"{name} {key} must be a number from 0 to {HIGHEST_NUMBER}")


def encoded_length(datasheet: Datasheet, length: int) -> int:
    unit = datasheet["dma"]["LEN_unit"]
    return {"bytes": length, "bytes minus one": length - 1, "words": (length + 3) // 4}[unit]


def baud_divider(datasheet: Datasheet, clocks_per_bit: int) -> int:
    return clocks_per_bit - datasheet["uart"]["BAUDDIV_formula"].endswith("- 1")


def register_header(datasheet: Datasheet) -> str:
    dma, uart, spi = (datasheet[block] for block in BLOCKS)
    done_clear = f"(1u << {dma['STATUS.DONE']})" if dma["DONE_clear"] == "write 1" else "0u"
    divider = "((c) - 1)" if uart["BAUDDIV_formula"].endswith("- 1") else "(c)"
    definitions = [
        *((f"DMA_{name}", dma[name]) for name in ("SRC", "DST", "LEN", "CTRL", "STATUS")),
        ("DMA_LEN_ENC(n)", LENGTH_ENCODING[dma["LEN_unit"]]),
        ("DMA_CTRL_START", dma["CTRL.START"]),
        ("DMA_CTRL_IRQ_EN", dma["CTRL.IRQ_EN"]),
        ("DMA_STATUS_DONE", dma["STATUS.DONE"]),
        ("DMA_DONE_CLEAR", done_clear),
        *((f"UART_{name}", uart[name]) for name in ("TXDATA", "STATUS", "BAUDDIV", "CTRL")),
        ("UART_DIV_ENC(c)", divider),
        ("UART_CTRL_EN", uart["CTRL.EN"]),
        ("UART_CTRL_PARITY_EN", uart["CTRL.PARITY_EN"]),
        ("UART_CTRL_PARITY_ODD", uart["CTRL.PARITY_ODD"]),
        ("UART_PARITY_ODD_VAL", uart["PARITY_ODD_value"]),
        ("UART_STATUS_FULL", uart["STATUS.TX_FULL"]),
        ("UART_STATUS_EMPTY", uart["STATUS.TX_EMPTY"]),
        *((f"SPI_{name}", spi[name]) for name in ("TXDATA", "RXDATA", "STATUS", "CTRL", "CS")),
        ("SPI_CTRL_EN", spi["CTRL.EN"]),
        ("SPI_CLKDIV_LSB", spi["CTRL.CLKDIV_lsb"]),
        ("SPI_STATUS_BUSY", spi["STATUS.BUSY"]),
    ]
    return "\n".join(["#pragma once", *(f"#define {name} {value}" for name, value in definitions)]) + "\n"
