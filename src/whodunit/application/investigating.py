import time
from collections.abc import Mapping
from random import Random
from typing import Any

from whodunit.application.detective import Assignment, Detective, DetectiveOptions
from whodunit.application.workbench import Workshop
from whodunit.domain.board import LAYER_FILES
from whodunit.domain.errors import CaseNotFound
from whodunit.domain.investigation import CaseReport, Prompts, RecordedCase
from whodunit.ports.inbound import ProgressListener
from whodunit.ports.outbound import CaseRepository, LanguageModel, Message, PromptRepository, Tracer, WorkflowEngine

FIRST_POOL_NUMBER = 101
POOL_ORDER = 11
LONGEST_SPEECH = 700
LONGEST_FILE_PREVIEW = 200


class CaseShelf:
    def __init__(self, cases: CaseRepository) -> None:
        self.featured = list(cases.featured())
        self.pool = list(cases.all())
        Random(POOL_ORDER).shuffle(self.pool)

    def get(self, number: int) -> RecordedCase:
        shelf, position = (self.pool, number - FIRST_POOL_NUMBER) if number > 100 else (self.featured, number - 1)
        if not 0 <= position < len(shelf):
            raise CaseNotFound(f"there is no case {number}")
        return shelf[position]


class InvestigationService:
    def __init__(
        self,
        *,
        shelf: CaseShelf,
        workshop: Workshop,
        model: LanguageModel,
        engine: WorkflowEngine,
        tracer: Tracer,
        prompts: PromptRepository,
        options: DetectiveOptions,
    ) -> None:
        self._shelf = shelf
        self._workshop = workshop
        self._model = model
        self._engine = engine
        self._tracer = tracer
        self._prompts = prompts
        self._options = options

    def investigate(
        self,
        number: int,
        session: str,
        *,
        on_progress: ProgressListener | None = None,
        prompts: Prompts | None = None,
        version: str = "",
        engineer_note: str = "",
    ) -> CaseReport:
        case, started = self._shelf.get(number), time.monotonic()
        bench = self._workshop.workbench(case.fault, case.scenario)
        assignment = Assignment(number, case, bench, prompts or self._prompts.recommended(), engineer_note)
        detective = Detective(assignment, self._model, self._tracer, self._options)

        def listen(state: Mapping[str, Any]) -> None:
            if on_progress:
                on_progress(tell_story(state))

        metadata = {"case": number, "model": self._model.name, "prompts": version, "view": self._options.access.value}
        with (
            self._tracer.session(session, metadata),
            self._tracer.span(f"case {number}", "AGENT", f"case {number}") as span,
        ):
            state = self._engine.run(detective.workflow(), {"steps": 0}, listen)
            seconds = round(time.monotonic() - started, 1)
            report = self._grade(state, case, number, session, seconds)
            span.finish(
                {"said": report.said, "reason": report.reason, "proof": report.proof},
                right=report.right,
                repaired=report.repaired,
                cycles=report.cycles,
                steps=report.steps,
            )
            span_id = span.id
        self._tracer.score(
            span_id,
            {
                "right_layer": (float(report.right), "right" if report.right else "wrong"),
                "repaired": (float(report.solved), "yes" if report.solved else "no"),
                "confidence_error": ((report.confidence - report.right) ** 2, None),
            },
        )
        return report

    def _grade(
        self, state: Mapping[str, Any], case: RecordedCase, number: int, session: str, seconds: float
    ) -> CaseReport:
        verdict, proof = state["verdict"], state["proof"]
        messages = [*state["investigation"], *state["repair_chat"]]
        return CaseReport(
            session=session,
            view=self._options.access.value,
            model=self._model.name,
            case=number,
            said=verdict.layer.value,
            confidence=verdict.confidence,
            right=verdict.layer is case.layer,
            truth=case.layer.value,
            fault=case.fault.id,
            reason=verdict.reason,
            steps=state["steps"],
            cycles=state["cycles"],
            sent_back=state["objections"],
            repaired=proof.fixed,
            patch=proof.patch,
            proof=proof.note,
            evidence=state["evidence"],
            story=tell_story(state),
            review=state.get("review"),
            seconds=seconds,
            tokens_in=sum(message.tokens_in for message in messages),
            tokens_out=sum(message.tokens_out for message in messages),
        )


def tell_story(state: Mapping[str, Any]) -> list[dict[str, Any]]:
    investigation = _tell_chat(state.get("investigation", []), "investigator", "skeptic")
    return investigation + _tell_chat(state.get("repair_chat", []), "repairer", "workshop")


def _tell_chat(chat: list[Message], agent: str, colleague: str) -> list[dict[str, Any]]:
    story: list[dict[str, Any]] = []
    pending: dict[str, dict[str, Any]] = {}
    for message in chat[2:]:
        if message.role == "assistant":
            if message.text.strip():
                story.append({"who": agent, "say": message.text.strip()[:LONGEST_SPEECH]})
            for call in message.calls:
                pending[call.id] = {"who": agent, "call": call.name, "args": dict(call.arguments)}
                story.append(pending[call.id])
        elif message.role == "tool":
            entry = pending.get(message.answers)
            if entry:
                limit = LONGEST_FILE_PREVIEW if entry["call"] == "read_file" else LONGEST_SPEECH
                entry["got"] = message.text[:limit]
        else:
            story.append({"who": colleague, "say": message.text[:LONGEST_SPEECH]})
    return story


def tuning_sets(shelf: CaseShelf) -> dict[str, list[int]]:
    random = Random(5)
    chosen: dict[str, list[int]] = {"practice": [], "gate": [], "sealed": []}
    for layer in LAYER_FILES:
        faults = sorted({case.fault.id for case in shelf.pool if case.layer is layer})
        random.shuffle(faults)
        for name, part, cases_per_fault in (
            ("practice", faults[:5], 1),
            ("gate", faults[5:8], 2),
            ("sealed", faults[8:], 2),
        ):
            for fault in part:
                numbers = [FIRST_POOL_NUMBER + i for i, case in enumerate(shelf.pool) if case.fault.id == fault]
                chosen[name] += numbers[:cases_per_fault]
    return {name: sorted(numbers) for name, numbers in chosen.items()}
