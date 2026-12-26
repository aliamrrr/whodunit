import re
from collections.abc import Mapping

SHOWN_ERRORS = 3
LONGEST_MESSAGE = 200
COMPILER_ERROR = re.compile(r"(?:^|/|\s)([\w.]+\.(?:c|sv)):(\d+):(?:\d+:)?\s*(?:fatal error|error)?:?\s*(.*)")
LINKER_ERROR = re.compile(r"undefined symbol: (\w+)")


def summarize_errors(output: str, files: Mapping[str, str]) -> str:
    messages = [message for line in output.splitlines() if (message := _summarize_line(line, files))]
    return "; ".join(messages[:SHOWN_ERRORS]) or "the compiler gave no detail about this file"


def _summarize_line(line: str, files: Mapping[str, str]) -> str | None:
    if "error" not in line.lower():
        return None
    missing = LINKER_ERROR.search(line)
    if missing:
        return f"undefined symbol {missing[1]}"
    found = COMPILER_ERROR.search(line)
    if not found or found[1] not in files:
        return None
    name, number, message = found[1], int(found[2]), found[3][:LONGEST_MESSAGE]
    lines = files[name].split("\n")
    source = lines[number - 1].strip() if 0 < number <= len(lines) else ""
    return f"{name} line {number}: {message} in `{source}`"
