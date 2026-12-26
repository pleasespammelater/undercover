import json

import pytest

from backend.main import INSTRUCTIONS
from backend.seed import DATA


def test_list_claims_in_queue_order(client):
    claims = client.get("/api/claims").json()
    assert [claim["claim_id"] for claim in claims] == [
        f"CLM-{number}" for number in range(1001, 1026)
    ]
    assert {claim["status"] for claim in claims} == {"waiting"}
    assert claims[0]["customer_name"] == "Maya Patel"
    assert claims[0]["amount_claimed"] == 420


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["story"].startswith("My flight home from Rome")
    assert [item["amount"] for item in claim["items"]] == [245, 95, 80]
    assert len(claim["documents"]) == 4
    assert claim["decision"] is None


def test_get_policy(client):
    policy = client.get("/api/claims/CLM-1001/policy").json()
    assert policy["plan"]["name"] == "UnderCover Premium"
    assert policy["plan"]["trip_delay_max"] == 800
    assert policy["plan"]["trip_delay_waiting_hours"] == 6
    assert policy["travelers"] == ["Maya Patel"]


def test_get_claim_history(client):
    history = client.get("/api/claims/CLM-1001/history").json()
    assert [claim["claim_id"] for claim in history["previous_claims"]] == ["CLM-0412"]
    assert history["previous_claims"][0]["amount_paid"] == 140


def test_claim_history_leaves_out_personal_details(client):
    customer = json.loads((DATA / "customers.json").read_text(encoding="utf-8"))[0]
    text = client.get("/api/claims/CLM-1001/history").text
    assert customer["name"] in text
    for private in [
        customer["email"],
        customer["phone"],
        customer["date_of_birth"],
        *customer["address"].values(),
    ]:
        assert private not in text


@pytest.mark.parametrize("part", ["", "/policy", "/history", "/steps"])
def test_unknown_claim(client, part):
    response = client.get(f"/api/claims/CLM-9999{part}")
    assert response.status_code == 404
    assert response.json() == {"detail": "There is no claim CLM-9999."}


def test_policy_wording(client):
    text = client.get("/api/policy-wording").json()["text"]
    assert text == (DATA / "policy_wording.md").read_text(encoding="utf-8")


def test_instructions(client):
    text = client.get("/api/instructions").json()["text"]
    assert text == INSTRUCTIONS.read_text(encoding="utf-8")
