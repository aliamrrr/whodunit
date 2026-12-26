import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from whodunit.domain.errors import ConfigurationError
from whodunit.domain.investigation import ChipAccess

LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
MISTRAL_API = "https://api.mistral.ai/v1"
PROJECT_FOLDER = Path(__file__).resolve().parents[2]


class Secret:
    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __bool__(self) -> bool:
        return bool(self._value)

    def __repr__(self) -> str:
        return "Secret(***)" if self._value else "Secret()"

    __str__ = __repr__

    def __reduce__(self) -> str:
        raise TypeError("a secret cannot be serialized")


@dataclass(frozen=True)
class LangfuseSettings:
    host: str = "https://cloud.langfuse.com"
    public_key: Secret = field(default_factory=lambda: Secret(""))
    secret_key: Secret = field(default_factory=lambda: Secret(""))

    @property
    def enabled(self) -> bool:
        return bool(self.public_key) and bool(self.secret_key)


@dataclass(frozen=True)
class Settings:
    folder: Path
    mistral_key: Secret
    mistral_url: str
    model: str
    temperature: float
    reasoning: str
    max_steps: int
    chip_access: ChipAccess
    language: str
    workers: int
    port: int
    phoenix_url: str
    langfuse: LangfuseSettings
    reports_file: str

    @property
    def uses_stand_in(self) -> bool:
        return urlparse(self.mistral_url).hostname in LOCAL_HOSTS

    @property
    def secrets(self) -> list[Secret]:
        return [s for s in (self.mistral_key, self.langfuse.public_key, self.langfuse.secret_key) if s]


def load_settings(environment: Mapping[str, str] | None = None, folder: Path = PROJECT_FOLDER) -> Settings:
    values = {**_read_env_file(folder / ".env"), **(os.environ if environment is None else environment)}
    try:
        return Settings(
            folder=folder,
            mistral_key=Secret(values.get("MISTRAL_API_KEY", "")),
            mistral_url=_safe_url(values.get("MISTRAL_BASE_URL") or MISTRAL_API),
            model=values.get("WHODUNIT_MODEL", "mistral-5-nano"),
            temperature=float(values.get("WHODUNIT_TEMPERATURE", "1.0")),
            reasoning=values.get("WHODUNIT_REASONING", "low"),
            max_steps=int(values.get("WHODUNIT_MAX_STEPS", "14")),
            chip_access=ChipAccess(values.get("WHODUNIT_CHIP_ACCESS", "open")),
            language=values.get("WHODUNIT_LANGUAGE", ""),
            workers=int(values.get("WHODUNIT_WORKERS", "4")),
            port=int(values.get("WHODUNIT_PORT", "8000")),
            phoenix_url=_safe_url(values.get("PHOENIX_URL", "http://127.0.0.1:6006")),
            langfuse=LangfuseSettings(
                _safe_url(values.get("LANGFUSE_HOST", "https://cloud.langfuse.com")),
                Secret(values.get("LANGFUSE_PUBLIC_KEY", "")),
                Secret(values.get("LANGFUSE_SECRET_KEY", "")),
            ),
            reports_file=_file_name(values.get("WHODUNIT_REPORTS", "agent_runs.jsonl")),
        )
    except ValueError as error:
        raise ConfigurationError(f"a setting has a wrong value: {error}") from None


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    if path.stat().st_mode & 0o077:
        path.chmod(0o600)
    pairs = (
        line.split("=", 1)
        for line in path.read_text().splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    )
    return {key.strip(): value.strip().strip("'\"") for key, value in pairs}


def _safe_url(url: str) -> str:
    parts = urlparse(url)
    if parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in LOCAL_HOSTS):
        return url.rstrip("/")
    raise ConfigurationError(f"{parts.hostname or url} must be reached over https, because a key is sent to it")


def _file_name(name: str) -> str:
    if Path(name).name != name or not name.endswith(".jsonl"):
        raise ConfigurationError("WHODUNIT_REPORTS must be a plain file name ending in .jsonl")
    return name
