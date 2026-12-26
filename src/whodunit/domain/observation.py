from dataclasses import dataclass

from whodunit.domain.board import MARK_REGISTER
from whodunit.domain.signals import Edge


@dataclass(frozen=True)
class RegisterAccess:
    cycle: int
    is_write: bool
    address: int
    value: int


@dataclass(frozen=True)
class MemoryWrite:
    cycle: int
    address: int
    data: int
    byte_enable: int


@dataclass(frozen=True)
class Recording:
    exit_code: int
    cycles: int
    frames: int
    pushes: int
    jobs: int
    samples: int
    transfers: int
    accesses: tuple[RegisterAccess, ...]
    dma_writes: tuple[MemoryWrite, ...]
    serial_edges: tuple[Edge, ...]
    clock_edges: tuple[Edge, ...]
    flash_commands: tuple[tuple[int, ...], ...]
    destination: tuple[int, ...]
    test_index: int
    probe_results: tuple[int, ...]
    final_destination: int

    @property
    def finished(self) -> bool:
        return self.exit_code >= 0

    @property
    def marks(self) -> dict[int, int]:
        return {access.value: i for i, access in enumerate(self.accesses) if access.address == MARK_REGISTER}

    @property
    def bytes_moved_by_dma(self) -> dict[int, int]:
        moved = {}
        for write in self.dma_writes:
            for lane in range(4):
                if write.byte_enable >> lane & 1:
                    moved[write.address + lane] = write.data >> 8 * lane & 0xFF
        return moved
