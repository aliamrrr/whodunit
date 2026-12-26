from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any


class SilentSpan:
    id = ""

    def finish(self, output: Any, **attributes: Any) -> None:
        return None


class SilentTracer:
    destinations: Sequence[str] = ()

    @contextmanager
    def session(self, session: str, metadata: Mapping[str, Any]) -> Iterator[None]:
        yield

    @contextmanager
    def span(self, name: str, kind: str, value: Any) -> Iterator[SilentSpan]:
        yield SilentSpan()

    def score(self, span_id: str, scores: Mapping[str, tuple[float, str | None]]) -> None:
        return None
