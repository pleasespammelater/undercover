"""Work every waiting claim in queue order, or only the claims named.

uv run -m agent
uv run -m agent CLM-1001
"""

import sys
from textwrap import shorten
from typing import Any
from uuid import uuid4

import httpx

from agent.main import ClaimUnavailableError, backend, run


def outcome(claim: dict[str, Any]) -> str:
    if claim["amount_paid"] is not None:
        payment = "paid"
    elif claim["status"] == "waiting_for_sign_off":
        payment = "waiting for sign-off"
    else:
        payment = "not paid"
    return f"{claim['decision']}, payout ${claim['payout']:,.2f}, {payment}"


def work(claim_id: str) -> bool:
    """Work a claim, print how it went and return whether it was decided."""
    try:
        claim = run(claim_id, str(uuid4()))
    except ClaimUnavailableError as error:
        print(error, flush=True)
        return False
    except Exception as error:  # One failed claim must not stop the queue.
        print(f"{claim_id}: failed. {shorten(str(error), 250)}", flush=True)
        return False
    print(f"{claim_id}: {outcome(claim)}", flush=True)
    return True


def main() -> None:
    try:
        with backend() as client:
            claims = client.get("/api/claims").raise_for_status().json()
    except httpx.ConnectError:
        sys.exit("The backend isn't running. Start it with: npm run dev")
    waiting = [claim["claim_id"] for claim in claims if claim["status"] == "waiting"]
    claim_ids = sys.argv[1:] or waiting
    if not claim_ids:
        print("No claims are waiting.")
    if not all([work(claim_id) for claim_id in claim_ids]):
        sys.exit(1)


if __name__ == "__main__":
    main()
