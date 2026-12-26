import json
from pathlib import Path
from typing import Any

from whodunit.adapters.outbound.sandbox import GIGABYTE, Limits, Sandbox
from whodunit.domain.board import (
    EXPECTED_BUFFER,
    MAILBOX,
    MAILBOX_DESTINATION,
    MAX_CYCLES,
    PROBE_RESULTS,
    TEST_INFO,
    WARMUP_SOURCE,
    Peripheral,
)
from whodunit.domain.errors import SimulationFailed
from whodunit.domain.observation import MemoryWrite, Recording, RegisterAccess
from whodunit.domain.signals import word_at
from whodunit.ports.outbound import SimulationRequest

LIMITS = Limits(seconds=60, memory=GIGABYTE)
WARMUP_BYTES = 64
WARMUP_SEED = 0x5A5A
GUARD_BYTES = 4
UNTOUCHED = 0xEE
PROBE_WORDS = 3


class VerilatorSimulator:
    def __init__(self, sandbox: Sandbox) -> None:
        self._sandbox = sandbox

    def simulate(self, request: SimulationRequest) -> Recording:
        command: list[str | Path] = [
            request.chip.executable,
            request.firmware.path,
            str(request.chip.switch),
            str(MAX_CYCLES),
            str(request.scenario.flash_seed),
            *_preparations(request),
        ]
        finished = self._sandbox.run(command, LIMITS)
        if not finished.succeeded:
            raise SimulationFailed(f"the simulator stopped with code {finished.exit_code}")
        return _parse(json.loads(finished.output))


def _mailbox(request: SimulationRequest) -> list[int]:
    scenario = request.scenario
    return [
        int(request.probe_datasheet),
        int(scenario.peripheral),
        scenario.source,
        scenario.destination,
        scenario.length,
        scenario.seed,
        int(scenario.interrupt),
        int(scenario.two_copies),
        scenario.clocks_per_bit,
        int(scenario.parity),
        scenario.clock_divider,
        scenario.flash_address,
        int(request.slow_firmware),
        int(request.feed_checker),
    ]


def _preparations(request: SimulationRequest) -> list[str]:
    scenario = request.scenario
    instructions = [f"{MAILBOX + 4 * i:x}={value:x}" for i, value in enumerate(_mailbox(request))]
    instructions += [
        f"nz:{WARMUP_SOURCE:x}:{WARMUP_BYTES}:{scenario.seed ^ WARMUP_SEED}",
        f"fill:{scenario.destination - GUARD_BYTES:x}:{scenario.length + 3 * GUARD_BYTES}:{UNTOUCHED:x}",
    ]
    if scenario.peripheral is Peripheral.SPI:
        flash = f"{scenario.length}:{scenario.flash_address:x}"
        instructions += [f"flash:{scenario.source:x}:{flash}", f"flash:{EXPECTED_BUFFER:x}:{flash}"]
    else:
        instructions.append(f"pat:{scenario.source:x}:{scenario.length}:{scenario.seed}")
    if request.expected_first_bytes is not None:
        first_word = int.from_bytes(request.expected_first_bytes, "little")
        instructions.append(f"{EXPECTED_BUFFER:x}={first_word:x}")
    if request.corrupted_address is not None:
        instructions.append(f"flip:{request.corrupted_address:x}")
    return [
        *instructions,
        f"dump:{scenario.destination:x}:{scenario.length}",
        f"dump:{TEST_INFO:x}:4",
        f"dump:{PROBE_RESULTS:x}:{4 * PROBE_WORDS}",
        f"dump:{MAILBOX_DESTINATION:x}:4",
    ]


def _parse(document: dict[str, Any]) -> Recording:
    destination, info, probe_results, final_destination = document["memory"]
    return Recording(
        exit_code=document["exit_code"],
        cycles=document["cycles"],
        frames=document["frames"],
        pushes=document["pushes"],
        jobs=document["jobs"],
        samples=document["samples"],
        transfers=document["transfers"],
        accesses=tuple(
            RegisterAccess(cycle, kind == "W", address, value)
            for cycle, kind, address, value, _, _ in document["accesses"]
        ),
        dma_writes=tuple(MemoryWrite(*write) for write in document["dma_writes"]),
        serial_edges=tuple((cycle, level) for cycle, level in document["serial_edges"]),
        clock_edges=tuple((cycle, level) for cycle, level in document["clock_edges"]),
        flash_commands=tuple(tuple(command) for command in document["flash_commands"]),
        destination=tuple(destination),
        test_index=word_at(info),
        probe_results=tuple(probe_results),
        final_destination=word_at(final_destination),
    )
