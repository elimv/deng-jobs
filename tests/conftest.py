import pytest


@pytest.fixture(autouse=True)
def configure_environment(monkeypatch):
    monkeypatch.setenv("CONFIG_ENV", "dev")
