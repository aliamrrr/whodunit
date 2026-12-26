from types import MappingProxyType
from typing import Any

from whodunit.domain.board import Layer
from whodunit.domain.experiments import Experiment
from whodunit.ports.outbound import Tool

SUSPICION = "One or two short sentences for the person watching: what you suspect now and what this call will settle."
CORRECTION = "One or two short sentences for the person watching: what is wrong and how this change corrects it."
STRING = {"type": "string"}


def _thought(description: str) -> dict[str, Any]:
    return {"description": description, "type": "string"}


def _optional(kind: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [kind, {"type": "null"}], "default": None}


def _tool(name: str, description: str, required: list[str], /, **properties: dict[str, Any]) -> Tool:
    schema = {"properties": properties, "required": required, "type": "object"}
    return Tool(name, description, MappingProxyType(schema))


READ_FILE = _tool(
    "read_file",
    "Read one of the case files listed in the brief.",
    ["thought", "name"],
    thought=_thought(SUSPICION),
    name=STRING,
)
RUN_EXPERIMENT = _tool(
    "run_experiment",
    "Run a standard experiment. "
    "second_checker: an independent tool compares the final data with the truth. "
    "register_trace: compares every register access with the datasheet's procedure. "
    "datasheet_probe: micro-tests check the datasheet's basic claims on the chip without using the driver. "
    "simple_input: the easiest possible input. "
    "slow_motion: long pauses after each register write. "
    "signal_count: counts activity inside the chip. "
    "other_data: three other random inputs. "
    "feed_checker: hands the test a perfect answer without using the hardware.",
    ["thought", "name"],
    thought=_thought(SUSPICION),
    name={"enum": [experiment.value for experiment in Experiment], "type": "string"},
)
RUN_TEST = _tool(
    "run_test",
    "Run the acceptance test live on the simulated board with your own inputs. "
    "Anything left out keeps the failing case's value. "
    "DMA: length 1-300, offsets 0-3, interrupt, two_copies. "
    "UART: length 1-24, clocks_per_bit 8-60, parity. "
    "SPI: length 1-32, clock_divider 0-20, flash_address.",
    ["thought"],
    thought=_thought(SUSPICION),
    length=_optional({"type": "integer"}),
    source_offset=_optional({"type": "integer"}),
    destination_offset=_optional({"type": "integer"}),
    interrupt=_optional({"type": "boolean"}),
    two_copies=_optional({"type": "boolean"}),
    clocks_per_bit=_optional({"type": "integer"}),
    parity=_optional({"enum": ["none", "even", "odd"], "type": "string"}),
    clock_divider=_optional({"type": "integer"}),
    flash_address=_optional({"type": "integer"}),
    slow_firmware={"default": False, "type": "boolean"},
)
ACCUSE = _tool(
    "accuse",
    "Finish the investigation. "
    "layer: the one layer that contains the fault. "
    "confidence: probability from 0 to 1 that you are right. "
    "reason: the decisive evidence in two sentences.",
    ["layer", "confidence", "reason"],
    layer={"enum": [layer.value for layer in Layer], "type": "string"},
    confidence={"type": "number"},
    reason=STRING,
)
APPROVE = _tool("approve", "The evidence supports the accusation.", ["comment"], comment=STRING)
SEND_BACK = _tool(
    "send_back",
    "The evidence does not rule out another layer. "
    "objection: which layer and why. "
    "check: the one experiment or reading that would settle it.",
    ["objection", "check"],
    objection=STRING,
    check=STRING,
)
PROPOSE_PATCH = _tool(
    "propose_patch",
    "Replace old_text, which must occur exactly once in the original file, with new_text. "
    "Copy old_text exactly and keep it short, one line is usually enough. "
    "A patch that fails is discarded. The result is compiled and tested on the simulator.",
    ["thought", "file", "old_text", "new_text"],
    thought=_thought(CORRECTION),
    file=STRING,
    old_text=STRING,
    new_text=STRING,
)
REWRITE_PROMPT = _tool(
    "rewrite_prompt",
    "Submit the improved prompt. "
    "role: investigator, skeptic or repairer. "
    "new_prompt: the complete new text. "
    "why: the general lesson, in one sentence.",
    ["role", "new_prompt", "why"],
    role=STRING,
    new_prompt=STRING,
    why=STRING,
)
