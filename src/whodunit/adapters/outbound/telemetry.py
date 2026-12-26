import base64
import json
import socket
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Any
from urllib.parse import urlparse

import httpx
from openinference.instrumentation import using_attributes
from openinference.instrumentation.langchain import LangChainInstrumentor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor, SpanExporter, SpanExportResult

from whodunit.adapters.outbound.json_store import append_private_line
from whodunit.settings import LangfuseSettings, Secret

GRAPH_STEP_PREVIEW = 300
PHOENIX_DELAYS = (0, 0.5, 1, 2, 4, 8)
REDACTED = "[redacted]"


class PrivateJsonLinesExporter(SpanExporter):
    def __init__(self, path: Path, secrets: Sequence[Secret]) -> None:
        self._path = path
        self._secrets = secrets
        self._lock = Lock()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        with self._lock:
            for span in spans:
                line = json.dumps(_span_document(span), default=str, ensure_ascii=False)
                append_private_line(self._path, self._redact(line))
        return SpanExportResult.SUCCESS

    def _redact(self, line: str) -> str:
        for secret in self._secrets:
            line = line.replace(secret.reveal(), REDACTED)
        return line


def _span_document(span: ReadableSpan) -> dict[str, Any]:
    attributes = dict(span.attributes or {})
    if attributes.get("openinference.span.kind") == "CHAIN":
        attributes = {k: v[:GRAPH_STEP_PREVIEW] if isinstance(v, str) else v for k, v in attributes.items()}
    context, start, end = span.context, span.start_time or 0, span.end_time or 0
    return {
        "trace": f"{context.trace_id:032x}",
        "span": f"{context.span_id:016x}",
        "parent": f"{span.parent.span_id:016x}" if span.parent else None,
        "name": span.name,
        "start": start,
        "ms": round((end - start) / 1e6, 1),
        "status": span.status.status_code.name,
        "attributes": attributes,
    }


class TelemetrySpan:
    def __init__(self, span: Any) -> None:
        self._span = span

    @property
    def id(self) -> str:
        return f"{self._span.get_span_context().span_id:016x}"

    def finish(self, output: Any, **attributes: Any) -> None:
        self._span.set_attribute("output.value", _as_text(output))
        for key, value in attributes.items():
            self._span.set_attribute(f"whodunit.{key}", value)


class OpenTelemetryTracer:
    def __init__(
        self,
        project: str,
        trace_folder: Path,
        phoenix_url: str,
        langfuse: LangfuseSettings,
        secrets: Sequence[Secret],
    ) -> None:
        resource = Resource.create({"service.name": "whodunit", "openinference.project.name": project})
        self._provider = TracerProvider(resource=resource)
        self._phoenix_url = phoenix_url
        self._phoenix = _is_listening(phoenix_url)
        self._destinations = ["files"]
        path = trace_folder / time.strftime("%Y%m%d-%H%M%S.jsonl")
        self._provider.add_span_processor(SimpleSpanProcessor(PrivateJsonLinesExporter(path, secrets)))
        if self._phoenix:
            self._send_to("Phoenix", OTLPSpanExporter(endpoint=f"{phoenix_url}/v1/traces"))
        if langfuse.enabled:
            self._send_to("Langfuse", _langfuse_exporter(langfuse))
        LangChainInstrumentor().instrument(tracer_provider=self._provider)
        self._tracer = self._provider.get_tracer("whodunit")

    @property
    def destinations(self) -> Sequence[str]:
        return self._destinations

    @contextmanager
    def session(self, session: str, metadata: Mapping[str, Any]) -> Iterator[None]:
        with using_attributes(session_id=session, tags=[str(metadata.get("model", ""))], metadata=dict(metadata)):
            yield

    @contextmanager
    def span(self, name: str, kind: str, value: Any) -> Iterator[TelemetrySpan]:
        with self._tracer.start_as_current_span(name) as span:
            span.set_attribute("openinference.span.kind", kind)
            span.set_attribute("input.value", _as_text(value))
            yield TelemetrySpan(span)

    def score(self, span_id: str, scores: Mapping[str, tuple[float, str | None]]) -> None:
        self._provider.force_flush()
        if self._phoenix:
            annotations = [
                {
                    "span_id": span_id,
                    "name": name,
                    "annotator_kind": "CODE",
                    "result": {"score": value, "label": label},
                }
                for name, (value, label) in scores.items()
            ]
            self._annotate(annotations)

    def _send_to(self, name: str, exporter: SpanExporter) -> None:
        self._provider.add_span_processor(BatchSpanProcessor(exporter))
        self._destinations.append(name)

    def _annotate(self, annotations: list[dict[str, Any]]) -> None:
        url = f"{self._phoenix_url}/v1/span_annotations"
        for delay in PHOENIX_DELAYS:
            time.sleep(delay)
            try:
                if httpx.post(url, params={"sync": "true"}, json={"data": annotations}, timeout=10).is_success:
                    return
            except httpx.HTTPError:
                continue


def _langfuse_exporter(settings: LangfuseSettings) -> OTLPSpanExporter:
    pair = f"{settings.public_key.reveal()}:{settings.secret_key.reveal()}"
    headers = {
        "Authorization": f"Basic {base64.b64encode(pair.encode()).decode()}",
        "x-langfuse-ingestion-version": "4",
    }
    return OTLPSpanExporter(endpoint=f"{settings.host}/api/public/otel/v1/traces", headers=headers)


def _is_listening(url: str) -> bool:
    parts = urlparse(url)
    try:
        socket.create_connection((parts.hostname or "", parts.port or 80), timeout=1).close()
    except OSError:
        return False
    return True


def _as_text(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, default=str)
