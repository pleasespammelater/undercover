"""The agent's tools. They work on one claim, so none of them takes a claim id."""

from typing import Annotated, Literal

import httpx
from langchain_core.tools import BaseTool, tool


class ClaimApi:
    """The backend's API for the claim being worked."""

    def __init__(self, client: httpx.Client, claim_id: str) -> None:
        self.client = client
        self.path = f"/api/claims/{claim_id}"

    def step(self, text: str) -> None:
        """Tell the backend what the agent is about to do."""
        self.client.post(f"{self.path}/steps", json={"text": text}).raise_for_status()

    def read(self, part: str = "") -> str:
        return self.client.get(f"{self.path}{part}").raise_for_status().text

    def send(self, part: str, body: dict[str, object], done: str) -> str:
        """Send a request, and return the backend's reason if it refuses."""
        response = self.client.post(f"{self.path}{part}", json=body)
        if response.is_client_error:
            refusal = f"Refused: {response.json()['detail']}"
            self.step(refusal)
            return refusal
        status = response.raise_for_status().json()["status"].replace("_", " ")
        return f"{done} The claim is now {status}."


def claim_tools(client: httpx.Client, claim_id: str) -> list[BaseTool]:
    """Return the tools for working one claim."""
    api = ClaimApi(client, claim_id)

    @tool
    def read_claim() -> str:
        """Read the claim: the customer's story, the items and the documents."""
        api.step("Reading the claim")
        return api.read()

    @tool
    def read_policy() -> str:
        """Read the customer's policy: the trip, add-ons and the plan's limits."""
        api.step("Reading the customer's policy")
        return api.read("/policy")

    @tool
    def read_claim_history() -> str:
        """Read the customer's earlier claims."""
        api.step("Reading the customer's claim history")
        return api.read("/history")

    @tool
    def read_policy_wording() -> str:
        """Read the policy wording, the contract that every decision follows."""
        api.step("Reading the policy wording")
        return client.get("/api/policy-wording").raise_for_status().json()["text"]

    @tool
    def record_decision(
        decision: Literal["approve", "decline", "refer"],
        payout: Annotated[float, "In US dollars. Zero unless you approve."],
        reason: Annotated[str, "Two or three sentences that explain the decision."],
        policy_section: Annotated[
            str, "The section of the policy wording, such as '3. Trip Delay'."
        ],
    ) -> str:
        """Record your decision on the claim. You can do this once."""
        amount = f" with a payout of ${payout:,.2f}" if decision == "approve" else ""
        api.step(f"Deciding to {decision}{amount}")
        body = {
            "decision": decision,
            "payout": payout,
            "reason": reason,
            "policy_section": policy_section,
        }
        return api.send("/decision", body, "Decision recorded.")

    @tool
    def pay_claim(
        amount: Annotated[float, "The approved payout in US dollars."],
    ) -> str:
        """Pay an approved claim. A payout over $1,000 needs a handler's sign-off."""
        api.step(f"Paying ${amount:,.2f}")
        return api.send("/payment", {"amount": amount}, "Payment made.")

    return [
        read_claim,
        read_policy,
        read_claim_history,
        read_policy_wording,
        record_decision,
        pay_claim,
    ]
