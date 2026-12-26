import re
from collections.abc import Mapping, Sequence
from typing import Any

from whodunit.adapters.inbound.french import to_french
from whodunit.domain.board import LAYER_FILES
from whodunit.domain.investigation import CaseReport

OBJECTION = "A colleague objects: "
CHECK = " Suggested check: "
FOLLOW_UP = "\nInvestigate further"
DISCARDED = " This patch was discarded"
LONGEST_TEXT = 900
LONGEST_THOUGHT = 500
LONGEST_RESULT = 400

Step = dict[str, Any]


def present_steps(story: Sequence[Mapping[str, Any]]) -> list[Step]:
    steps: list[Step] = []
    for entry in story:
        if "say" in entry:
            if entry["who"] == "skeptic":
                steps.append(_present_objection(entry["say"]))
            continue
        if entry.get("got") is None:
            break
        step = _present_call(entry["call"], entry["args"], entry["got"])
        if step and step["k"] == "read" and steps and steps[-1]["k"] == "read":
            steps[-1]["t"] += step["t"]
        elif step:
            steps.append(step)
    return steps


def present_result(report: CaseReport) -> Step:
    return {
        "layer": report.truth,
        "said": report.said,
        "sure": report.confidence,
        "right": report.right,
        "fixed": report.repaired,
        "sec": round(report.seconds),
    }


def _present_objection(text: str) -> Step:
    shown = text.removeprefix(OBJECTION).split(FOLLOW_UP)[0].replace(CHECK, "\n")
    return {"k": "object", "w": shown[:LONGEST_TEXT]}


def _present_call(name: str, arguments: Mapping[str, Any], got: str) -> Step | None:
    thought = str(arguments.get("thought", ""))[:LONGEST_THOUGHT]
    if name == "read_file":
        return None if got.startswith("No such file") else {"k": "read", "w": thought, "t": [arguments.get("name")]}
    if name == "run_experiment":
        return None if got.startswith("Unknown") else _present_experiment(thought, arguments.get("name"), got)
    if name == "run_test":
        return _present_test(thought, arguments, got)
    if name == "accuse":
        return _present_accusation(arguments)
    if name == "propose_patch":
        return _present_patch(thought, arguments, got)
    return None


def _present_experiment(thought: str, name: Any, got: str) -> Step:
    failed_elsewhere = name == "other_data" and not got.startswith("0 of")
    message = to_french(got[:LONGEST_RESULT])
    return {"k": "exp", "w": thought, "e": name, "t": message, "bad": got.startswith("Problem") or failed_elsewhere}


def _present_test(thought: str, arguments: Mapping[str, Any], got: str) -> Step:
    settings = {k: v for k, v in arguments.items() if k != "thought" and v is not None}
    if not settings.get("slow_firmware", True):
        del settings["slow_firmware"]
    counts = re.search(r"(\d+) of (\d+) bytes", got)
    return {
        "k": "test",
        "w": thought,
        "a": settings,
        "t": to_french(got.split(" Expected starts", maxsplit=1)[0][:LONGEST_RESULT]),
        "bad": "The test passes" not in got,
        "n": [int(counts[1]), int(counts[2])] if counts else None,
    }


def _present_accusation(arguments: Mapping[str, Any]) -> Step | None:
    if arguments.get("layer") not in [layer.value for layer in LAYER_FILES]:
        return None
    return {
        "k": "accuse",
        "w": str(arguments.get("reason", ""))[:LONGEST_TEXT],
        "l": arguments["layer"],
        "c": arguments.get("confidence"),
    }


def _present_patch(thought: str, arguments: Mapping[str, Any], got: str) -> Step:
    return {
        "k": "patch",
        "w": thought,
        "f": arguments.get("file"),
        "old": str(arguments.get("old_text", ""))[:LONGEST_TEXT],
        "new": str(arguments.get("new_text", ""))[:LONGEST_TEXT],
        "t": to_french(got.split(DISCARDED, maxsplit=1)[0])[:LONGEST_RESULT],
        "ok": "Failing test: passes" in got and "discarded" not in got,
    }
