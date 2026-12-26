from random import Random

from whodunit.application.workbench import Observation, Workbench
from whodunit.domain import experiments
from whodunit.domain.board import Peripheral
from whodunit.domain.experiments import Experiment, Finding
from whodunit.domain.procedure import audit_register_procedure
from whodunit.domain.scenario import random_scenario, simplest_scenario

OTHER_INPUTS = 3
LINE_MONITOR_CYCLES = 200


def run_all_experiments(bench: Workbench, failure: Observation, seed: int) -> dict[Experiment, Finding]:
    scenario, recording = bench.scenario, failure.recording
    random = Random(seed)
    others = [bench.run(random_scenario(bench.peripheral, random)).trial for _ in range(OTHER_INPUTS)]
    fed = bench.run(feed_checker=True).trial
    return {
        Experiment.SECOND_CHECKER: experiments.second_checker(failure.trial),
        Experiment.REGISTER_TRACE: experiments.register_trace(register_violations(bench, failure), recording.cycles),
        Experiment.DATASHEET_PROBE: experiments.datasheet_probe(bench.peripheral, bench.probe_datasheet()),
        Experiment.SIMPLE_INPUT: experiments.simple_input(bench.run(simplest_scenario(scenario)).trial),
        Experiment.SLOW_MOTION: experiments.slow_motion(bench.run(slow_firmware=True).trial),
        Experiment.SIGNAL_COUNT: experiments.signal_count(scenario, recording),
        Experiment.OTHER_DATA: experiments.other_data(others),
        Experiment.FEED_CHECKER: experiments.feed_checker(
            fed, LINE_MONITOR_CYCLES if bench.peripheral is Peripheral.UART else fed.cycles
        ),
    }


def register_violations(bench: Workbench, observation: Observation) -> list[str]:
    requested_address = bench.scenario.flash_address + bench.fault.flash_address_offset
    return audit_register_procedure(bench.datasheet, bench.scenario, observation.recording, requested_address)
