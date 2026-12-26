from collections.abc import Callable, Mapping, Sequence
from typing import Any, Protocol

from whodunit.domain.investigation import CaseReport, Prompts

Story = Sequence[Mapping[str, Any]]
ProgressListener = Callable[[Story], None]


class InvestigateCase(Protocol):
    def investigate(
        self,
        number: int,
        session: str,
        *,
        on_progress: ProgressListener | None = None,
        prompts: Prompts | None = None,
        version: str = "",
        engineer_note: str = "",
    ) -> CaseReport: ...
