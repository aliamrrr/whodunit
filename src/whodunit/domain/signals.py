from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass

from whodunit.domain.board import Parity

WORD = 0xFFFFFFFF
Edge = tuple[int, int]


@dataclass(frozen=True)
class SerialFrame:
    value: int
    valid: bool


def word_at(data: Sequence[int], index: int = 0) -> int:
    return int.from_bytes(bytes(data[4 * index : 4 * index + 4]), "little")


def pattern(seed: int, length: int) -> list[int]:
    values, state = [], seed
    for _ in range(length):
        state = (state * 1103515245 + 12345) & WORD
        values.append(state >> 16 & 0xFF)
    return values


def flash_contents(address: int, length: int, seed: int) -> list[int]:
    return [_flash_byte(address + offset, seed) for offset in range(length)]


def _flash_byte(address: int, seed: int) -> int:
    value = (address * 2654435761 & WORD) ^ (seed * 40503 + 77 & WORD)
    value ^= value >> 13
    value = value * 1274126177 & WORD
    return value >> 21 & 0xFF


def decode_serial_line(edges: Sequence[Edge], clocks_per_bit: int, parity: Parity) -> list[SerialFrame]:
    cycles = [cycle for cycle, _ in edges]
    levels = [level for _, level in edges]

    def level_at(time: float) -> int:
        position = bisect_right(cycles, time) - 1
        return 1 if position < 0 else levels[position]

    bit_count = 9 + (parity is not Parity.NONE)
    frames: list[SerialFrame] = []
    time = 0.0
    while True:
        position = bisect_left(cycles, time)
        while position < len(cycles) and levels[position] != 0:
            position += 1
        if position >= len(cycles):
            return frames
        start = cycles[position]
        bits = [level_at(start + clocks_per_bit * (k + 0.5)) for k in range(1, bit_count + 1)]
        valid = bits[-1] == 1
        if parity is not Parity.NONE:
            valid = valid and sum(bits[:9]) % 2 == (parity is Parity.ODD)
        frames.append(SerialFrame(sum(bit << k for k, bit in enumerate(bits[:8])), valid))
        time = start + clocks_per_bit * (bit_count + 0.5)


def encode_serial_line(values: Sequence[int], clocks_per_bit: int, parity: Parity, start: int = 100) -> list[Edge]:
    edges: list[Edge] = []
    time, level = start, 1
    for value in values:
        parity_bits = [] if parity is Parity.NONE else [value.bit_count() + (parity is Parity.ODD) & 1]
        for bit in [0, *(value >> k & 1 for k in range(8)), *parity_bits, 1]:
            if bit != level:
                edges.append((time, bit))
                level = bit
            time += clocks_per_bit
    return edges
