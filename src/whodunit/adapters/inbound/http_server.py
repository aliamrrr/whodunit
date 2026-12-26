import json
import logging
import queue
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from whodunit.adapters.inbound.step_presenter import present_result, present_steps
from whodunit.domain.errors import InvestigationCancelled, WhodunitError
from whodunit.ports.inbound import InvestigateCase, Story

LOCAL_ADDRESS = "127.0.0.1"
LARGEST_BODY = 20_000
LONGEST_NOTE = 1500
SOCKET_TIMEOUT = 30
JSON = "application/json"
JSON_LINES = "application/x-ndjson"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": JSON,
    ".woff2": "font/woff2",
}
SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; "
        "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}
ERROR_MESSAGE = "L'enquête s'est arrêtée. Le détail est dans le terminal du serveur."
log = logging.getLogger("whodunit.server")


class BadRequest(Exception):
    def __init__(self, status: HTTPStatus) -> None:
        super().__init__(status.phrase)
        self.status = status


@dataclass(frozen=True)
class InvestigationRequest:
    case: int
    note: str


@dataclass(frozen=True)
class Site:
    port: int
    assets: Mapping[str, Path]
    cases: int
    model: str
    live: bool
    investigations: Callable[[], InvestigateCase]
    busy: threading.Lock

    @property
    def hosts(self) -> set[str]:
        return {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}

    @property
    def origins(self) -> set[str]:
        return {f"http://{host}" for host in self.hosts}


def list_assets(folder: Path) -> dict[str, Path]:
    files = [path for path in folder.rglob("*") if path.is_file() and path.suffix in CONTENT_TYPES]
    visible = [path for path in files if not any(part.startswith(".") for part in path.relative_to(folder).parts)]
    assets = {f"/{path.relative_to(folder).as_posix()}": path for path in visible}
    return {**assets, "/": assets["/index.html"]}


def parse_request(body: bytes, cases: int) -> InvestigationRequest:
    try:
        document = json.loads(body)
    except (ValueError, RecursionError):
        raise BadRequest(HTTPStatus.BAD_REQUEST) from None
    if not isinstance(document, dict):
        raise BadRequest(HTTPStatus.BAD_REQUEST)
    case, note = document.get("case"), document.get("text", "")
    if type(case) is not int or not 1 <= case <= cases or not isinstance(note, str):
        raise BadRequest(HTTPStatus.BAD_REQUEST)
    return InvestigationRequest(case, note[:LONGEST_NOTE])


class SiteHandler(BaseHTTPRequestHandler):
    server_version = "whodunit"
    sys_version = ""
    timeout = SOCKET_TIMEOUT

    def __init__(self, site: Site, *args: Any, **kwargs: Any) -> None:
        self._site = site
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        log.debug(format, *args)

    def do_GET(self) -> None:
        self._answer(self._get)

    def do_POST(self) -> None:
        self._answer(self._post)

    def _answer(self, action: Callable[[], None]) -> None:
        try:
            if self.headers.get("Host") not in self._site.hosts:
                raise BadRequest(HTTPStatus.FORBIDDEN)
            action()
        except BadRequest as error:
            self._start(error.status, JSON)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True

    def _get(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/live":
            self._start(HTTPStatus.OK, JSON)
            self._send_line({"live": self._site.live, "model": self._site.model})
            return
        asset = self._site.assets.get(path)
        if not asset:
            raise BadRequest(HTTPStatus.NOT_FOUND)
        content = asset.read_bytes()
        self._start(HTTPStatus.OK, CONTENT_TYPES[asset.suffix], len(content))
        self.wfile.write(content)

    def _post(self) -> None:
        if self.path != "/api/solve":
            raise BadRequest(HTTPStatus.NOT_FOUND)
        if self.headers.get("Origin") not in self._site.origins:
            raise BadRequest(HTTPStatus.FORBIDDEN)
        if self.headers.get_content_type() != JSON:
            raise BadRequest(HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
        request = parse_request(self._read_body(), self._site.cases)
        if not self._site.live:
            raise BadRequest(HTTPStatus.SERVICE_UNAVAILABLE)
        if not self._site.busy.acquire(blocking=False):
            raise BadRequest(HTTPStatus.CONFLICT)
        self._stream(LiveInvestigation(self._site, request))

    def _read_body(self) -> bytes:
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal():
            raise BadRequest(HTTPStatus.LENGTH_REQUIRED)
        if int(length) > LARGEST_BODY:
            raise BadRequest(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        return self.rfile.read(int(length))

    def _stream(self, investigation: "LiveInvestigation") -> None:
        threading.Thread(target=investigation.run, daemon=True).start()
        try:
            self._start(HTTPStatus.OK, JSON_LINES)
            for event in iter(investigation.events.get, None):
                self._send_line(event)
        finally:
            investigation.abandoned.set()

    def _start(self, status: HTTPStatus, content_type: str, length: int | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()

    def _send_line(self, document: Mapping[str, Any]) -> None:
        self.wfile.write(json.dumps(document, ensure_ascii=False).encode() + b"\n")
        self.wfile.flush()


class LiveInvestigation:
    def __init__(self, site: Site, request: InvestigationRequest) -> None:
        self._site = site
        self._request = request
        self.events: queue.Queue[Mapping[str, Any] | None] = queue.Queue()
        self.abandoned = threading.Event()

    def run(self) -> None:
        try:
            report = self._site.investigations().investigate(
                self._request.case,
                time.strftime("live %d/%m %H:%M"),
                on_progress=self._report_progress,
                engineer_note=self._request.note,
            )
            self.events.put({"steps": present_steps(report.story), "done": present_result(report)})
        except InvestigationCancelled:
            log.info("the page was closed, the investigation stops")
        except WhodunitError as error:
            log.error("investigation failed: %s", error)
            self.events.put({"error": ERROR_MESSAGE})
        except Exception:
            log.exception("investigation failed")
            self.events.put({"error": ERROR_MESSAGE})
        finally:
            self._site.busy.release()
            self.events.put(None)

    def _report_progress(self, story: Story) -> None:
        if self.abandoned.is_set():
            raise InvestigationCancelled("the page was closed")
        self.events.put({"steps": present_steps(story)})


def create_server(site: Site) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((LOCAL_ADDRESS, site.port), partial(SiteHandler, site))
