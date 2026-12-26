import os
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from whodunit.domain.errors import ConfigurationError, SimulationFailed

GIGABYTE = 1 << 30
LARGEST_FILE = GIGABYTE
OPEN_FILES = 256


@dataclass(frozen=True)
class Limits:
    seconds: int
    memory: int


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    output: str
    errors: str

    @property
    def succeeded(self) -> bool:
        return self.exit_code == 0


@dataclass(frozen=True)
class Sandbox:
    home: Path
    extra_environment: Mapping[str, str] = field(default_factory=dict)

    def run(self, command: Sequence[str | Path], limits: Limits, folder: Path | None = None) -> Outcome:
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        prefix = [
            self._locate("prlimit"),
            f"--as={limits.memory}",
            f"--cpu={limits.seconds}",
            f"--fsize={LARGEST_FILE}",
            f"--nofile={OPEN_FILES}",
            "--core=0",
        ]
        program = str(command[0])
        arguments = [program if "/" in program else self._locate(program), *map(str, command[1:])]
        try:
            finished = subprocess.run(
                [*prefix, *arguments],
                cwd=folder or self.home,
                env=self._environment(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=limits.seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise SimulationFailed(f"{Path(program).name} took longer than {limits.seconds} seconds") from None
        return Outcome(finished.returncode, finished.stdout, finished.stderr)

    def _environment(self) -> dict[str, str]:
        base = {"PATH": os.defpath + os.pathsep + "/usr/local/bin", "HOME": str(self.home), "LC_ALL": "C.UTF-8"}
        return {**base, **self.extra_environment}

    @staticmethod
    def _locate(program: str) -> str:
        path = shutil.which(program)
        if not path:
            raise ConfigurationError(f"{program} is not installed, see the README for the packages to install")
        return path
