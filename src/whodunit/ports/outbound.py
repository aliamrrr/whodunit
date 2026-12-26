from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from whodunit.domain.casefiles import CleanSources
from whodunit.domain.faults import Fault
from whodunit.domain.investigation import CaseReport, Prompts, RecordedCase
from whodunit.domain.observation import Recording
from whodunit.domain.scenario import Scenario


@dataclass(frozen=True)
class FirmwareImage:
    path: Path


@dataclass(frozen=True)
class ChipModel:
    executable: Path
    switch: int = 0


@dataclass(frozen=True)
class SimulationRequest:
    firmware: FirmwareImage
    chip: ChipModel
    scenario: Scenario
    probe_datasheet: bool = False
    slow_firmware: bool = False
    feed_checker: bool = False
    expected_first_bytes: bytes | None = None
    corrupted_address: int | None = None


class SourceRepository(Protocol):
    def clean_sources(self) -> CleanSources: ...


class FirmwareCompiler(Protocol):
    def compile(self, driver: str, test: str, register_header: str) -> FirmwareImage: ...


class ChipBuilder(Protocol):
    def switchable_chip(self) -> ChipModel: ...

    def build(self, sources: Mapping[str, str]) -> ChipModel: ...


class Simulator(Protocol):
    def simulate(self, request: SimulationRequest) -> Recording: ...


class FaultCatalogue(Protocol):
    def all(self) -> Sequence[Fault]: ...

    def get(self, fault_id: str) -> Fault: ...


class CaseRepository(Protocol):
    def all(self) -> Sequence[RecordedCase]: ...

    def featured(self) -> Sequence[RecordedCase]: ...

    def replace(self, cases: Sequence[RecordedCase]) -> None: ...


class ReportRepository(Protocol):
    def add(self, report: CaseReport) -> None: ...

    def all(self) -> list[CaseReport]: ...


class PromptRepository(Protocol):
    def original(self) -> Prompts: ...

    def recommended(self) -> Prompts: ...


class TuningRepository(Protocol):
    def load_state(self) -> dict[str, Any] | None: ...

    def save_state(self, state: Mapping[str, Any]) -> None: ...

    def load_final(self) -> dict[str, Any] | None: ...

    def save_final(self, result: Mapping[str, Any], reports: Mapping[str, Sequence[CaseReport]]) -> None: ...


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True)
class Message:
    role: str
    text: str
    calls: tuple[ToolCall, ...] = ()
    answers: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    original: Any = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: Mapping[str, Any]


class LanguageModel(Protocol):
    @property
    def name(self) -> str: ...

    def check_access(self) -> None: ...

    def reply(self, messages: Sequence[Message], tools: Sequence[Tool], reasoning: str | None = None) -> Message: ...


class Span(Protocol):
    @property
    def id(self) -> str: ...

    def finish(self, output: Any, **attributes: Any) -> None: ...


class Tracer(Protocol):
    @property
    def destinations(self) -> Sequence[str]: ...

    def session(self, session: str, metadata: Mapping[str, Any]) -> AbstractContextManager[None]: ...

    def span(self, name: str, kind: str, value: Any) -> AbstractContextManager[Span]: ...

    def score(self, span_id: str, scores: Mapping[str, tuple[float, str | None]]) -> None: ...


Node = Callable[[Mapping[str, Any]], dict[str, Any]]
Route = Callable[[Mapping[str, Any]], str]


@dataclass(frozen=True)
class Workflow:
    state_type: type
    start: str
    nodes: Mapping[str, Node]
    steps: Mapping[str, str]
    choices: Mapping[str, tuple[Route, tuple[str, ...]]]
    last: str


class WorkflowEngine(Protocol):
    def run(
        self, workflow: Workflow, state: Mapping[str, Any], on_state: Callable[[Mapping[str, Any]], None]
    ) -> Mapping[str, Any]: ...
