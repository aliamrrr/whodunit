import json
import re

import pytest

from tests.support.repairs import true_repair
from whodunit.domain.board import LAYER_FILES, Layer
from whodunit.domain.errors import PatchRejected
from whodunit.domain.patching import PatchProposal, apply_patch

FEATURED = range(1, 51)
HINT = re.compile(r"\bfault|mutant|planted|whodunit", re.IGNORECASE)
FAULTS_WRITTEN_DIFFERENTLY = {"C2"}


@pytest.mark.parametrize("number", FEATURED)
def test_case_files_reproduce_the_recorded_failure(app, number):
    case = app.shelf.get(number)
    trial = app.workshop.workbench(case.fault, case.scenario).run().trial
    assert (trial.outcome, trial.index, trial.cycles) == (case.outcome, case.index, case.cycles)


@pytest.mark.parametrize("number", FEATURED)
def test_the_true_repair_is_accepted(app, number):
    case = app.shelf.get(number)
    bench = app.workshop.workbench(case.fault, case.scenario)
    repair = true_repair(app.workshop.sources, bench)
    assert repair.file in LAYER_FILES[case.layer]
    result = bench.try_patch(repair)
    assert result.accepted, (case.fault.id, result.describe())


def test_visible_chip_source_behaves_like_the_switched_chip(app):
    for case in app.shelf.featured:
        if case.layer is Layer.CHIP:
            trial = app.workshop.workbench(case.fault, case.scenario).run_with_chip_source().trial
            assert (trial.outcome, trial.index, trial.cycles) == (case.outcome, case.index, case.cycles)


def test_repairs_written_by_the_model_are_still_accepted(app):
    replayed, refused = 0, []
    for path in sorted((app.settings.folder / "data" / "recorded").glob("*.jsonl")):
        for line in path.read_text().splitlines():
            report = json.loads(line)
            if not (report["right"] and report["repaired"]) or report["fault"] in FAULTS_WRITTEN_DIFFERENTLY:
                continue
            case = app.shelf.get(report["case"])
            bench = app.workshop.workbench(case.fault, case.scenario)
            patch = PatchProposal(**report["patch"])
            if bench.files[patch.file].count(patch.old_text) != 1:
                continue
            try:
                accepted = bench.try_patch(patch).accepted
            except PatchRejected as error:
                accepted = str(error)
            replayed += 1
            if accepted is not True:
                refused.append((report["case"], case.fault.id, accepted, patch.new_text))
    print(f"{replayed} recorded repairs replayed")
    assert replayed > 40
    assert not refused


def test_case_files_hold_no_hint(app):
    for case in app.shelf.featured:
        text = "\n".join(app.workshop.workbench(case.fault, case.scenario).files.values())
        assert not HINT.search(text)


def test_an_unknown_text_points_to_the_closest_lines(bench_of):
    bench = bench_of("F1")
    with pytest.raises(PatchRejected, match="closest lines really read"):
        apply_patch(bench.files, PatchProposal("driver.c", "n &= ~3;", "n = len;"))
