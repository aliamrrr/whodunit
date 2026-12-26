import http.client
import json
import threading

import pytest

from whodunit.adapters.inbound.http_server import Site, create_server, list_assets
from whodunit.domain.errors import ModelUnavailable


class BrokenInvestigations:
    def investigate(self, number, session, **options):
        raise ModelUnavailable("the secret detail stays in the log")


@pytest.fixture
def server(app):
    lock = threading.Lock()
    site = Site(0, list_assets(app.settings.folder / "web"), 50, "mistral-5-nano", True, BrokenInvestigations, lock)
    running = create_server(site)
    object.__setattr__(site, "port", running.server_port)
    threading.Thread(target=running.serve_forever, daemon=True).start()
    yield running
    running.shutdown()
    running.server_close()


def ask(server, method, path, body=None, **headers):
    port = server.server_port
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    defaults = {"Host": f"127.0.0.1:{port}"}
    if method == "POST":
        defaults |= {"Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json"}
    sent = {**defaults, **{name.replace("_", "-"): value for name, value in headers.items()}}
    connection.request(method, path, body, {name: value for name, value in sent.items() if value is not None})
    response = connection.getresponse()
    return response, response.read()


def test_the_page_and_its_parts_are_served(server):
    for path in ("/", "/index.html", "/recordings.json", "/api/live"):
        assert ask(server, "GET", path)[0].status == 200


@pytest.mark.parametrize("path", ["/", "/api/live"])
def test_a_foreign_host_is_refused_everywhere(server, path):
    assert ask(server, "GET", path, Host="evil.example")[0].status == 403


@pytest.mark.parametrize(
    "path", ["/../.env", "/%2e%2e/.env", "/..%2f.env", "//etc/passwd", "/vendor/", "/vendor", "/.git/config", "/none"]
)
def test_only_known_files_are_served(server, path):
    assert ask(server, "GET", path)[0].status == 404


def test_security_headers_are_always_there(server):
    for path in ("/", "/none"):
        headers = ask(server, "GET", path)[0].headers
        policy = headers["Content-Security-Policy"]
        assert "default-src 'none'" in policy
        assert "unsafe" not in policy
        assert "frame-ancestors 'none'" in policy
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["X-Frame-Options"] == "DENY"
        assert "Python" not in headers["Server"]


@pytest.mark.parametrize("origin", ["http://evil.example", "https://127.0.0.1:1", "null", None])
def test_another_site_cannot_start_an_investigation(server, origin):
    assert ask(server, "POST", "/api/solve", '{"case": 1}', Origin=origin)[0].status == 403


def test_a_simple_form_cannot_start_an_investigation(server):
    assert ask(server, "POST", "/api/solve", '{"case": 1}', Content_Type="text/plain")[0].status == 415


@pytest.mark.parametrize(
    "body",
    ["", "not json", "[]", "null", "{}", '{"case": "1"}', '{"case": true}', '{"case": 0}', '{"case": 51}'],
)
def test_malformed_requests_get_a_clean_answer(server, body):
    assert ask(server, "POST", "/api/solve", body)[0].status == 400


@pytest.mark.parametrize(("length", "status"), [("-1", 411), ("abc", 411), ("20001", 413), ("99999999999", 413)])
def test_the_announced_size_is_checked_before_reading(server, length, status):
    assert ask(server, "POST", "/api/solve", None, Content_Length=length)[0].status == status


def test_a_failure_does_not_reveal_details_and_frees_the_server(server):
    for _ in range(2):
        response, body = ask(server, "POST", "/api/solve", json.dumps({"case": 1, "text": "bonjour"}))
        assert response.status == 200
        assert "error" in json.loads(body)
        assert b"secret detail" not in body


def test_the_server_only_listens_on_this_computer(server):
    assert server.server_address[0] == "127.0.0.1"
