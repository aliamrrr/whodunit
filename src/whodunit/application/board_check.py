from dataclasses import dataclass, field
from random import Random

from whodunit.application.experimenting import register_violations
from whodunit.application.workbench import Workshop
from whodunit.domain.board import Peripheral
from whodunit.domain.experiments import datasheet_probe
from whodunit.domain.faults import healthy_board
from whodunit.domain.scenario import Scenario, random_scenario, simplest_scenario

SCENARIOS_PER_PERIPHERAL = 150


@dataclass
class BoardHealth:
    runs: int = 0
    problems: list[str] = field(default_factory=list)


def check_healthy_board(workshop: Workshop, scenarios: int = SCENARIOS_PER_PERIPHERAL) -> BoardHealth:
    health, random = BoardHealth(), Random(7)
    for peripheral in Peripheral:
        for _ in range(scenarios):
            scenario = random_scenario(peripheral, random)
            for candidate in (scenario, simplest_scenario(scenario)):
                _check_scenario(workshop, candidate, health)
            probe = workshop.workbench(healthy_board(peripheral), scenario).probe_datasheet()
            if datasheet_probe(peripheral, probe).level:
                health.problems.append(f"datasheet probe complains: {scenario}")
    return health


def _check_scenario(workshop: Workshop, scenario: Scenario, health: BoardHealth) -> None:
    bench = workshop.workbench(healthy_board(scenario.peripheral), scenario)
    plain = bench.run()
    others = [bench.run(slow_firmware=True), bench.run(feed_checker=True)]
    health.runs += 1 + len(others)
    if not all(observation.trial.passed for observation in (plain, *others)):
        health.problems.append(f"the test fails: {scenario}")
    if not plain.trial.intact:
        health.problems.append(f"the data is wrong: {scenario}")
    if register_violations(bench, plain):
        health.problems.append(f"the register procedure is broken: {scenario}")
