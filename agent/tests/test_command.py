import httpx
import pytest

import agent.__main__ as command
from agent import main


@pytest.fixture
def run_command(monkeypatch, capsys):
    """Run the agent's command with a stand-in for its run on each claim."""
    monkeypatch.setattr(command, "backend", main.backend)

    def send(run, *claim_ids):
        monkeypatch.setattr(command, "run", run)
        monkeypatch.setattr("sys.argv", ["agent", *claim_ids])
        try:
            command.main()
        except SystemExit as stop:
            return stop.code, capsys.readouterr().out.splitlines()
        return 0, capsys.readouterr().out.splitlines()

    return send


def decided(decision="approve", payout=420, amount_paid=None, status="decided"):
    return {
        "decision": decision,
        "payout": payout,
        "amount_paid": amount_paid,
        "status": status,
    }


def test_works_the_waiting_claims_in_order(client, run_command):
    client.post("/api/claims/CLM-1002/start")
    code, lines = run_command(lambda claim_id, thread_id: decided(amount_paid=420))
    assert code == 0
    assert len(lines) == 24
    assert lines[:2] == [
        "CLM-1001: approve, payout $420.00, paid",
        "CLM-1003: approve, payout $420.00, paid",
    ]


def test_carries_on_after_a_failed_claim(run_command):
    def run(claim_id, thread_id):
        if claim_id == "CLM-1001":
            raise RuntimeError("The model is down")
        return decided(payout=2000, status="waiting_for_sign_off")

    code, lines = run_command(run, "CLM-1001", "CLM-1003")
    assert code == 1
    assert lines == [
        "CLM-1001: failed. The model is down",
        "CLM-1003: approve, payout $2,000.00, waiting for sign-off",
    ]


def test_says_when_a_claim_cannot_be_started(client, run_command):
    client.post("/api/claims/CLM-1001/start")
    code, lines = run_command(main.run, "CLM-1001", "CLM-9999")
    assert (code, lines) == (
        1,
        ["CLM-1001 is already in progress.", "There is no claim CLM-9999."],
    )


def test_keeps_a_long_error_short(run_command):
    def run(claim_id, thread_id):
        raise RuntimeError("Rate limit exceeded. " * 100)

    _, lines = run_command(run, "CLM-1001")
    assert len(lines) == 1
    assert len(lines[0]) < 300


def test_works_one_claim(run_command):
    code, lines = run_command(lambda *ids: decided("decline", 0), "CLM-1013")
    assert (code, lines) == (0, ["CLM-1013: decline, payout $0.00, not paid"])


def test_says_when_the_backend_is_down(monkeypatch, run_command):
    def refuse(request):
        raise httpx.ConnectError("refused")

    down = httpx.Client(
        base_url="http://backend", transport=httpx.MockTransport(refuse)
    )
    monkeypatch.setattr(command, "backend", lambda: down)
    code, _ = run_command(lambda *ids: decided())
    assert "The backend isn't running" in code


def test_says_when_nothing_is_waiting(client, run_command):
    for number in range(1001, 1026):
        client.post(f"/api/claims/CLM-{number}/start")
    assert run_command(lambda *ids: decided()) == (0, ["No claims are waiting."])
