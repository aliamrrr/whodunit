import ast
import io
import re
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "whodunit"
STANDARD_FOR_DOMAIN = {
    "bisect",
    "collections",
    "copy",
    "dataclasses",
    "difflib",
    "enum",
    "itertools",
    "json",
    "pathlib",
    "random",
    "re",
    "statistics",
    "types",
    "typing",
}
MAY_IMPORT = {
    "domain": {"domain"},
    "ports": {"domain", "ports"},
    "application": {"domain", "ports", "application"},
    "adapters": {"domain", "ports", "adapters", "settings"},
}
EXTERNAL_LIBRARIES = (
    "langgraph",
    "langchain",
    "httpx",
    "opentelemetry",
    "openinference",
    "subprocess",
    "http",
    "socket",
)
BLOCK_COMMENT_LANGUAGES = (".c", ".h", ".cpp", ".sv", ".S", ".css", ".vlt", ".ld")
OWN_FOLDERS = ("src", "tests", "hardware", "web", "docs")


def imports_of(path: Path) -> list[str]:
    names = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def modules(layer: str) -> list[Path]:
    return sorted((PACKAGE / layer).rglob("*.py"))


def own_files(*suffixes: str) -> list[Path]:
    files = [path for folder in OWN_FOLDERS for path in (ROOT / folder).rglob("*") if path.suffix in suffixes]
    return [path for path in files if "vendor" not in path.parts]


@pytest.mark.parametrize("layer", MAY_IMPORT)
def test_dependencies_only_point_inwards(layer):
    for path in modules(layer):
        for name in imports_of(path):
            if name.startswith("whodunit."):
                assert name.split(".")[1] in MAY_IMPORT[layer], f"{path.name} imports {name}"


def test_the_domain_only_uses_pure_parts_of_the_standard_library():
    for path in modules("domain"):
        for name in imports_of(path):
            assert name.startswith("whodunit.") or name.split(".")[0] in STANDARD_FOR_DOMAIN, f"{path.name}: {name}"


@pytest.mark.parametrize("layer", ["domain", "ports", "application"])
def test_the_core_knows_no_framework(layer):
    for path in modules(layer):
        assert not [name for name in imports_of(path) if name.split(".")[0].startswith(EXTERNAL_LIBRARIES)], path.name


def test_python_files_have_no_comments_or_docstrings():
    for path in own_files(".py"):
        source = path.read_text()
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        assert not [token for token in tokens if token.type == tokenize.COMMENT], path
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                assert ast.get_docstring(node) is None, path


def test_other_languages_have_no_comments_either():
    for path in own_files(*BLOCK_COMMENT_LANGUAGES, ".js"):
        code = re.sub(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`", '""', path.read_text())
        code = re.sub(r"/(?![/*])(?:\\.|\[(?:\\.|[^\]\n])*\]|[^/\\\n])+/[gimsuy]*(?=[.,);\s])", '""', code)
        if path.suffix in (".sv", ".vlt"):
            code = re.sub(r"\(\*", "", code)
        assert "/*" not in code, path
        assert not re.search(r"(?<!:)//", code), path
    for path in own_files(".html"):
        assert "<!--" not in path.read_text(), path


def test_makefile_and_settings_have_no_comments():
    for name in ("Makefile", "pyproject.toml", ".env.example", "requirements.in", "requirements-dev.in"):
        assert not re.search(r"^\s*#|\s#\s", (ROOT / name).read_text(), re.MULTILINE), name
