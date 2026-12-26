import pytest
from fastapi.testclient import TestClient

from agent import main
from backend.main import app
from backend.seed import seed


@pytest.fixture(autouse=True)
def database(monkeypatch, tmp_path):
    """Give each test its own freshly loaded database, reached through the API."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "test.db"))
    seed()
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))


@pytest.fixture
def client():
    return TestClient(app)
