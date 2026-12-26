import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass, replace

from whodunit.domain.board import CHIP_FILES, Parity, Peripheral
from whodunit.domain.datasheet import Datasheet
from whodunit.domain.errors import PatchRejected
from whodunit.domain.faults import Fault
from whodunit.domain.scenario import Scenario
from whodunit.domain.signals import flash_contents

SETUP_FILE = "test_setup.json"
INVALID_SETUP = "test_setup.json must stay valid and keep its entries"
LOWEST_CLOCKS_PER_BIT = 2
HIGHEST_CLOCKS_PER_BIT = 1000
MOST_EXTRA_BYTES = 64


@dataclass(frozen=True)
class LineMonitor:
    clocks_per_bit: int
    parity: Parity
    extra_bytes: bytes = b""

    def adapted(self, case: Scenario, scenario: Scenario) -> "LineMonitor":
        clocks_per_bit = scenario.clocks_per_bit + self.clocks_per_bit - case.clocks_per_bit
        parity = self.parity
        if scenario.parity != case.parity:
            parity = scenario.parity if self.parity == case.parity else scenario.parity.opposite
        return replace(self, clocks_per_bit=clocks_per_bit, parity=parity)


@dataclass(frozen=True)
class FlashExpectation:
    first_bytes: bytes


Setup = LineMonitor | FlashExpectation | None


@dataclass(frozen=True)
class CleanSources:
    chip: Mapping[str, str]
    system: str
    firmware: Mapping[str, str]
    datasheet: Datasheet


def build_case_files(sources: CleanSources, fault: Fault, scenario: Scenario) -> dict[str, str]:
    files = {
        scenario.peripheral.source_file: sources.chip[scenario.peripheral.source_file],
        "driver.c": sources.firmware["driver.c"],
        "test.c": sources.firmware["test.c"],
    }
    for mutation in fault.mutations:
        files[mutation.file] = mutation.plant(files[mutation.file])
    files["datasheet.json"] = _datasheet_text(sources.datasheet, fault)
    setup = _setup_text(fault, scenario)
    if setup:
        files[SETUP_FILE] = setup
    return files


def chip_files(sources: CleanSources, files: Mapping[str, str]) -> dict[str, str]:
    return {name: files.get(name, sources.chip[name]) for name in CHIP_FILES}


def _datasheet_text(datasheet: Datasheet, fault: Fault) -> str:
    document = copy.deepcopy(dict(datasheet))
    for block, entries in fault.datasheet.items():
        document[block].update(entries)
    return json.dumps(document, indent=1)


def _setup_text(fault: Fault, scenario: Scenario) -> str:
    if scenario.peripheral is Peripheral.UART:
        parity = scenario.parity.opposite if fault.test_setup.parity_inverted else scenario.parity
        document: dict[str, object] = {
            "line_monitor": {
                "clocks_per_bit": scenario.clocks_per_bit + fault.test_setup.extra_clocks_per_bit,
                "parity": parity.label,
            },
            "expected": "exactly the bytes of the message that is sent, then extra_expected_bytes_hex",
            "extra_expected_bytes_hex": fault.test_setup.extra_bytes_hex,
        }
    elif scenario.peripheral is Peripheral.SPI:
        first_bytes = fault.test_setup.stale_first_bytes_hex or true_first_bytes(scenario).hex()
        document = {
            "expected": "the flash contents, with the first four bytes taken from first_expected_bytes_hex",
            "first_expected_bytes_hex": first_bytes,
        }
    else:
        return ""
    return json.dumps(document, indent=1)


def true_first_bytes(scenario: Scenario) -> bytes:
    return bytes(flash_contents(scenario.flash_address, 4, scenario.flash_seed))


def parse_setup(peripheral: Peripheral, text: str | None) -> Setup:
    if peripheral is Peripheral.DMA:
        return None
    try:
        document = json.loads(text or "")
        return _line_monitor(document) if peripheral is Peripheral.UART else _flash_expectation(document)
    except (ValueError, KeyError, TypeError, RecursionError):
        raise PatchRejected(INVALID_SETUP) from None


def _line_monitor(document: dict) -> LineMonitor:
    if set(document) != {"line_monitor", "expected", "extra_expected_bytes_hex"}:
        raise ValueError(INVALID_SETUP)
    monitor = document["line_monitor"]
    clocks_per_bit = monitor["clocks_per_bit"]
    extra_bytes = bytes.fromhex(document["extra_expected_bytes_hex"])
    in_range = type(clocks_per_bit) is int and LOWEST_CLOCKS_PER_BIT <= clocks_per_bit <= HIGHEST_CLOCKS_PER_BIT
    if not in_range or len(extra_bytes) > MOST_EXTRA_BYTES:
        raise ValueError(INVALID_SETUP)
    if monitor["parity"] not in ("none", "even", "odd"):
        raise ValueError(INVALID_SETUP)
    return LineMonitor(clocks_per_bit, Parity.from_label(monitor["parity"]), extra_bytes)


def _flash_expectation(document: dict) -> FlashExpectation:
    if set(document) != {"expected", "first_expected_bytes_hex"}:
        raise ValueError(INVALID_SETUP)
    first_bytes = bytes.fromhex(document["first_expected_bytes_hex"])
    if len(first_bytes) != 4:
        raise ValueError(INVALID_SETUP)
    return FlashExpectation(first_bytes)
