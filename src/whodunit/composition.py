from collections.abc import Callable
from functools import cached_property
from threading import Lock

from whodunit.adapters.outbound.clang_compiler import ClangFirmwareCompiler
from whodunit.adapters.outbound.json_store import (
    JsonCaseRepository,
    JsonFaultCatalogue,
    JsonLinesReports,
    JsonPrompts,
    JsonTuning,
    SourceFolder,
)
from whodunit.adapters.outbound.sandbox import Sandbox
from whodunit.adapters.outbound.verilator_chips import VerilatorChipBuilder
from whodunit.adapters.outbound.verilator_simulator import VerilatorSimulator
from whodunit.application.case_factory import CaseFactory
from whodunit.application.detective import DetectiveOptions
from whodunit.application.evaluating import Evaluation
from whodunit.application.investigating import CaseShelf, InvestigationService
from whodunit.application.prompt_tuning import PromptTuning
from whodunit.application.workbench import Workshop
from whodunit.domain.investigation import ChipAccess
from whodunit.domain.scoring import Price
from whodunit.ports.outbound import LanguageModel, Tracer
from whodunit.settings import Settings

STAND_IN = "stand-in"
TUNING_FOLDERS = {ChipAccess.OPEN: "climb", ChipAccess.BLACKBOX: "climb-blackbox"}


class Application:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._data = settings.folder / "data"
        self._hardware = settings.folder / "hardware"
        self._build = settings.folder / "build"
        self._guard = Lock()

    @cached_property
    def faults(self) -> JsonFaultCatalogue:
        return JsonFaultCatalogue(self._data / "faults.json")

    @cached_property
    def cases(self) -> JsonCaseRepository:
        return JsonCaseRepository(self._data / "cases.json", self._data / "featured_cases.json", self.faults)

    @cached_property
    def shelf(self) -> CaseShelf:
        return CaseShelf(self.cases)

    @cached_property
    def reports(self) -> JsonLinesReports:
        return JsonLinesReports(self._data / self.settings.reports_file)

    @cached_property
    def workshop(self) -> Workshop:
        sources = SourceFolder(self._hardware).clean_sources()
        cache = {"OBJCACHE": "ccache", "CCACHE_DIR": str(self._build / "ccache")}
        sandbox = Sandbox(self._build / "home", cache)
        return Workshop(
            sources=sources,
            compiler=ClangFirmwareCompiler(self._hardware / "firmware", self._build, sandbox),
            chips=VerilatorChipBuilder(
                sources=sources,
                faults=self.faults.all(),
                simulator_folder=self._hardware / "simulator",
                ibex_folder=self.settings.folder / "third_party" / "ibex",
                build_folder=self._build,
                sandbox=sandbox,
            ),
            simulator=VerilatorSimulator(sandbox),
        )

    @cached_property
    def tuning(self) -> JsonTuning:
        return JsonTuning(self._data / TUNING_FOLDERS[self.settings.chip_access])

    @cached_property
    def prompts(self) -> JsonPrompts:
        return JsonPrompts(self.settings.folder / "prompts" / f"{self.settings.chip_access}.json", self.tuning)

    @cached_property
    def model(self) -> LanguageModel:
        from whodunit.adapters.outbound.mistral_model import MistralModel

        settings = self.settings
        return MistralModel(
            key=settings.mistral_key,
            url=settings.mistral_url,
            model=settings.model,
            temperature=settings.temperature,
            reasoning=settings.reasoning,
            label=STAND_IN if settings.uses_stand_in else None,
        )

    @cached_property
    def tracer(self) -> Tracer:
        from whodunit.adapters.outbound.telemetry import OpenTelemetryTracer

        return OpenTelemetryTracer(
            project="whodunit-standin" if self.settings.uses_stand_in else "whodunit",
            trace_folder=self._data / "traces",
            phoenix_url=self.settings.phoenix_url,
            langfuse=self.settings.langfuse,
            secrets=self.settings.secrets,
        )

    def investigations(self) -> InvestigationService:
        with self._guard:
            return self._investigations

    @cached_property
    def _investigations(self) -> InvestigationService:
        from whodunit.adapters.outbound.langgraph_engine import LangGraphEngine

        return InvestigationService(
            shelf=self.shelf,
            workshop=self.workshop,
            model=self.model,
            engine=LangGraphEngine(),
            tracer=self.tracer,
            prompts=self.prompts,
            options=DetectiveOptions(
                access=self.settings.chip_access,
                max_steps=self.settings.max_steps,
                language=self.settings.language,
            ),
        )

    def evaluation(self) -> Evaluation:
        return Evaluation(self.investigations(), self.reports, Price(), self.settings.workers)

    def case_factory(self) -> CaseFactory:
        return CaseFactory(self.workshop, self.faults, self.cases, self.settings.workers)

    def prompt_tuning(self, say: Callable[[str], None]) -> PromptTuning:
        return PromptTuning(
            evaluation=self.evaluation(),
            model=self.model,
            shelf=self.shelf,
            prompts=self.prompts,
            repository=self.tuning,
            access=self.settings.chip_access,
            max_steps=self.settings.max_steps,
            price=Price(),
            say=say,
        )
