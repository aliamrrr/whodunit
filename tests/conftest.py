import pytest

from whodunit.composition import Application
from whodunit.settings import load_settings


@pytest.fixture(scope="session")
def app() -> Application:
    return Application(load_settings({"MISTRAL_API_KEY": ""}))


@pytest.fixture(scope="session")
def bench_of(app):
    def build(fault_id: str):
        case = next(case for case in app.shelf.featured if case.fault.id == fault_id)
        return app.workshop.workbench(case.fault, case.scenario)

    return build
