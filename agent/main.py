"""The UnderCover Agent."""

import os
from typing import Any

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from agent.tools import claim_tools

load_dotenv(override=True)

BACKEND_URL = "http://127.0.0.1:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
MAX_GRAPH_STEPS = 40
# OpenRouter reserves credit for the most a reply could cost, so keep this modest.
MAX_REPLY_TOKENS = 8_000
# Enough to wait out a limit on requests per minute, which new accounts have.
MAX_RETRIES = 12


class ClaimUnavailableError(Exception):
    """The claim can't be started, such as when it is already decided."""


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=10)


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
        max_completion_tokens=MAX_REPLY_TOKENS,
        max_retries=MAX_RETRIES,
    )


def run(
    claim_id: str, thread_id: str, llm: BaseChatModel | None = None
) -> dict[str, Any]:
    """Work one claim and return it with the agent's decision."""
    path = f"/api/claims/{claim_id}"
    with backend() as client:
        started = client.post(f"{path}/start")
        if started.is_client_error:
            raise ClaimUnavailableError(started.json()["detail"])
        started.raise_for_status()
        try:
            instructions = client.get("/api/instructions").raise_for_status()
            agent = create_agent(
                llm or model(),
                tools=claim_tools(client, claim_id),
                system_prompt=instructions.json()["text"],
            )
            agent.invoke(
                {"messages": [{"role": "user", "content": f"Work claim {claim_id}."}]},
                config={
                    "configurable": {"thread_id": thread_id},
                    "recursion_limit": MAX_GRAPH_STEPS,
                },
            )
        finally:
            claim = client.get(path).raise_for_status().json()
            if claim["status"] == "in_progress":
                stopped = {"text": "Stopped before a decision"}
                client.post(f"{path}/steps", json=stopped).raise_for_status()
                client.post(f"{path}/release").raise_for_status()
    if claim["decision"] is None:
        raise RuntimeError(f"The agent stopped before deciding {claim_id}.")
    return claim
