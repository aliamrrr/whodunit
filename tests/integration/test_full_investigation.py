import json
import re

import pytest

pytest.importorskip("langgraph")

from tests.support.stand_in import StandInMistral, start_stand_in
from whodunit.adapters.outbound.json_store import JsonLinesReports
from whodunit.adapters.outbound.langgraph_engine import LangGraphEngine
from whodunit.adapters.outbound.mistral_model import MistralModel
from whodunit.adapters.outbound.telemetry import OpenTelemetryTracer
from whodunit.application.detective import DetectiveOptions
from whodunit.application.evaluating import Evaluation
from whodunit.application.investigating import InvestigationService
from whodunit.domain.investigation import ChipAccess
from whodunit.domain.scoring import Price
from whodunit.settings import LangfuseSettings, Secret

FAKE_KEY = "a-fake-key-used-only-in-tests"
HINTS = re.compile(r"mutant|planted|fault_i|\b[CFDT]\d{1,2}-\d", re.IGNORECASE)


@pytest.fixture(scope="module")
def mistral(app):
    return StandInMistral(app)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("runs")


@pytest.fixture(scope="module")
def investigations(app, mistral, folder):
    server = start_stand_in(mistral)
    key = Secret(FAKE_KEY)
    url = f"http://127.0.0.1:{server.server_port}/v1"

    def build(access: ChipAccess = ChipAccess.OPEN) -> InvestigationService:
        return InvestigationService(
            shelf=app.shelf,
            workshop=app.workshop,
            model=MistralModel(key, url, model="mistral-5-nano", temperature=1.0, reasoning="low", label="stand-in"),
            engine=LangGraphEngine(),
            tracer=tracer,
            prompts=app.prompts,
            options=DetectiveOptions(access=access),
        )

    tracer = OpenTelemetryTracer("tests", folder / "traces", "http://127.0.0.1:9", LangfuseSettings(), [key])
    yield build
    server.shutdown()


def test_every_featured_case_is_solved_and_repaired(investigations, mistral, folder):
    reports = JsonLinesReports(folder / "reports.jsonl")
    evaluation = Evaluation(investigations(), reports, Price(), workers=4)
    failures = []

    def listen(number, result):
        if isinstance(result, Exception) or not result.solved:
            failures.append((number, result))

    evaluation.resume(range(1, 51), "stand-in", "tests", {7: "a note from the engineer"}, listen)
    assert not failures
    assert mistral.rate_limited > 0
    assert mistral.keys == {f"Bearer {FAKE_KEY}"}
    summary = evaluation.summarize()[0]
    assert (summary.cases, summary.right, summary.solved) == (50, 1.0, 1.0)


def test_a_closed_chip_is_named_but_not_patched(investigations, app):
    number = next(n for n in range(1, 51) if app.shelf.get(n).fault.id == "C1")
    report = investigations(ChipAccess.BLACKBOX).investigate(number, "tests")
    assert report.right
    assert report.patch is None
    assert "closed chip" in report.proof


def test_the_model_never_receives_a_hint(mistral):
    assert mistral.bodies
    assert not [body for body in mistral.bodies if HINTS.search(body)]


def test_the_engineer_note_reaches_the_model(mistral):
    assert any("a note from the engineer" in body for body in mistral.bodies)


def test_traces_are_complete_private_and_hold_no_key(folder):
    path = next((folder / "traces").glob("*.jsonl"))
    text = path.read_text()
    spans = [json.loads(line) for line in text.splitlines()]
    assert FAKE_KEY not in text
    assert path.stat().st_mode & 0o077 == 0
    assert {"AGENT", "LLM", "TOOL"} <= {span["attributes"].get("openinference.span.kind") for span in spans}
    assert sum(span["name"].startswith("case ") for span in spans) >= 50
