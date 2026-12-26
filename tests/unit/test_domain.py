from random import Random

import pytest

from whodunit.domain.board import Parity, Peripheral
from whodunit.domain.casefiles import LineMonitor
from whodunit.domain.scenario import Scenario, random_scenario, repair_scenarios, simplest_scenario
from whodunit.domain.scoring import Budget, Price, gain_range, signal_to_noise
from whodunit.domain.signals import decode_serial_line, encode_serial_line, pattern, word_at


@pytest.mark.parametrize("parity", list(Parity))
@pytest.mark.parametrize("clocks_per_bit", [8, 10, 40])
def test_a_serial_message_survives_the_line(parity, clocks_per_bit):
    message = pattern(1234, 24)
    frames = decode_serial_line(encode_serial_line(message, clocks_per_bit, parity), clocks_per_bit, parity)
    assert [frame.value for frame in frames] == message
    assert all(frame.valid for frame in frames)


def test_the_opposite_parity_rejects_every_byte():
    line = encode_serial_line(pattern(5, 9), 10, Parity.EVEN)
    assert not any(frame.valid for frame in decode_serial_line(line, 10, Parity.ODD))


def test_words_are_little_endian():
    assert word_at([1, 2, 3, 4, 0xFF, 0, 0, 0], 1) == 0xFF
    assert word_at([1, 2, 3, 4]) == 0x04030201


def test_scenarios_are_reproducible():
    for peripheral in Peripheral:
        assert random_scenario(peripheral, Random(3)) == random_scenario(peripheral, Random(3))


def test_repairs_are_tried_on_other_inputs():
    for peripheral in Peripheral:
        case = Scenario(peripheral, length=15)
        assert simplest_scenario(case) in repair_scenarios(case)
        assert len(repair_scenarios(case)) >= 5


def test_a_wrong_monitor_stays_wrong_on_other_inputs():
    case = Scenario(Peripheral.UART, clocks_per_bit=10, parity=Parity.EVEN)
    other = Scenario(Peripheral.UART, clocks_per_bit=40, parity=Parity.ODD)
    assert LineMonitor(13, Parity.EVEN).adapted(case, other) == LineMonitor(43, Parity.ODD)
    assert LineMonitor(10, Parity.ODD).adapted(case, other) == LineMonitor(40, Parity.EVEN)


def test_scores_and_budget():
    budget = Budget(1.0)
    budget.add(Price().cost(1_000_000, 1_000_000))
    assert budget.spent == pytest.approx(0.405)
    assert not budget.exhausted
    assert signal_to_noise([1.0, 1.0, 1.0]) == 0
    low, high = gain_range({"a": [1], "b": [0], "c": [1]}, Random(0))
    assert 0 <= low <= high <= 1
