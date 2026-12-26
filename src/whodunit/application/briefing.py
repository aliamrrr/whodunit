from collections.abc import Mapping, Sequence

from whodunit.domain.board import LAYER_FILES, Layer, Peripheral
from whodunit.domain.investigation import ChipAccess, RecordedCase, Verdict
from whodunit.domain.judgement import Outcome
from whodunit.domain.scenario import Scenario

BOARD_HEADER = "board.h"
REGISTER_HEADER = "regs_gen.h"
PERIPHERAL_NAMES = {
    Peripheral.DMA: "DMA memory copy",
    Peripheral.UART: "UART message",
    Peripheral.SPI: "SPI flash read",
}


class CaseFolder:
    def __init__(self, files: Mapping[str, str], board_header: str, register_header: str, access: ChipAccess) -> None:
        hidden = access is ChipAccess.BLACKBOX
        self._patchable = {name: text for name, text in files.items() if not (hidden and name.endswith(".sv"))}
        self._read_only = {BOARD_HEADER: board_header, REGISTER_HEADER: register_header}

    @property
    def names(self) -> list[str]:
        ordered = [name for names in LAYER_FILES.values() for name in names if name in self._patchable]
        return [*ordered, *self._read_only]

    @property
    def register_header(self) -> str:
        return self._read_only[REGISTER_HEADER]

    def read(self, name: str) -> str | None:
        return self._patchable.get(name, self._read_only.get(name))

    def files_of(self, layer: Layer) -> list[str]:
        return [name for name in LAYER_FILES[layer] if name in self._patchable]

    def show(self, layer: Layer) -> str:
        texts = [f"--- {name}\n{self._patchable[name]}" for name in self.files_of(layer)]
        return "\n\n".join(texts) or "(its source code is not available)"


def describe_case(number: int, case: RecordedCase, files: Sequence[str], engineer_note: str) -> str:
    lines = [
        f"Case {number}. Peripheral under test: {PERIPHERAL_NAMES[case.scenario.peripheral]}.",
        f"Inputs: {_describe_inputs(case.scenario)}.",
        f"Symptom: {_describe_symptom(case)}.",
        f"Files: {', '.join(files)}.",
    ]
    if engineer_note:
        lines.append(f"The engineer wrote: {engineer_note}")
    return "\n".join(lines)


def _describe_inputs(scenario: Scenario) -> str:
    if scenario.peripheral is Peripheral.DMA:
        mode = "interrupt" if scenario.interrupt else "polling"
        copies = "second of two copies" if scenario.two_copies else "single copy"
        return (
            f"length {scenario.length}, source offset {scenario.source_offset}, "
            f"destination offset {scenario.destination_offset}, {mode} mode, {copies}"
        )
    if scenario.peripheral is Peripheral.UART:
        return f"length {scenario.length}, {scenario.clocks_per_bit} clocks per bit, parity {scenario.parity.label}"
    return (
        f"length {scenario.length}, clock divider {scenario.clock_divider}, flash address {scenario.flash_address:#x}"
    )


def _describe_symptom(case: RecordedCase) -> str:
    return {
        Outcome.MISMATCH: f"the test reports a mismatch at byte index {case.index}",
        Outcome.TIMEOUT: "the test gives up waiting",
        Outcome.HANG: "the program never finishes",
    }[case.outcome]


def list_evidence(evidence: Sequence[str]) -> str:
    return "\n".join(f"- {line}" for line in evidence)


def request_review(brief: str, evidence: Sequence[str], verdict: Verdict, code: str) -> str:
    collected = list_evidence(evidence) or "- none was collected, the files were only read"
    accusation = f"Accusation: the {verdict.layer} ({verdict.confidence:.0%} sure). {verdict.reason}"
    return f"{brief}\n\nEvidence:\n{collected}\n\n{accusation}\n\nThe accused layer:\n{code}"


def request_repair(brief: str, evidence: Sequence[str], verdict: Verdict, code: str, register_header: str) -> str:
    finding = f"Finding: the {verdict.layer} is at fault. {verdict.reason}"
    text = f"{brief}\n\n{finding}\n\nEvidence:\n{list_evidence(evidence)}\n\nFiles of the accused layer:\n{code}"
    if verdict.layer is Layer.FIRMWARE:
        text += "\n\nRegister names you may use, generated from the datasheet (read-only):\n" + register_header
    return text


def relay_objection(objection: str, check: str) -> str:
    return (
        f"A colleague objects: {objection} Suggested check: {check}\n"
        "Investigate further if needed, then call accuse again. Keep your verdict if the evidence still supports it."
    )


def with_language(prompts: Mapping[str, str], language: str) -> dict[str, str]:
    if not language:
        return dict(prompts)
    instruction = (
        f"\n\nLanguage: write every thought, reason, comment, objection and check in {language}, "
        "in plain short sentences that an engineer reads once. "
        "Keep file names, signal names, code and tool arguments unchanged."
    )
    return {role: prompt + instruction for role, prompt in prompts.items()}
