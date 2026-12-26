"""The UnderCover backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from backend import claims
from backend.db import connect
from backend.models import Claim, ClaimHistory, ClaimSummary, Policy, TextDocument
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
