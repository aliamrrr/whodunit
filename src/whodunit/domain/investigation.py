from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from whodunit.domain.board import Layer
from whodunit.domain.experiments import Experiment, Finding
from whodunit.domain.faults import Fault
from whodunit.domain.judgement import Outcome
from whodunit.domain.scenario import Scenario


class ChipAccess(StrEnum):
    OPEN = "open"
    BLACKBOX = "blackbox"


class Role(StrEnum):
    INVESTIGATOR = "investigator"
    SKEPTIC = "skeptic"
    REPAIRER = "repairer"


Prompts = Mapping[str, str]


@dataclass(frozen=True)
class RecordedCase:
    id: str
    fault: Fault
    scenario: Scenario
    outcome: Outcome
    index: int
    position: int
    cycles: int
    arrival: str
    findings: Mapping[Experiment, Finding]

    @property
    def layer(self) -> Layer:
        return self.fault.layer


@dataclass(frozen=True)
class Verdict:
    layer: Layer
    confidence: float
    reason: str


@dataclass(frozen=True)
class Proof:
    fixed: bool
    note: str
    patch: Mapping[str, str] | None = None


@dataclass(frozen=True)
class CaseReport:
    session: str
    view: str
    model: str
    case: int
    said: str
    confidence: float
    right: bool
    truth: str
    fault: str
    reason: str
    steps: int
    cycles: int
    sent_back: int
    repaired: bool
    patch: Mapping[str, str] | None
    proof: str
    evidence: Sequence[str]
    story: Sequence[Mapping[str, Any]]
    review: Mapping[str, str] | None
    seconds: float
    tokens_in: int
    tokens_out: int
    extra: Mapping[str, Any] = field(default_factory=dict)

    @property
    def solved(self) -> bool:
        return self.right and self.repaired
