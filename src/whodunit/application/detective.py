from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, TypedDict

from whodunit.application import briefing, toolbox
from whodunit.application.live_test import run_live_test
from whodunit.application.workbench import Workbench
from whodunit.domain.board import Layer
from whodunit.domain.errors import PatchRejected
from whodunit.domain.experiments import Experiment
from whodunit.domain.investigation import ChipAccess, Prompts, Proof, RecordedCase, Role, Verdict
from whodunit.domain.patching import PatchProposal
from whodunit.ports.outbound import LanguageModel, Message, ToolCall, Tracer, Workflow

ACCUSATION_FILED = "Accusation filed."
UNKNOWN_LAYER = "layer must be chip, firmware, datasheet or test"
PATCH_DISCARDED = (
    " This patch was discarded: every file is back to the original text shown above, "
    "so write the next patch against that text."
)
CLOSED_CHIP = "A closed chip cannot be patched. The finding goes to the chip maker."
MAX_OBJECTIONS = 1
MAX_SILENCES = 2
LONGEST_REASON = 800
LONGEST_REVIEW = 600
LONGEST_RECORDED_PATCH = 1200


class DetectiveState(TypedDict, total=False):
    investigation: list[Message]
    repair_chat: list[Message]
    steps: int
    cycles: int
    evidence: list[str]
    verdict: Verdict
    objections: int
    review: dict[str, str]
    repairs: int
    proof: Proof
    silences: int


@dataclass(frozen=True)
class DetectiveOptions:
    access: ChipAccess = ChipAccess.OPEN
    max_steps: int = 14
    max_repairs: int = 3
    language: str = ""


@dataclass(frozen=True)
class Assignment:
    number: int
    case: RecordedCase
    bench: Workbench
    prompts: Prompts
    engineer_note: str = ""


@dataclass(frozen=True)
class ToolResult:
    answer: str
    cycles: int = 0
    evidence: str | None = None


def system(text: str) -> Message:
    return Message("system", text)


def user(text: str) -> Message:
    return Message("user", text)


def answer_to(call: ToolCall, text: str) -> Message:
    return Message("tool", text, answers=call.id)


