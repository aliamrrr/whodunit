from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from random import Random
from statistics import mean, stdev

from whodunit.domain.board import Layer
from whodunit.domain.experiments import Experiment
from whodunit.domain.investigation import CaseReport, ChipAccess, RecordedCase

REPAIR_POINTS = 0.5
CONFIDENCE_PENALTY = 0.25
STEP_PENALTY = 0.1
RESAMPLES = 4000


@dataclass(frozen=True)
class Price:
    dollars_per_million_input_tokens: float = 0.105
    dollars_per_million_output_tokens: float = 0.30

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        input_cost = tokens_in * self.dollars_per_million_input_tokens
        return (input_cost + tokens_out * self.dollars_per_million_output_tokens) / 1e6


@dataclass
class Budget:
    dollars: float
    spent: float = 0.0

    def add(self, amount: float) -> None:
        self.spent += amount

    @property
    def exhausted(self) -> bool:
        return self.spent >= self.dollars


def points(report: CaseReport, access: ChipAccess, max_steps: int) -> float:
    closed_chip_named = access is ChipAccess.BLACKBOX and report.said == Layer.CHIP
    score = float(report.right)
    score += REPAIR_POINTS * (report.right and (report.repaired or closed_chip_named))
    score -= CONFIDENCE_PENALTY * confidence_error(report)
    return score - STEP_PENALTY * min(1, report.steps / max_steps)


def confidence_error(report: CaseReport) -> float:
    return (report.confidence - report.right) ** 2


def share(values: Iterable[bool]) -> float:
    return mean(float(value) for value in values)


def signal_to_noise(gains: Sequence[float]) -> float:
    error = stdev(gains) / len(gains) ** 0.5
    return mean(gains) / error if error else 0.0


def gain_range(gains_by_fault: Mapping[str, Sequence[float]], random: Random) -> tuple[float, float]:
    faults = list(gains_by_fault)
    averages = {fault: mean(gains) for fault, gains in gains_by_fault.items()}
    resampled = sorted(mean(averages[f] for f in random.choices(faults, k=len(faults))) for _ in range(RESAMPLES))
    return resampled[RESAMPLES // 40], resampled[-RESAMPLES // 40 - 1]


def checklist_verdict(case: RecordedCase) -> Layer:
    if not case.findings[Experiment.SECOND_CHECKER].level:
        return Layer.TEST
    if case.findings[Experiment.REGISTER_TRACE].level:
        return Layer.FIRMWARE
    if case.findings[Experiment.DATASHEET_PROBE].level:
        return Layer.DATASHEET
    return Layer.CHIP
