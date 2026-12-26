from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.db import connect

CLAIM = "/api/claims/CLM-1001"


def decision(kind="approve", payout=420.0):
    return {
        "decision": kind,
        "payout": payout,
        "reason": "The delay passed the waiting period. The receipts match.",
        "policy_section": "3. Trip Delay",
    }


@pytest.fixture
def post(client):
    """Send a request about CLM-1001 and return its status code and reply."""

    def send(action, body=None):
        response = client.post(f"{CLAIM}/{action}", json=body)
        return response.status_code, response.json()

    return send


@pytest.fixture
def decide(post):
    """Start CLM-1001 and decide it."""

    def send(kind="approve", payout=420.0):
        post("start")
        return post("decision", decision(kind, payout))

    return send


def refused(reason):
    return 409, {"detail": reason}


def test_approval_at_the_limit_is_decided_and_paid(post, decide):
    status, claim = decide(payout=1000.00)
    assert status == 200
    assert claim["status"] == "decided"
    assert claim["payout"] == 1000
    assert claim["amount_paid"] is None
    status, claim = post("payment", {"amount": 1000.00})
    assert status == 200
    assert claim["amount_paid"] == 1000
    assert claim["paid_at"]


def test_approval_over_the_limit_waits_for_sign_off(post, decide):
    _, claim = decide(payout=1000.01)
    assert claim["status"] == "waiting_for_sign_off"
    assert post("payment", {"amount": 1000.01}) == refused(
        "The payout is over $1,000.00, so a handler must sign off before it is paid."
    )


def test_blocked_payment_records_nothing(client, post, decide):
    decide(payout=2000)
    post("payment", {"amount": 2000})
    claim = client.get(CLAIM).json()
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["amount_paid"] is None
    assert claim["paid_at"] is None


def test_sign_off_records_the_handler_and_pays(post, decide):
    decide(payout=2000)
    status, claim = post("sign-off", {"handler_id": "HND-02"})
    assert status == 200
    assert claim["status"] == "decided"
    assert claim["signed_off_by"] == "Marcus Oyelaran"
    assert claim["signed_off_at"]
    assert claim["amount_paid"] == 2000


def test_sign_off_happens_once(post, decide):
    decide(payout=2000)
    post("sign-off", {"handler_id": "HND-02"})
    not_waiting = refused("CLM-1001 is not waiting for sign-off.")
    assert post("sign-off", {"handler_id": "HND-01"}) == not_waiting
    assert post("payment", {"amount": 2000}) == refused("CLM-1001 is already paid.")


def test_sign_off_needs_a_claim_that_is_waiting_for_it(post, decide):
    not_waiting = refused("CLM-1001 is not waiting for sign-off.")
    assert post("sign-off", {"handler_id": "HND-01"}) == not_waiting
    decide(payout=420)
    assert post("sign-off", {"handler_id": "HND-01"}) == not_waiting


def test_sign_off_needs_a_handler_who_can_sign_off(client, post, decide):
    decide(payout=2000)
    with connect() as connection:
        connection.execute(
            "UPDATE handlers SET can_approve_over_limit = 0 WHERE handler_id = 'HND-03'"
        )
    handlers = client.get("/api/handlers").json()
    assert [handler["name"] for handler in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
    ]
    for handler_id in ["HND-99", "HND-03"]:
        assert post("sign-off", {"handler_id": handler_id}) == refused(
            f"{handler_id} is not a handler who can sign off a payout."
        )
    assert client.get(CLAIM).json()["status"] == "waiting_for_sign_off"


@pytest.mark.parametrize("amount", [419.99, 420.01, 0])
def test_payment_must_match_the_payout(post, decide, amount):
    decide(payout=420)
    assert post("payment", {"amount": amount}) == refused(
        "The payment must match the approved payout of $420.00."
    )


def test_payment_happens_once(client, decide):
    decide(payout=420)
    with ThreadPoolExecutor(4) as pool:
        replies = pool.map(
            lambda _: client.post(f"{CLAIM}/payment", json={"amount": 420}), range(4)
        )
        assert sorted(reply.status_code for reply in replies) == [200, 409, 409, 409]


@pytest.mark.parametrize("kind", ["decline", "refer"])
def test_only_an_approved_claim_is_paid(post, decide, kind):
    not_approved = refused("CLM-1001 is not approved, so it can't be paid.")
    assert post("payment", {"amount": 420}) == not_approved
    status, claim = decide(kind, 0)
    assert status == 200
    assert claim["status"] == "decided"
    assert post("payment", {"amount": 0}) == not_approved


def test_a_claim_is_started_once(post, decide):
    assert post("start")[1]["status"] == "in_progress"
    assert post("start") == refused("CLM-1001 is already in progress.")
    decide()
    assert post("start") == refused("CLM-1001 is already decided.")


def test_release_returns_a_claim_to_waiting_and_keeps_its_steps(client, post):
    assert post("release") == refused(
        "CLM-1001 is not in progress, so it can't be released."
    )
    post("start")
    post("steps", {"text": "Reading the claim"})
    post("steps", {"text": "Reading the policy"})
    assert post("release")[1]["status"] == "waiting"
    steps = client.get(f"{CLAIM}/steps").json()
    assert [step["text"] for step in steps] == [
        "Reading the claim",
        "Reading the policy",
    ]
    assert client.get("/api/claims/CLM-1002/steps").json() == []


def test_a_claim_is_decided_once_and_only_in_progress(post, decide):
    not_in_progress = refused("CLM-1001 is not in progress, so it can't be decided.")
    assert post("decision", decision()) == not_in_progress
    decide()
    assert post("decision", decision("decline", 0)) == not_in_progress


def test_payout_must_fit_the_decision(client, decide):
    assert decide("approve", 0) == refused(
        "An approved claim needs a payout above zero."
    )
    for kind in ["decline", "refer"]:
        assert decide(kind, 10) == refused(
            "A claim that is declined or referred must have a payout of zero."
        )
    assert client.get(CLAIM).json()["status"] == "in_progress"


@pytest.mark.parametrize("payout", [-1, 10.005])
def test_payout_must_be_an_amount_of_money(decide, payout):
    assert decide(payout=payout)[0] == 422
