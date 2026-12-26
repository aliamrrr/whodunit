from dataclasses import dataclass, replace
from random import Random

from whodunit.domain.board import DESTINATION_BUFFER, SOURCE_BUFFER, Parity, Peripheral

MAX_LENGTH = {Peripheral.DMA: 300, Peripheral.UART: 24, Peripheral.SPI: 32}


@dataclass(frozen=True)
class Scenario:
    peripheral: Peripheral
    source: int = SOURCE_BUFFER
    destination: int = DESTINATION_BUFFER
    length: int = 8
    seed: int = 1
    interrupt: bool = False
    two_copies: bool = False
    clocks_per_bit: int = 10
    parity: Parity = Parity.NONE
    clock_divider: int = 3
    flash_address: int = 0x40
    flash_seed: int = 1

    @property
    def source_offset(self) -> int:
        return self.source & 3

    @property
    def destination_offset(self) -> int:
        return self.destination & 3


def random_scenario(peripheral: Peripheral, random: Random) -> Scenario:
    seed = random.randrange(1, 1 << 30)
    base = Scenario(peripheral, seed=seed, flash_seed=random.randrange(1, 1 << 16))
    if peripheral is Peripheral.DMA:
        return _random_copy(base, random)
    if peripheral is Peripheral.UART:
        return replace(
            base,
            length=random.choice([5, 9, 12, 17, 24]),
            clocks_per_bit=random.choice([10, 12, 20, 40]),
            parity=Parity(random.randrange(3)),
        )
    return replace(
        base,
        length=random.choice([4, 8, 16]),
        clock_divider=random.choice([0, 1, 3, 6]),
        flash_address=random.randrange(0x10000, 0xF00000),
    )


def _random_copy(base: Scenario, random: Random) -> Scenario:
    scenario = replace(
        base,
        source=SOURCE_BUFFER + random.randrange(4),
        destination=DESTINATION_BUFFER + random.randrange(4),
        length=random.choice([15, 23, 40, 67, 80, 131, 300]),
        interrupt=bool(random.randrange(2)),
        two_copies=bool(random.randrange(2)),
    )
    if random.random() < 0.5:
        return replace(scenario, source=SOURCE_BUFFER, destination=DESTINATION_BUFFER)
    return scenario


def simplest_scenario(scenario: Scenario) -> Scenario:
    length = {Peripheral.DMA: 8, Peripheral.UART: 1, Peripheral.SPI: 4}[scenario.peripheral]
    return Scenario(scenario.peripheral, length=length, seed=scenario.seed, flash_seed=scenario.flash_seed)


def repair_scenarios(scenario: Scenario) -> list[Scenario]:
    base = simplest_scenario(scenario)
    return [base, *(_variation(base, values) for values in _VARIATIONS[scenario.peripheral])]


def _variation(base: Scenario, values: tuple[int, ...]) -> Scenario:
    if base.peripheral is Peripheral.DMA:
        length, source_offset, destination_offset, interrupt, two_copies = values
        return replace(
            base,
            length=length,
            source=SOURCE_BUFFER + source_offset,
            destination=DESTINATION_BUFFER + destination_offset,
            interrupt=bool(interrupt),
            two_copies=bool(two_copies),
        )
    if base.peripheral is Peripheral.UART:
        length, clocks_per_bit, parity = values
        return replace(base, length=length, clocks_per_bit=clocks_per_bit, parity=Parity(parity))
    length, clock_divider, flash_address = values
    return replace(base, length=length, clock_divider=clock_divider, flash_address=flash_address)


_VARIATIONS: dict[Peripheral, tuple[tuple[int, ...], ...]] = {
    Peripheral.DMA: (
        (15, 1, 0, 0, 1),
        (15, 0, 1, 1, 0),
        (80, 0, 0, 1, 1),
        (300, 0, 0, 0, 0),
        (40, 1, 1, 1, 1),
        (4, 0, 0, 1, 0),
        (23, 0, 0, 0, 1),
    ),
    Peripheral.UART: ((1, 10, 0), (17, 10, 1), (17, 40, 2), (12, 20, 0)),
    Peripheral.SPI: ((4, 0, 0x123456), (16, 6, 0x0A0B0C), (8, 1, 0x40), (8, 3, 0xF00001)),
}
