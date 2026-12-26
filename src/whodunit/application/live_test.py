import json
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from whodunit.application.workbench import Workbench
from whodunit.domain.board import DESTINATION_BUFFER, SOURCE_BUFFER, Parity
from whodunit.domain.judgement import Outcome, Trial
from whodunit.domain.scenario import MAX_LENGTH, Scenario

SHOWN_BYTES = 16
LIMITS = {
    "source_offset": (0, 3),
    "destination_offset": (0, 3),
    "clocks_per_bit": (8, 60),
    "clock_divider": (0, 20),
    "flash_address": (0, 0xFFFFF0),
}
OUTCOMES = {
    Outcome.PASS: "The test passes.",
    Outcome.TIMEOUT: "The test gives up waiting.",
    Outcome.HANG: "The program never finishes.",
}


def run_live_test(bench: Workbench, arguments: Mapping[str, Any]) -> tuple[str, int, str]:
    scenario = _requested_scenario(bench.scenario, arguments)
    trial = bench.run(scenario, slow_firmware=bool(arguments.get("slow_firmware"))).trial
    answer = _describe(trial)
    settings = {key: value for key, value in arguments.items() if value is not None and key != "thought"}
    return answer, trial.cycles, f"run_test {json.dumps(settings)}: {answer}"


def _requested_scenario(case: Scenario, arguments: Mapping[str, Any]) -> Scenario:
    given = {key: value for key, value in arguments.items() if value is not None}
    limits = {**LIMITS, "length": (1, MAX_LENGTH[case.peripheral])}
    numbers = {key: _clamp(given[key], *limits[key]) for key in limits if key in given}
    changes: dict[str, Any] = {
        key: numbers[key] for key in ("length", "clocks_per_bit", "clock_divider", "flash_address") if key in numbers
    }
    if "source_offset" in numbers:
        changes["source"] = SOURCE_BUFFER + numbers["source_offset"]
    if "destination_offset" in numbers:
        changes["destination"] = DESTINATION_BUFFER + numbers["destination_offset"]
    for key in ("interrupt", "two_copies"):
        if key in given:
            changes[key] = bool(given[key])
    if given.get("parity") in ("none", "even", "odd"):
        changes["parity"] = Parity.from_label(given["parity"])
    return replace(case, **changes)


def _clamp(value: Any, lowest: int, highest: int) -> int:
    return max(lowest, min(highest, int(value)))


def _describe(trial: Trial) -> str:
    outcome = OUTCOMES.get(trial.outcome, f"The test fails at byte index {trial.index}.")
    return (
        f"{outcome} {trial.correct} of {trial.length} bytes really arrived correctly. "
        f"Expected starts {_hexadecimal(trial.expected)}. "
        f"Arrived {_hexadecimal(trial.arrived)} (-- means never written)."
    )


def _hexadecimal(values: tuple[int | None, ...]) -> str:
    return " ".join("--" if value is None else f"{value:02x}" for value in values[:SHOWN_BYTES])
