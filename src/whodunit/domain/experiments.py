from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

from whodunit.domain.board import Parity, Peripheral
from whodunit.domain.judgement import Trial
from whodunit.domain.observation import Recording
from whodunit.domain.scenario import Scenario
from whodunit.domain.signals import decode_serial_line, word_at

PROBE_BYTE = 0x55
PROBE_CLOCKS_PER_BIT = 10
PROBE_HALF_PERIOD = 5
PROBE_DMA_BYTES = 8
DMA_LENGTH_REGISTER = 8


class Experiment(StrEnum):
    SECOND_CHECKER = "second_checker"
    REGISTER_TRACE = "register_trace"
    DATASHEET_PROBE = "datasheet_probe"
    SIMPLE_INPUT = "simple_input"
    SLOW_MOTION = "slow_motion"
    SIGNAL_COUNT = "signal_count"
    OTHER_DATA = "other_data"
    FEED_CHECKER = "feed_checker"


@dataclass(frozen=True)
class Finding:
    level: int
    cycles: int
    message: str

    def describe(self, experiment: Experiment) -> str:
        if experiment is Experiment.OTHER_DATA:
            return self.message
        return f"{'Problem found' if self.level else 'Nothing unusual'}: {self.message}"


def second_checker(trial: Trial) -> Finding:
    message = f"{trial.correct} of {trial.length} bytes are really correct"
    return Finding(int(not trial.intact), trial.cycles, message)


def register_trace(violations: Sequence[str], cycles: int) -> Finding:
    message = violations[0] if violations else "every register access follows the datasheet"
    return Finding(int(bool(violations)), cycles, message)


def datasheet_probe(peripheral: Peripheral, recording: Recording) -> Finding:
    results = [word_at(recording.probe_results, i) for i in range(3)]
    if peripheral is Peripheral.DMA:
        problems = _dma_probe_problems(results)
    elif peripheral is Peripheral.UART:
        problems = _uart_probe_problems(results, recording)
    else:
        problems = _spi_probe_problems(results, recording)
    message = problems[0] if problems else "chip and datasheet agree on the basics"
    return Finding(int(bool(problems)), recording.cycles, message)


def _dma_probe_problems(results: Sequence[int]) -> list[str]:
    bytes_moved, done_seen, done_after_clear = results
    problems = []
    if bytes_moved != PROBE_DMA_BYTES:
        problems.append(f"asked for {PROBE_DMA_BYTES} bytes, chip moved {bytes_moved}")
    if done_seen != 1:
        problems.append("DONE not seen where documented")
    if done_after_clear != 0:
        problems.append("DONE does not clear as documented")
    return problems


def _uart_probe_problems(results: Sequence[int], recording: Recording) -> list[str]:
    edges, problems = recording.serial_edges, []
    gaps = [later[0] - earlier[0] for earlier, later in pairwise(edges)]
    frames = decode_serial_line(edges, PROBE_CLOCKS_PER_BIT, Parity.EVEN)
    if not edges:
        problems.append("nothing was sent")
    elif min(gaps) != PROBE_CLOCKS_PER_BIT:
        problems.append(f"a bit lasts {min(gaps)} clocks, documented {PROBE_CLOCKS_PER_BIT}")
    elif [frame.value for frame in frames] != [PROBE_BYTE] or not all(frame.valid for frame in frames):
        problems.append("parity is not as documented")
    if results[0] != 1:
        problems.append("TX_EMPTY not seen where documented")
    return problems


def _spi_probe_problems(results: Sequence[int], recording: Recording) -> list[str]:
    edges, problems = recording.clock_edges, []
    if list(results[:2]) != [1, 0]:
        problems.append("BUSY not seen where documented")
    if len(edges) > 1 and edges[1][0] - edges[0][0] != PROBE_HALF_PERIOD:
        problems.append(f"half period is {edges[1][0] - edges[0][0]} clocks, documented {PROBE_HALF_PERIOD}")
    if len(edges) != 16:
        problems.append(f"{len(edges) // 2} clock pulses for one byte")
    return problems


def simple_input(trial: Trial) -> Finding:
    message = "simplest case passes" if trial.passed else f"simplest case also fails ({trial.outcome})"
    return Finding(int(not trial.passed), trial.cycles, message)


def slow_motion(trial: Trial) -> Finding:
    message = "passes when register writes are spaced out" if trial.passed else "still fails when slowed down"
    return Finding(int(not trial.passed), trial.cycles, message)


def signal_count(scenario: Scenario, recording: Recording) -> Finding:
    if scenario.peripheral is Peripheral.DMA:
        moved = sum(write.byte_enable.bit_count() for write in recording.dma_writes)
        lengths = [a.value for a in recording.accesses if a.is_write and a.address == DMA_LENGTH_REGISTER]
        asked = sum(lengths[-recording.jobs :]) if recording.jobs else 0
        agree, message = moved == asked, f"LEN register asked for {asked} bytes, chip moved {moved}"
    elif scenario.peripheral is Peripheral.UART:
        agree = recording.frames == recording.pushes
        message = f"{recording.pushes} bytes written, {recording.frames} frames sent"
    else:
        agree = recording.samples == 8 * recording.transfers
        message = f"{recording.transfers} transfers, {recording.samples} bits sampled"
    return Finding(int(not agree), recording.cycles, message)


def other_data(trials: Sequence[Trial]) -> Finding:
    failures = sum(not trial.passed for trial in trials)
    level = 0 if failures == 0 else 2 if failures == len(trials) else 1
    return Finding(level, sum(t.cycles for t in trials), f"{failures} of {len(trials)} other inputs fail")


def feed_checker(trial: Trial, cycles: int) -> Finding:
    message = "checker accepts a perfect answer" if trial.passed else "checker rejects a perfect answer"
    return Finding(int(not trial.passed), cycles, message)


def symptom_position(trial: Trial) -> int:
    if trial.index == 0:
        return 0
    return 2 if trial.index >= trial.length - 1 else 1
