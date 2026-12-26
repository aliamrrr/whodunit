from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from whodunit.domain.board import Layer, Peripheral
from whodunit.domain.errors import CatalogueError


@dataclass(frozen=True)
class Mutation:
    file: str
    clean: str
    faulty: str
    switched: str = ""
    scaffold: bool = False

    def plant(self, source: str) -> str:
        return self._replace(source, self.faulty)

    def plant_behind_switch(self, source: str) -> str:
        return self._replace(source, self.switched)

    def _replace(self, source: str, new: str) -> str:
        if source.count(self.clean) != 1:
            raise CatalogueError(f"the clean text must occur exactly once in {self.file}: {self.clean!r}")
        return source.replace(self.clean, new)


@dataclass(frozen=True)
class SetupFault:
    parity_inverted: bool = False
    extra_clocks_per_bit: int = 0
    extra_bytes_hex: str = ""
    stale_first_bytes_hex: str = ""


@dataclass(frozen=True)
class Fault:
    id: str
    layer: Layer
    peripheral: Peripheral
    title: str = ""
    effect: str = ""
    symptom: str = ""
    mutations: tuple[Mutation, ...] = ()
    datasheet: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    test_setup: SetupFault = SetupFault()
    flash_address_offset: int = 0

    @property
    def switch(self) -> int:
        return int(self.id[1:]) if self.layer is Layer.CHIP else 0


def healthy_board(peripheral: Peripheral) -> Fault:
    return Fault("clean", Layer.TEST, peripheral)


def plant_chip_switches(sources: Mapping[str, str], faults: Sequence[Fault]) -> dict[str, str]:
    planted = {name: _expose_switch(name, text) for name, text in sources.items()}
    for fault in faults:
        if fault.layer is Layer.CHIP:
            for mutation in fault.mutations:
                planted[mutation.file] = mutation.plant_behind_switch(planted[mutation.file])
    return planted


def _expose_switch(name: str, source: str) -> str:
    port = "  input  logic        clk_i, rst_ni,\n"
    if source.count(port) != 1:
        raise CatalogueError(f"{name} has no clock port to put the fault switch next to")
    return source.replace(port, f"{port}  input  logic [7:0]  fault_i,\n").replace(
        "    .clk_i, .rst_ni,\n    .req_i", "    .clk_i, .rst_ni, .fault_i,\n    .req_i"
    )
