from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from whodunit.domain.board import FLASH_READ_COMMAND, Peripheral
from whodunit.domain.casefiles import LineMonitor
from whodunit.domain.observation import Recording
from whodunit.domain.scenario import Scenario
from whodunit.domain.signals import Edge, decode_serial_line, flash_contents, pattern


class Outcome(StrEnum):
    PASS = "pass"
    MISMATCH = "mismatch"
    TIMEOUT = "timeout"
    HANG = "hang"


FLASH_COMMAND_BYTES = 4
EXIT_CODES = {1: Outcome.PASS, 2: Outcome.MISMATCH, 3: Outcome.TIMEOUT}


@dataclass(frozen=True)
class Trial:
    outcome: Outcome
    index: int
    cycles: int
    expected: tuple[int, ...]
    arrived: tuple[int | None, ...]
    correct: int
    intact: bool

    @property
    def passed(self) -> bool:
        return self.outcome is Outcome.PASS

    @property
    def length(self) -> int:
        return len(self.expected)


def true_data(scenario: Scenario) -> list[int]:
    if scenario.peripheral is Peripheral.SPI:
        return flash_contents(scenario.flash_address, scenario.length, scenario.flash_seed)
    return pattern(scenario.seed, scenario.length)


def judge_memory_trial(scenario: Scenario, recording: Recording) -> Trial:
    expected = true_data(scenario)
    arrived = arrived_in_memory(scenario, recording)
    correct = sum(got == want for got, want in zip(arrived, expected, strict=False))
    return Trial(
        outcome=EXIT_CODES.get(recording.exit_code, Outcome.HANG),
        index=recording.test_index,
        cycles=recording.cycles,
        expected=tuple(expected),
        arrived=tuple(arrived),
        correct=correct,
        intact=correct == len(expected),
    )


def arrived_in_memory(scenario: Scenario, recording: Recording) -> list[int | None]:
    if scenario.peripheral is Peripheral.SPI:
        return list(recording.destination[: scenario.length])
    moved = recording.bytes_moved_by_dma
    base = recording.final_destination & 0xFFFF
    return [moved.get(base + offset) for offset in range(scenario.length)]


def judge_serial_trial(
    scenario: Scenario, recording: Recording, monitor: LineMonitor, perfect_line: Sequence[Edge] | None = None
) -> Trial:
    message = true_data(scenario)
    expected = message + list(monitor.extra_bytes)
    line = recording.serial_edges if perfect_line is None else perfect_line
    heard = decode_serial_line(line, monitor.clocks_per_bit, monitor.parity)
    values = [frame.value for frame in heard]
    accepted = values == expected and all(frame.valid for frame in heard)
    if perfect_line is None and not recording.finished:
        outcome = Outcome.HANG
    else:
        outcome = Outcome.PASS if accepted else Outcome.MISMATCH
    truth = decode_serial_line(recording.serial_edges, scenario.clocks_per_bit, scenario.parity)
    correct = sum(frame.valid and frame.value == want for frame, want in zip(truth, message, strict=False))
    return Trial(
        outcome=outcome,
        index=0 if values == expected else first_difference(expected, values),
        cycles=recording.cycles,
        expected=tuple(message),
        arrived=tuple(frame.value for frame in truth[: scenario.length]),
        correct=correct,
        intact=correct == len(message) == len(truth),
    )


def first_difference(expected: Sequence[int], got: Sequence[int]) -> int:
    pairs = enumerate(zip(expected, got, strict=False))
    return next((i for i, (want, value) in pairs if want != value), min(len(expected), len(got)))


def used_the_hardware(scenario: Scenario, recording: Recording) -> bool:
    if scenario.peripheral is not Peripheral.SPI:
        return True
    address = scenario.flash_address
    command = (FLASH_READ_COMMAND, address >> 16 & 0xFF, address >> 8 & 0xFF, address & 0xFF)
    read_from_flash = any(logged[:4] == command for logged in recording.flash_commands)
    return read_from_flash and recording.samples >= 8 * (FLASH_COMMAND_BYTES + scenario.length)


def accepted_by_receiver(scenario: Scenario, recording: Recording) -> list[int | None]:
    if scenario.peripheral is Peripheral.UART:
        frames = decode_serial_line(recording.serial_edges, scenario.clocks_per_bit, scenario.parity)
        received = [frame.value if frame.valid else None for frame in frames[: scenario.length]]
    elif scenario.peripheral is Peripheral.SPI:
        completed = max(0, recording.transfers - FLASH_COMMAND_BYTES)
        received = list(recording.destination[: min(completed, scenario.length)])
    else:
        received = arrived_in_memory(scenario, recording)
    return received + [None] * (scenario.length - len(received))


def draw_arrival(scenario: Scenario, recording: Recording) -> str:
    pairs = zip(accepted_by_receiver(scenario, recording), true_data(scenario), strict=True)
    return "".join("-" if got is None else "o" if got == want else "x" for got, want in pairs)
