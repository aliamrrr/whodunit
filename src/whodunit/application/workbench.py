from collections.abc import Mapping
from dataclasses import dataclass

from whodunit.domain.board import EXPECTED_BUFFER, Peripheral
from whodunit.domain.casefiles import (
    SETUP_FILE,
    CleanSources,
    FlashExpectation,
    LineMonitor,
    build_case_files,
    chip_files,
    parse_setup,
    true_first_bytes,
)
from whodunit.domain.datasheet import Datasheet, parse_datasheet, register_header
from whodunit.domain.faults import Fault
from whodunit.domain.judgement import (
    Outcome,
    Trial,
    judge_memory_trial,
    judge_serial_trial,
    true_data,
    used_the_hardware,
)
from whodunit.domain.observation import Recording
from whodunit.domain.patching import PatchProposal, PatchResult, apply_patch
from whodunit.domain.scenario import Scenario, repair_scenarios
from whodunit.domain.signals import encode_serial_line
from whodunit.ports.outbound import ChipBuilder, ChipModel, FirmwareCompiler, SimulationRequest, Simulator


@dataclass(frozen=True)
class Workshop:
    sources: CleanSources
    compiler: FirmwareCompiler
    chips: ChipBuilder
    simulator: Simulator

    def workbench(self, fault: Fault, scenario: Scenario) -> "Workbench":
        return Workbench(self, fault, scenario)


@dataclass(frozen=True)
class Observation:
    trial: Trial
    recording: Recording


class Workbench:
    def __init__(self, workshop: Workshop, fault: Fault, scenario: Scenario) -> None:
        self._workshop = workshop
        self._chip = ChipModel(workshop.chips.switchable_chip().executable, fault.switch)
        self.fault = fault
        self.scenario = scenario
        self.files: Mapping[str, str] = build_case_files(workshop.sources, fault, scenario)

    @property
    def peripheral(self) -> Peripheral:
        return self.scenario.peripheral

    @property
    def datasheet(self) -> Datasheet:
        return parse_datasheet(self.files["datasheet.json"], self._workshop.sources.datasheet)

    @property
    def register_header(self) -> str:
        return register_header(self.datasheet)

    @property
    def board_header(self) -> str:
        return self._workshop.sources.firmware["board.h"]

    def run(
        self, scenario: Scenario | None = None, *, slow_firmware: bool = False, feed_checker: bool = False
    ) -> Observation:
        return self._run(
            self.files, self._chip, scenario or self.scenario, slow_firmware=slow_firmware, feed_checker=feed_checker
        )

    def probe_datasheet(self) -> Recording:
        return self._simulate(self.files, self._chip, self.scenario, probe_datasheet=True)

    def run_with_chip_source(self) -> Observation:
        return self._run(self.files, self._built_chip(self.files), self.scenario)

    def try_patch(self, proposal: PatchProposal) -> PatchResult:
        files = apply_patch(self.files, proposal)
        parse_setup(self.peripheral, files.get(SETUP_FILE))
        chip = self._built_chip(files) if proposal.file == self.peripheral.source_file else self._chip
        first = self._run(files, chip, self.scenario)
        others = [(scenario, self._run(files, chip, scenario)) for scenario in repair_scenarios(self.scenario)]
        observed = [(self.scenario, first), *others]
        others_passed = sum(observation.trial.passed for _, observation in others)
        tests_pass = first.trial.passed and others_passed == len(others)
        return PatchResult(
            fixed=first.trial.passed,
            others_passed=others_passed,
            others=len(others),
            data_is_right=all(o.trial.intact and used_the_hardware(s, o.recording) for s, o in observed),
            test_still_catches_errors=tests_pass and self._catches_corrupted_bytes(files, chip),
            cycles=sum(observation.trial.cycles for _, observation in observed),
        )

    def _catches_corrupted_bytes(self, files: Mapping[str, str], chip: ChipModel) -> bool:
        length = self.scenario.length
        return all(self._catches_corrupted_byte(files, chip, k) for k in {0, length // 2, length - 1})

    def _catches_corrupted_byte(self, files: Mapping[str, str], chip: ChipModel, position: int) -> bool:
        start = EXPECTED_BUFFER if self.peripheral is Peripheral.SPI else self.scenario.source
        trial = self._run(files, chip, self.scenario, corrupted_address=start + position).trial
        return trial.outcome is Outcome.MISMATCH and trial.index == position

    def _built_chip(self, files: Mapping[str, str]) -> ChipModel:
        return self._workshop.chips.build(chip_files(self._workshop.sources, files))

    def _run(
        self,
        files: Mapping[str, str],
        chip: ChipModel,
        scenario: Scenario,
        *,
        slow_firmware: bool = False,
        feed_checker: bool = False,
        corrupted_address: int | None = None,
    ) -> Observation:
        recording = self._simulate(
            files,
            chip,
            scenario,
            slow_firmware=slow_firmware,
            feed_checker=feed_checker,
            corrupted_address=corrupted_address,
        )
        setup = parse_setup(self.peripheral, files.get(SETUP_FILE))
        if not isinstance(setup, LineMonitor):
            return Observation(judge_memory_trial(scenario, recording), recording)
        perfect_line = None
        if feed_checker:
            perfect_line = encode_serial_line(true_data(scenario), scenario.clocks_per_bit, scenario.parity)
        monitor = setup.adapted(self.scenario, scenario)
        return Observation(judge_serial_trial(scenario, recording, monitor, perfect_line), recording)

    def _simulate(
        self,
        files: Mapping[str, str],
        chip: ChipModel,
        scenario: Scenario,
        *,
        probe_datasheet: bool = False,
        slow_firmware: bool = False,
        feed_checker: bool = False,
        corrupted_address: int | None = None,
    ) -> Recording:
        header = register_header(parse_datasheet(files["datasheet.json"], self._workshop.sources.datasheet))
        firmware = self._workshop.compiler.compile(files["driver.c"], files["test.c"], header)
        return self._workshop.simulator.simulate(
            SimulationRequest(
                firmware=firmware,
                chip=chip,
                scenario=scenario,
                probe_datasheet=probe_datasheet,
                slow_firmware=slow_firmware,
                feed_checker=feed_checker,
                expected_first_bytes=self._stale_first_bytes(files),
                corrupted_address=corrupted_address,
            )
        )

    def _stale_first_bytes(self, files: Mapping[str, str]) -> bytes | None:
        setup = parse_setup(self.peripheral, files.get(SETUP_FILE))
        if isinstance(setup, FlashExpectation) and setup.first_bytes != true_first_bytes(self.scenario):
            return setup.first_bytes
        return None
