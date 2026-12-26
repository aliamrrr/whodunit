import json
import pickle

import pytest

from whodunit.adapters.outbound.sandbox import GIGABYTE, Limits, Sandbox
from whodunit.domain.errors import ConfigurationError, SimulationFailed
from whodunit.settings import Secret, load_settings

KEY = "a-fake-key-used-only-in-tests"


def test_a_secret_never_shows_itself(tmp_path):
    settings = load_settings({"MISTRAL_API_KEY": KEY}, tmp_path)
    assert KEY not in f"{settings} {settings!r} {settings.mistral_key}"
    with pytest.raises(TypeError):
        json.dumps(settings.mistral_key)
    with pytest.raises(TypeError):
        pickle.dumps(settings.mistral_key)
    assert settings.mistral_key.reveal() == KEY


def test_the_env_file_is_made_private(tmp_path):
    path = tmp_path / ".env"
    path.write_text(f"# note\nMISTRAL_API_KEY='{KEY}'\n")
    path.chmod(0o644)
    assert load_settings({}, tmp_path).mistral_key.reveal() == KEY
    assert path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("name", ["MISTRAL_BASE_URL", "PHOENIX_URL", "LANGFUSE_HOST"])
def test_keys_are_only_sent_over_https_or_to_this_computer(tmp_path, name):
    with pytest.raises(ConfigurationError):
        load_settings({name: "http://evil.example/v1"}, tmp_path)
    load_settings({name: "http://127.0.0.1:9000"}, tmp_path)


def test_report_files_stay_in_the_data_folder(tmp_path):
    with pytest.raises(ConfigurationError):
        load_settings({"WHODUNIT_REPORTS": "../../outside.jsonl"}, tmp_path)


def test_child_processes_do_not_inherit_the_key(tmp_path, monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", KEY)
    output = Sandbox(tmp_path).run(["env"], Limits(5, GIGABYTE)).output
    assert KEY not in output
    assert "MISTRAL" not in output


def test_child_processes_are_limited(tmp_path):
    sandbox = Sandbox(tmp_path)
    greedy = ["python3", "-c", "bytearray(1 << 30)"]
    assert not sandbox.run(greedy, Limits(20, GIGABYTE // 2)).succeeded
    with pytest.raises(SimulationFailed):
        sandbox.run(["sleep", "5"], Limits(1, GIGABYTE))


def test_a_secret_is_empty_or_true():
    assert Secret(KEY)
    assert not Secret("")
