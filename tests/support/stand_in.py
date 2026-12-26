import json
import re
import threading
import uuid
from collections.abc import Mapping, Sequence
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from tests.support.repairs import true_repair
from whodunit.composition import Application

RATE_LIMITED_EVERY = 25
RATE_LIMITED_AT = 7
FIRST_CALLS = [
    ("run_experiment", {"name": "second_checker"}),
    ("run_experiment", {"name": "register_trace"}),
    ("read_file", {"name": "no_such_file.c"}),
    ("read_file", {"name": "driver.c"}),
    ("run_test", {"length": 9, "slow_firmware": True}),
]
Reply = tuple[str, Mapping[str, Any]] | None


class StandInMistral:
    def __init__(self, app: Application) -> None:
        self._app = app
        self._lock = threading.Lock()
        self.requests = 0
        self.rate_limited = 0
        self.keys: set[str] = set()
        self.bodies: list[str] = []

    def receive(self, key: str, body: str) -> bool:
        with self._lock:
            self.requests += 1
            self.keys.add(key)
            self.bodies.append(body)
            limited = self.requests % RATE_LIMITED_EVERY == RATE_LIMITED_AT
            self.rate_limited += limited
            return not limited

    def answer(self, body: Mapping[str, Any]) -> Reply:
        tools = [tool["function"]["name"] for tool in body["tools"]]
        messages = body["messages"]
        conversation = "\n".join(json.dumps(message.get("content"), ensure_ascii=False) for message in messages)
        number = int(re.search(r"Case (\d+)\.", conversation)[1])
        calls = [call for message in messages for call in message.get("tool_calls") or []]
        if tools == ["propose_patch"]:
            return self._repair(number, first_try=not calls)
        if "approve" in tools:
            return self._review(number)
        if "colleague objects" in conversation and "feed_checker" not in json.dumps(calls):
            return "run_experiment", {"name": "feed_checker"}
        if number % 5 == 0 and len(calls) == 1 and "Please act by calling" not in conversation:
            return None
        if len(calls) < len(FIRST_CALLS) and tools != ["accuse"]:
            return FIRST_CALLS[len(calls)]
        layer = self._app.shelf.get(number).layer.value
        return "accuse", {"layer": layer, "confidence": 0.8, "reason": "A stand-in that knows the answer."}

    def _repair(self, number: int, first_try: bool) -> Reply:
        case = self._app.shelf.get(number)
        bench = self._app.workshop.workbench(case.fault, case.scenario)
        repair = true_repair(self._app.workshop.sources, bench)
        old_text = "this text is not in the file" if first_try and number % 3 == 0 else repair.old_text
        return "propose_patch", {"file": repair.file, "old_text": old_text, "new_text": repair.new_text}

    @staticmethod
    def _review(number: int) -> Reply:
        if number % 2 == 0:
            return "send_back", {"objection": "The test could be wrong.", "check": "feed_checker"}
        return "approve", {"comment": "Supported."}


class StandInHandler(BaseHTTPRequestHandler):
    def __init__(self, mistral: StandInMistral, *args: Any, **kwargs: Any) -> None:
        self._mistral = mistral
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        return None

    def do_GET(self) -> None:
        self._send(200, {"data": [{"id": "mistral-5-nano"}]})

    def do_POST(self) -> None:
        text = self.rfile.read(int(self.headers["Content-Length"])).decode()
        if not self._mistral.receive(self.headers.get("Authorization", ""), text):
            self._send(429, {"message": "Rate limit exceeded"})
            return
        body = json.loads(text)
        self._send(200, _completion(body["model"], self._mistral.answer(body)))

    def _send(self, status: int, document: Mapping[str, Any]) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(document).encode())


def _completion(model: str, reply: Reply) -> dict[str, Any]:
    thinking = {"type": "thinking", "thinking": [{"type": "text", "text": "(stand-in)"}]}
    content: Sequence[Mapping[str, Any]] = [thinking, {"type": "text", "text": "Checking the next clue."}]
    message: dict[str, Any] = {"role": "assistant", "content": content, "tool_calls": None}
    if reply:
        function = {"name": reply[0], "arguments": json.dumps(reply[1])}
        message["tool_calls"] = [{"id": uuid.uuid4().hex[:9], "type": "function", "function": function}]
    return {
        "id": uuid.uuid4().hex,
        "object": "chat.completion",
        "model": model,
        "created": 0,
        "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if reply else "stop"}],
        "usage": {"prompt_tokens": 900, "completion_tokens": 60, "total_tokens": 960},
    }


def start_stand_in(mistral: StandInMistral) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(StandInHandler, mistral))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
