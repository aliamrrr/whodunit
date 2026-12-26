from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from itertools import product
from random import Random

from whodunit.application.experimenting import run_all_experiments
from whodunit.application.workbench import Workshop
from whodunit.domain.experiments import symptom_position
from whodunit.domain.faults import Fault, healthy_board
from whodunit.domain.investigation import RecordedCase
from whodunit.domain.judgement import draw_arrival
from whodunit.domain.scenario import Scenario, random_scenario
from whodunit.ports.outbound import CaseRepository, FaultCatalogue

KEPT_PER_FAULT = 10


@dataclass
class Production:
    candidates: int = 0
    without_symptom: int = 0
    rejected: list[str] = field(default_factory=list)
    kept: Counter[str] = field(default_factory=Counter)


class HealthyBoardFailed(Exception):
    pass


class CaseFactory:
    def __init__(self, workshop: Workshop, faults: FaultCatalogue, cases: CaseRepository, workers: int) -> None:
        self._workshop = workshop
        self._faults = faults
        self._cases = cases
        self._workers = workers

    def produce(self, attempts_per_fault: int, say: Callable[[str], None]) -> Production:
        jobs = list(product(self._faults.all(), range(attempts_per_fault)))
        production = Production(candidates=len(jobs))
        kept = []
        with ThreadPoolExecutor(self._workers) as pool:
            for (fault, attempt), result in zip(jobs, pool.map(self._attempt, jobs), strict=True):
                if isinstance(result, HealthyBoardFailed):
                    production.rejected.append(f"{fault.id}-{attempt}")
                elif result is None:
                    production.without_symptom += 1
                elif production.kept[fault.id] < KEPT_PER_FAULT:
                    production.kept[fault.id] += 1
                    kept.append(result)
                    if production.kept[fault.id] == KEPT_PER_FAULT:
                        say(f"{fault.id}: {KEPT_PER_FAULT} cases")
        self._cases.replace(kept)
        return production

    def _attempt(self, job: tuple[Fault, int]) -> RecordedCase | HealthyBoardFailed | None:
        fault, attempt = job
        name = f"{fault.id}-{attempt}"
        random = Random(int.from_bytes(name.encode(), "big") % (1 << 61))
        return self._record(name, fault, random_scenario(fault.peripheral, random), random)

    def _record(
        self, name: str, fault: Fault, scenario: Scenario, random: Random
    ) -> RecordedCase | HealthyBoardFailed | None:
        bench = self._workshop.workbench(fault, scenario)
        failure = bench.run()
        if failure.trial.passed:
            return None
        if not self._workshop.workbench(healthy_board(fault.peripheral), scenario).run().trial.passed:
            return HealthyBoardFailed(name)
        return RecordedCase(
            id=name,
            fault=fault,
            scenario=scenario,
            outcome=failure.trial.outcome,
            index=failure.trial.index,
            position=symptom_position(failure.trial),
            cycles=failure.trial.cycles,
            arrival=draw_arrival(scenario, failure.recording),
            findings=run_all_experiments(bench, failure, random.randrange(1 << 30)),
        )
