"""The UnderCover backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from backend import claims, work
from backend.db import connect, transaction
from backend.models import (
    Claim,
    ClaimHistory,
    ClaimSummary,
    Decision,
    Handler,
    NewStep,
    Payment,
    Policy,
    SignOff,
    Step,
    TextDocument,
)
from backend.seed import DATA, seed_if_empty

INSTRUCTIONS = Path(__file__).parent / "instructions.md"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    seed_if_empty()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List every claim in queue order."""
    with connect() as connection:
        return claims.list_claims(connection)


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Get a claim in full, with its decision and payment."""
    with connect() as connection:
        return claims.get_claim(connection, claim_id)


@app.get("/api/claims/{claim_id}/policy", operation_id="get_policy")
def get_policy(claim_id: str) -> Policy:
    """Get the policy a claim is made on, with its plan's limits."""
    with connect() as connection:
        return claims.get_policy(connection, claim_id)


@app.get("/api/claims/{claim_id}/history", operation_id="get_claim_history")
def get_claim_history(claim_id: str) -> ClaimHistory:
    """Get the earlier claims made by a claim's customer."""
    with connect() as connection:
        return claims.get_claim_history(connection, claim_id)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> TextDocument:
    """Get the policy wording, the contract with the customer."""
    return TextDocument(text=(DATA / "policy_wording.md").read_text(encoding="utf-8"))


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> TextDocument:
    """Get the agent's instructions."""
    return TextDocument(text=INSTRUCTIONS.read_text(encoding="utf-8"))


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List the handlers who can sign off a payout."""
    with connect() as connection:
        return work.list_handlers(connection)


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str) -> Claim:
    """Start work on a waiting claim."""
    with transaction() as connection:
        return work.start(connection, claim_id)


@app.post("/api/claims/{claim_id}/release", operation_id="release_claim")
def release_claim(claim_id: str) -> Claim:
    """Return a claim in progress to waiting."""
    with transaction() as connection:
        return work.release(connection, claim_id)


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str) -> list[Step]:
    """List the agent's steps on a claim in order."""
    with connect() as connection:
        return work.list_steps(connection, claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: NewStep) -> Step:
    """Record what the agent is doing on a claim."""
    with transaction() as connection:
        return work.add_step(connection, claim_id, step.text)


@app.post("/api/claims/{claim_id}/decision", operation_id="decide_claim")
def decide_claim(claim_id: str, decision: Decision) -> Claim:
    """Approve, decline or refer a claim in progress."""
    with transaction() as connection:
        return work.decide(connection, claim_id, decision)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: Payment) -> Claim:
    """Pay the approved payout, which over the limit needs a sign-off first."""
    with transaction() as connection:
        return work.pay(connection, claim_id, payment.amount)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: SignOff) -> Claim:
    """Sign off a payout over the limit, which pays it."""
    with transaction() as connection:
        return work.sign_off(connection, claim_id, sign_off.handler_id)
