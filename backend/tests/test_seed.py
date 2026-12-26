import sys
from pathlib import Path

from fastapi.testclient import TestClient

from backend.db import connect
from backend.main import app
from backend.seed import DATA, seed

FILES = {
    "company.json",
    "handlers.json",
    "plans.json",
    "customers.json",
    "policies.json",
    "claims.json",
}


def contents():
    with connect() as connection:
        return list(connection.iterdump())


def test_seeding_again_gives_the_same_result():
    before = contents()
    assert seed() == 25
    assert contents() == before


def test_seed_reads_only_its_named_files():
    opened = []
    sys.addaudithook(
        lambda event, args: opened.append(args[0]) if event == "open" else None
    )
    seed()
    paths = [Path(path) for path in opened if isinstance(path, str | Path)]
    from_data = [path for path in paths if path.is_relative_to(DATA)]
    assert {path.relative_to(DATA).as_posix() for path in from_data} == FILES


def test_backend_loads_the_data_on_first_start_only(monkeypatch, tmp_path):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "new.db"))
    with TestClient(app) as client:
        assert len(client.get("/api/claims").json()) == 25
    with connect() as connection:
        connection.execute("UPDATE claims SET status = 'decided'")
    with TestClient(app) as client:
        assert client.get("/api/claims").json()[0]["status"] == "decided"