class Detective:
    def __init__(self, assignment: Assignment, model: LanguageModel, tracer: Tracer, options: DetectiveOptions) -> None:
        self._assignment = assignment
        self._bench = assignment.bench
        self._model = model
        self._tracer = tracer
        self._options = options
        self._prompts = briefing.with_language(assignment.prompts, options.language)
        self._folder = briefing.CaseFolder(
            self._bench.files, self._bench.board_header, self._bench.register_header, options.access
        )

    def workflow(self) -> Workflow:
        return Workflow(
            state_type=DetectiveState,
            start="brief",
            nodes={
                "brief": self._brief,
                "investigator": self._investigate,
                "tools": self._use_tools,
                "nudge": self._nudge,
                "skeptic": self._review,
                "repairer": self._propose_repair,
                "workshop": self._test_repair,
                "report": self._report,
            },
            steps={"brief": "investigator", "nudge": "investigator", "repairer": "workshop"},
            choices={
                "investigator": (self._after_investigator, ("tools", "nudge")),
                "tools": (self._after_tools, ("skeptic", "investigator")),
                "skeptic": (self._after_skeptic, ("investigator", "repairer", "report")),
                "workshop": (self._after_workshop, ("report", "repairer")),
            },
            last="report",
        )

    def _brief(self, state: Mapping[str, Any]) -> dict[str, Any]:
        instructions = (
            self._prompts[Role.INVESTIGATOR]
            .replace("{block}", self._bench.peripheral.block)
            .replace("{steps}", str(self._options.max_steps))
        )
        assignment = self._assignment
        case = briefing.describe_case(assignment.number, assignment.case, self._folder.names, assignment.engineer_note)
        return {
            "investigation": [system(instructions), user(case)],
            "repair_chat": [],
            "steps": 0,
            "cycles": 0,
            "evidence": [],
            "objections": 0,
            "repairs": 0,
            "silences": 0,
        }

    def _investigate(self, state: Mapping[str, Any]) -> dict[str, Any]:
        must_conclude = state["steps"] >= self._options.max_steps or state["silences"] >= MAX_SILENCES
        tools = [toolbox.READ_FILE, toolbox.RUN_EXPERIMENT, toolbox.RUN_TEST, toolbox.ACCUSE]
        reply = self._model.reply(state["investigation"], [toolbox.ACCUSE] if must_conclude else tools)
        return {"investigation": [*state["investigation"], reply]}

    def _after_investigator(self, state: Mapping[str, Any]) -> str:
        return "tools" if state["investigation"][-1].calls else "nudge"

    def _nudge(self, state: Mapping[str, Any]) -> dict[str, Any]:
        reminder = user("Please act by calling one of the tools.")
        return {
            "investigation": [*state["investigation"], reminder],
            "silences": state["silences"] + 1,
            "steps": state["steps"] + 1,
        }

    def _use_tools(self, state: Mapping[str, Any]) -> dict[str, Any]:
        answers, results, verdict = [], [], None
        calls = state["investigation"][-1].calls
        for call in calls:
            if call.name == toolbox.ACCUSE.name:
                accusation = _parse_verdict(call.arguments)
                verdict = verdict or accusation
                answers.append(answer_to(call, ACCUSATION_FILED if accusation else UNKNOWN_LAYER))
            else:
                result = self._traced_tool(call)
                results.append(result)
                answers.append(answer_to(call, result.answer))
        update: dict[str, Any] = {
            "investigation": [*state["investigation"], *answers],
            "steps": state["steps"] + len(calls),
            "cycles": state["cycles"] + sum(result.cycles for result in results),
            "evidence": [*state["evidence"], *(result.evidence for result in results if result.evidence)],
            "silences": 0,
        }
        return update | ({"verdict": verdict} if verdict else {})

    def _after_tools(self, state: Mapping[str, Any]) -> str:
        for message in reversed(state["investigation"]):
            if message.role != "tool":
                return "investigator"
            if message.text == ACCUSATION_FILED:
                return "skeptic"
        return "investigator"

    def _traced_tool(self, call: ToolCall) -> ToolResult:
        name = call.name
        if name == toolbox.RUN_EXPERIMENT.name:
            name = f"simulator {call.arguments.get('name', '')}".strip()
        with self._tracer.span(name, "TOOL", dict(call.arguments)) as span:
            try:
                result = self._use_tool(call.name, call.arguments)
            except (PatchRejected, ValueError, TypeError) as error:
                result = ToolResult(f"Error: {error}")
            span.finish(result.answer, cycles=result.cycles)
        return result

    def _use_tool(self, name: str, arguments: Mapping[str, Any]) -> ToolResult:
        if name == toolbox.READ_FILE.name:
            text = self._folder.read(str(arguments.get("name", "")))
            return ToolResult(f"No such file. Files: {self._folder.names}" if text is None else text)
        if name == toolbox.RUN_EXPERIMENT.name:
            return self._recorded_experiment(arguments.get("name"))
        if name == toolbox.RUN_TEST.name:
            return ToolResult(*run_live_test(self._bench, arguments))
        return ToolResult("Unknown tool.")

    def _recorded_experiment(self, name: Any) -> ToolResult:
        choices = [experiment.value for experiment in Experiment]
        if name not in choices:
            return ToolResult(f"Unknown experiment. Choose from {choices}")
        experiment = Experiment(name)
        finding = self._assignment.case.findings[experiment]
        answer = finding.describe(experiment)
        return ToolResult(answer, finding.cycles, f"{experiment}: {answer}")

    def _review(self, state: Mapping[str, Any]) -> dict[str, Any]:
        verdict = state["verdict"]
        request = briefing.request_review(
            state["investigation"][1].text, state["evidence"], verdict, self._folder.show(verdict.layer)
        )
        reply = self._model.reply(
            [system(self._prompts[Role.SKEPTIC]), user(request)], [toolbox.APPROVE, toolbox.SEND_BACK]
        )
        decision = reply.calls[0] if reply.calls else ToolCall("", toolbox.APPROVE.name, {})
        arguments = {key: str(value)[:LONGEST_REVIEW] for key, value in decision.arguments.items()}
        update: dict[str, Any] = {"review": {**arguments, "decision": decision.name}}
        may_send_back = state["objections"] < MAX_OBJECTIONS and state["steps"] < self._options.max_steps
        if decision.name == toolbox.SEND_BACK.name and may_send_back:
            objection = briefing.relay_objection(
                decision.arguments.get("objection", ""), decision.arguments.get("check", "")
            )
            update["objections"] = state["objections"] + 1
            update["investigation"] = [*state["investigation"], user(objection)]
        return update

    def _after_skeptic(self, state: Mapping[str, Any]) -> str:
        if state["investigation"][-1].role == "user":
            return "investigator"
        closed_chip = state["verdict"].layer is Layer.CHIP and self._options.access is ChipAccess.BLACKBOX
        return "report" if closed_chip else "repairer"

    def _propose_repair(self, state: Mapping[str, Any]) -> dict[str, Any]:
        chat = state["repair_chat"] or self._open_repair(state)
        return {"repair_chat": [*chat, self._model.reply(chat, [toolbox.PROPOSE_PATCH])]}

    def _open_repair(self, state: Mapping[str, Any]) -> list[Message]:
        verdict = state["verdict"]
        request = briefing.request_repair(
            state["investigation"][1].text,
            state["evidence"],
            verdict,
            self._folder.show(verdict.layer),
            self._folder.register_header,
        )
        return [system(self._prompts[Role.REPAIRER]), user(request)]

    def _test_repair(self, state: Mapping[str, Any]) -> dict[str, Any]:
        calls = state["repair_chat"][-1].calls
        proof, cycles = Proof(False, "no patch was proposed"), 0
        answers = [user("Please call propose_patch.")]
        if calls:
            proof, cycles = self._try_patch(state["verdict"].layer, calls[0])
            extra = [answer_to(call, "Only one patch at a time.") for call in calls[1:]]
            answers = [answer_to(calls[0], proof.note), *extra]
        return {
            "repair_chat": [*state["repair_chat"], *answers],
            "repairs": state["repairs"] + 1,
            "proof": proof,
            "cycles": state["cycles"] + cycles,
        }

    def _try_patch(self, accused: Layer, call: ToolCall) -> tuple[Proof, int]:
        fields = {key: str(call.arguments.get(key, "")) for key in ("file", "old_text", "new_text")}
        accepted, cycles = False, 0
        with self._tracer.span("compile and test patch", "TOOL", dict(call.arguments)) as span:
            try:
                if fields["file"] not in self._folder.files_of(accused):
                    allowed = self._folder.files_of(accused)
                    raise PatchRejected(f"only the accused layer may be changed: {allowed}")
                result = self._bench.try_patch(PatchProposal(**fields))
                accepted, cycles, note = result.accepted, result.cycles, result.describe()
            except PatchRejected as error:
                note = f"Error: {error}"
            if not accepted:
                note += PATCH_DISCARDED
            span.finish(note, cycles=cycles)
        recorded = {key: value[:LONGEST_RECORDED_PATCH] for key, value in fields.items()}
        return Proof(accepted, note, recorded), cycles

    def _after_workshop(self, state: Mapping[str, Any]) -> str:
        finished = state["proof"].fixed or state["repairs"] >= self._options.max_repairs
        return "report" if finished else "repairer"

    def _report(self, state: Mapping[str, Any]) -> dict[str, Any]:
        return {} if state.get("proof") else {"proof": Proof(False, CLOSED_CHIP)}


def _parse_verdict(arguments: Mapping[str, Any]) -> Verdict | None:
    if arguments.get("layer") not in [layer.value for layer in Layer]:
        return None
    try:
        confidence = min(1.0, max(0.0, float(arguments.get("confidence", 0.5))))
    except (TypeError, ValueError):
        confidence = 0.5
    return Verdict(Layer(arguments["layer"]), confidence, str(arguments.get("reason", ""))[:LONGEST_REASON])
