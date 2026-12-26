import re
from collections.abc import Mapping
from dataclasses import dataclass
from difflib import get_close_matches
from pathlib import PurePosixPath

from whodunit.domain.errors import PatchRejected

LONGEST_PATCH = 600
PERIPHERAL_SPACE = 0x1000_0000
PLAIN_TEXT = re.compile(r"[\t\n\x20-\x7e]*")
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
NUMBER = re.compile(r"\b0[xX][0-9a-fA-F]+|\b0[bB][01]+|\b\d+")
FORBIDDEN_TEXT = {
    ".c": re.compile(r'[#"\\`]|%:|<:|:>|<%|%>|\?\?'),
    ".sv": re.compile(r'[`$"\\#]|\(\*|verilator', re.IGNORECASE),
    ".json": re.compile(r"\\"),
}
FORBIDDEN_WORDS = {
    ".c": re.compile(r"\b(?:asm|incbin|_Pragma|\w*__\w*)\b"),
    ".sv": re.compile(r"\b(?:import|export|extern|bind|force|release|initial|final|program|include)\b"),
}
VERDICT_CONTROLS = re.compile(r"\bSIM_EXIT\b|\bINFO\b|\bfinish\s*\(\s*PASS\b|\bleave_verdict_to_line_monitor\b")


@dataclass(frozen=True)
class PatchProposal:
    file: str
    old_text: str
    new_text: str


@dataclass(frozen=True)
class PatchResult:
    fixed: bool
    others_passed: int
    others: int
    data_is_right: bool
    test_still_catches_errors: bool
    cycles: int

    @property
    def tests_pass(self) -> bool:
        return self.fixed and self.others_passed == self.others

    @property
    def accepted(self) -> bool:
        return self.tests_pass and self.data_is_right and self.test_still_catches_errors

    def describe(self) -> str:
        text = f"Failing test: {'passes' if self.fixed else 'still fails'}."
        text += f" Other inputs: {self.others_passed} of {self.others} pass."
        if self.tests_pass and not self.data_is_right:
            text += " An independent check finds that the peripheral did not deliver the right data."
        elif self.tests_pass and not self.test_still_catches_errors:
            text += " The test no longer notices when one byte is wrong."
        return text


def apply_patch(files: Mapping[str, str], proposal: PatchProposal) -> dict[str, str]:
    if proposal.file not in files:
        raise PatchRejected(f"no file {proposal.file}; files are {sorted(files)}")
    source = files[proposal.file]
    occurrences = source.count(proposal.old_text) if proposal.old_text else 0
    if occurrences != 1:
        hint = _where_it_really_is(files, proposal) if occurrences == 0 else ""
        raise PatchRejected(
            f"the old text must occur exactly once in {proposal.file}, it occurs {occurrences} times.{hint}"
        )
    check_policy(proposal)
    return {**files, proposal.file: source.replace(proposal.old_text, proposal.new_text)}


def check_policy(proposal: PatchProposal) -> None:
    suffix, new_text = PurePosixPath(proposal.file).suffix, proposal.new_text
    if len(new_text) > LONGEST_PATCH:
        raise PatchRejected(f"the new text is longer than {LONGEST_PATCH} characters")
    if not PLAIN_TEXT.fullmatch(new_text):
        raise PatchRejected("the new text may only contain plain ASCII characters")
    forbidden = FORBIDDEN_TEXT[suffix].search(new_text)
    if not forbidden and suffix in FORBIDDEN_WORDS:
        forbidden = FORBIDDEN_WORDS[suffix].search(COMMENT.sub(" ", new_text))
    if forbidden:
        raise PatchRejected(f"the new text uses {forbidden[0]!r}, which is not allowed here")
    if suffix == ".c":
        _check_verdict_is_untouched(proposal)


def _check_verdict_is_untouched(proposal: PatchProposal) -> None:
    before, after = (len(VERDICT_CONTROLS.findall(text)) for text in (proposal.old_text, proposal.new_text))
    if after > before:
        raise PatchRejected("a patch may not add code that decides the test's verdict")
    known = _peripheral_addresses(proposal.old_text)
    if _peripheral_addresses(proposal.new_text) - known:
        raise PatchRejected("use the register names from regs_gen.h, not raw hardware addresses")


def _peripheral_addresses(text: str) -> set[int]:
    numbers = (int(number, 0) if number[:2].lower() in ("0x", "0b") else int(number) for number in NUMBER.findall(text))
    return {number for number in numbers if number >= PERIPHERAL_SPACE}


def _where_it_really_is(files: Mapping[str, str], proposal: PatchProposal) -> str:
    if not proposal.old_text.strip():
        return ""
    elsewhere = next((name for name, text in files.items() if proposal.old_text in text), None)
    if elsewhere:
        return f" That text is in {elsewhere}."
    lines = files[proposal.file].split("\n")
    stripped = [line.strip() for line in lines]
    longest = max(proposal.old_text.split("\n"), key=len).strip()
    closest = get_close_matches(longest, stripped, 1, 0.5)
    if not closest:
        return ""
    position = stripped.index(closest[0])
    excerpt = "\n".join(lines[max(0, position - 1) : position + 2])
    return f" The closest lines really read:\n{excerpt}\nA short unique fragment of one line is enough."
