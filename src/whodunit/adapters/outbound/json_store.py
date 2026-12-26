import json
import os
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import asdict, fields
from pathlib import Path
from threading import Lock
from typing import Any

from whodunit.domain.board import CHIP_FILES, Layer, Parity, Peripheral
from whodunit.domain.casefiles import CleanSources
from whodunit.domain.errors import CatalogueError
from whodunit.domain.experiments import Experiment, Finding
from whodunit.domain.faults import Fault, Mutation, SetupFault
from whodunit.domain.investigation import CaseReport, Prompts, RecordedCase
from whodunit.domain.judgement import Outcome
from whodunit.domain.scenario import Scenario

FIRMWARE_FILES = ("driver.c", "test.c", "board.h")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_private_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, draft = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}-")
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(text)
    Path(draft).replace(path)


def append_private_line(path: Path, line: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(descriptor, "a", encoding="utf-8") as file:
        file.write(line + "\n")


class SourceFolder:
    def __init__(self, hardware: Path) -> None:
        self._hardware = hardware

    def clean_sources(self) -> CleanSources:
        rtl, firmware = self._hardware / "rtl", self._hardware / "firmware"
        return CleanSources(
            chip={name: (rtl / name).read_text() for name in CHIP_FILES},
            system=(rtl / "soc.sv").read_text(),
            firmware={name: (firmware / name).read_text() for name in FIRMWARE_FILES},
            datasheet=read_json(firmware / "datasheet.json"),
        )


class JsonFaultCatalogue:
    def __init__(self, path: Path) -> None:
        self._faults = {entry["id"]: _parse_fault(entry) for entry in read_json(path)}

    def all(self) -> Sequence[Fault]:
        return list(self._faults.values())

    def get(self, fault_id: str) -> Fault:
        if fault_id not in self._faults:
            raise CatalogueError(f"there is no fault {fault_id}")
        return self._faults[fault_id]


def _parse_fault(entry: Mapping[str, Any]) -> Fault:
    return Fault(
        id=entry["id"],
        layer=Layer(entry["layer"]),
        peripheral=Peripheral[entry["peripheral"].upper()],
        title=entry["title"],
        effect=entry["effect"],
        symptom=entry["symptom"],
        mutations=tuple(Mutation(**mutation) for mutation in entry.get("mutations", [])),
        datasheet=entry.get("datasheet", {}),
        test_setup=SetupFault(**entry.get("test_setup", {})),
        flash_address_offset=entry.get("flash_address_offset", 0),
    )


class JsonCaseRepository:
    def __init__(self, cases: Path, featured: Path, faults: JsonFaultCatalogue) -> None:
        self._path = cases
        self._featured = featured
        self._faults = faults

    def all(self) -> Sequence[RecordedCase]:
        return [self._parse(entry) for entry in read_json(self._path)]

    def featured(self) -> Sequence[RecordedCase]:
        by_id = {case.id: case for case in self.all()}
        return [by_id[case_id] for case_id in read_json(self._featured)]

    def replace(self, cases: Sequence[RecordedCase]) -> None:
        lines = [json.dumps(_case_document(case), separators=(",", ":")) for case in cases]
        write_private_text(self._path, "[\n" + ",\n".join(lines) + "\n]\n")

    def _parse(self, entry: Mapping[str, Any]) -> RecordedCase:
        scenario = dict(entry["scenario"])
        scenario["peripheral"] = Peripheral[scenario["peripheral"].upper()]
        scenario["parity"] = Parity.from_label(scenario["parity"])
        return RecordedCase(
            id=entry["id"],
            fault=self._faults.get(entry["fault"]),
            scenario=Scenario(**scenario),
            outcome=Outcome(entry["outcome"]),
            index=entry["index"],
            position=entry["position"],
            cycles=entry["cycles"],
            arrival=entry["arrival"],
            findings={Experiment(name): Finding(*finding) for name, finding in entry["findings"].items()},
        )


def _case_document(case: RecordedCase) -> dict[str, Any]:
    scenario = asdict(case.scenario)
    scenario["peripheral"] = case.scenario.peripheral.block
    scenario["parity"] = case.scenario.parity.label
    return {
        "id": case.id,
        "fault": case.fault.id,
        "scenario": scenario,
        "outcome": case.outcome.value,
        "index": case.index,
        "position": case.position,
        "cycles": case.cycles,
        "arrival": case.arrival,
        "findings": {name.value: [f.level, f.cycles, f.message] for name, f in case.findings.items()},
    }


class JsonLinesReports:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = Lock()

    def add(self, report: CaseReport) -> None:
        with self._lock:
            append_private_line(self._path, report_line(report))

    def all(self) -> list[CaseReport]:
        if not self._path.exists():
            return []
        return [parse_report(json.loads(line)) for line in self._path.read_text(encoding="utf-8").splitlines() if line]


def report_line(report: CaseReport) -> str:
    document = asdict(report)
    extra = document.pop("extra")
    return json.dumps({**document, **extra}, ensure_ascii=False)


def parse_report(document: Mapping[str, Any]) -> CaseReport:
    names = {item.name for item in fields(CaseReport)} - {"extra"}
    known = {key: value for key, value in document.items() if key in names}
    extra = {key: value for key, value in document.items() if key not in names}
    return CaseReport(**known, extra=extra)


class JsonPrompts:
    def __init__(self, original: Path, tuning: "JsonTuning") -> None:
        self._original = original
        self._tuning = tuning

    def original(self) -> Prompts:
        return read_json(self._original)

    def recommended(self) -> Prompts:
        state, final = self._tuning.load_state(), self._tuning.load_final()
        if not state or (final and final["best"]["points"] < final["base"]["points"]):
            return self.original()
        return state["prompts"]


class JsonTuning:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def load_state(self) -> dict[str, Any] | None:
        return self._load("best.json")

    def save_state(self, state: Mapping[str, Any]) -> None:
        self._save("best.json", state)

    def load_final(self) -> dict[str, Any] | None:
        return self._load("final.json")

    def save_final(self, result: Mapping[str, Any], reports: Mapping[str, Sequence[CaseReport]]) -> None:
        lines = [
            json.dumps({**json.loads(report_line(report)), "prompts": prompts}, ensure_ascii=False)
            for prompts, group in reports.items()
            for report in group
        ]
        write_private_text(self._folder / "final_runs.jsonl", "\n".join(lines) + "\n")
        self._save("final.json", result)

    def _load(self, name: str) -> dict[str, Any] | None:
        path = self._folder / name
        return read_json(path) if path.exists() else None

    def _save(self, name: str, document: Mapping[str, Any]) -> None:
        write_private_text(self._folder / name, json.dumps(document, indent=1, ensure_ascii=False) + "\n")
