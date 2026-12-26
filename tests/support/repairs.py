from difflib import SequenceMatcher

from whodunit.application.workbench import Workbench
from whodunit.domain.casefiles import CleanSources, build_case_files
from whodunit.domain.faults import Mutation, healthy_board
from whodunit.domain.patching import PatchProposal


def true_repair(sources: CleanSources, bench: Workbench) -> PatchProposal:
    healthy = build_case_files(sources, healthy_board(bench.peripheral), bench.scenario)
    for mutation in bench.fault.mutations:
        if mutation.scaffold:
            healthy[mutation.file] = mutation.plant(healthy[mutation.file])
    name = next(name for name, text in bench.files.items() if text != healthy[name])
    return PatchProposal(name, *_smallest_unique_change(bench.files[name], healthy[name]))


def undo(mutation: Mutation) -> PatchProposal:
    return PatchProposal(mutation.file, mutation.faulty, mutation.clean)


def _smallest_unique_change(faulty: str, clean: str) -> tuple[str, str]:
    old_lines, new_lines = faulty.split("\n"), clean.split("\n")
    matcher = SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    changes = [change for change in matcher.get_opcodes() if change[0] != "equal"]
    old_start, old_end = changes[0][1], changes[-1][2]
    new_start, new_end = changes[0][3], changes[-1][4]
    while True:
        old = "\n".join(old_lines[old_start:old_end])
        if old.strip() and faulty.count(old) == 1:
            return old, "\n".join(new_lines[new_start:new_end])
        old_start, new_start, old_end, new_end = old_start - 1, new_start - 1, old_end + 1, new_end + 1
