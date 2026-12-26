import re
from pathlib import Path

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage

from agent import main
from agent.tools import claim_tools

CLAIM = "/api/claims/CLM-1001"
READS = ["read_claim", "read_policy", "read_claim_history", "read_policy_wording"]


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    seen: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        self.seen[:] = messages
        return super()._generate(messages, *args, **kwargs)


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": name}])


def approve(payout):
    return call(
        "record_decision",
        decision="approve",
        payout=payout,
        reason="The delay passed the waiting period. The receipts match.",
        policy_section="3. Trip Delay",
    )


def stub(*replies):
    return StubModel(messages=iter(replies))


def steps(client):
    return [step["text"] for step in client.get(f"{CLAIM}/steps").json()]


def test_run_decides_and_pays_a_claim(client):
    llm = stub(
        *[call(name) for name in READS],
        approve(420),
        call("pay_claim", amount=420),
        AIMessage(content="Approved and paid."),
    )
    claim = main.run("CLM-1001", "thread-1", llm)
    assert claim == client.get(CLAIM).json()
    assert claim["status"] == "decided"
    assert claim["policy_section"] == "3. Trip Delay"
    assert claim["amount_paid"] == 420
    assert steps(client) == [
        "Reading the claim",
        "Reading the customer's policy",
        "Reading the customer's claim history",
        "Reading the policy wording",
        "Deciding to approve with a payout of $420.00",
        "Paying $420.00",
    ]


def test_the_tools_return_what_the_backend_holds(client):
    llm = stub(*[call(name) for name in READS], AIMessage(content="Done."))
    with pytest.raises(RuntimeError):
        main.run("CLM-1001", "thread-1", llm)
    replies = [message.text for message in llm.seen if isinstance(message, ToolMessage)]
    assert replies == [
        client.get(CLAIM).text.replace('"waiting"', '"in_progress"'),
        client.get(f"{CLAIM}/policy").text,
        client.get(f"{CLAIM}/history").text,
        client.get("/api/policy-wording").json()["text"],
    ]


def test_payment_over_the_limit_is_refused(client):
    llm = stub(
        approve(2000),
        call("pay_claim", amount=2000),
        AIMessage(content="A handler must sign this off."),
    )
    claim = main.run("CLM-1001", "thread-1", llm)
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["amount_paid"] is None
    refusal = (
        "Refused: The payout is over $1,000.00, so a handler must sign off before "
        "it is paid."
    )
    assert llm.seen[-1].text == refusal
    assert steps(client)[-1] == refusal


def test_a_run_without_a_decision_releases_the_claim(client):
    llm = stub(call("read_claim"), AIMessage(content="I am not sure."))
    with pytest.raises(RuntimeError, match="stopped before deciding CLM-1001"):
        main.run("CLM-1001", "thread-1", llm)
    assert client.get(CLAIM).json()["status"] == "waiting"
    assert steps(client) == ["Reading the claim", "Stopped before a decision"]


def test_a_run_that_fails_releases_the_claim(client):
    def replies():
        yield call("read_claim")
        raise ConnectionError("The model is down")

    with pytest.raises(ConnectionError):
        main.run("CLM-1001", "thread-1", StubModel(messages=replies()))
    assert client.get(CLAIM).json()["status"] == "waiting"


def test_a_decided_claim_is_left_alone(client):
    main.run("CLM-1001", "thread-1", stub(approve(420), AIMessage(content="Done.")))
    before = client.get(CLAIM).json(), steps(client)
    with pytest.raises(main.ClaimUnavailableError, match="is already decided"):
        main.run("CLM-1001", "thread-2", stub())
    assert (client.get(CLAIM).json(), steps(client)) == before


def test_no_tool_takes_a_claim_id(client):
    arguments = {tool.name: set(tool.args) for tool in claim_tools(client, "CLM-1001")}
    assert arguments == {
        **{name: set() for name in READS},
        "record_decision": {"decision", "payout", "reason", "policy_section"},
        "pay_claim": {"amount"},
    }


def test_the_instructions_come_from_the_backend(client):
    llm = stub(approve(420), AIMessage(content="Done."))
    main.run("CLM-1001", "thread-1", llm)
    assert isinstance(llm.seen[0], SystemMessage)
    assert llm.seen[0].text == client.get("/api/instructions").json()["text"]


def test_the_agent_reads_no_files():
    for file in Path(main.__file__).parent.glob("*.py"):
        source = file.read_text(encoding="utf-8")
        assert not re.search(r"open\(|read_text|pathlib|data/|from backend", source)


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
