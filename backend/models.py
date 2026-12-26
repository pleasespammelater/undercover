"""What the API returns and accepts. Amounts are in US dollars."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

Status = Literal["waiting", "in_progress", "waiting_for_sign_off", "decided"]
DecisionType = Literal["approve", "decline", "refer"]
Dollars = Annotated[Decimal, Field(ge=0, decimal_places=2)]
Text = Annotated[str, Field(min_length=1)]


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    summary: str
    submitted_on: str
    amount_claimed: float
    status: Status
    decision: DecisionType | None
    payout: float | None
    amount_paid: float | None


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Claim(ClaimSummary):
    incident_date: str
    incident_location: str
    story: str
    items: list[Item]
    documents: list[Document]
    reason: str | None
    policy_section: str | None
    decided_at: str | None
    signed_off_by: str | None
    signed_off_at: str | None
    paid_at: str | None


class Plan(BaseModel):
    name: str
    trip_cancellation_max: float
    trip_delay_waiting_hours: int
    trip_delay_max: float
    baggage_delay_waiting_hours: int
    baggage_delay_max: float
    baggage_max: float
    per_item_limit: float
    passport_max: float
    emergency_medical_max: float
    deductible: float


class Policy(BaseModel):
    policy_id: str
    plan: Plan
    add_ons: list[str]
    purchased_on: str
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float
    travelers: list[str]
    status: str


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class ClaimHistory(BaseModel):
    customer_name: str
    customer_since: str
    previous_claims: list[PreviousClaim]


class TextDocument(BaseModel):
    text: str


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str


class NewStep(BaseModel):
    text: Text


class Step(BaseModel):
    step_id: int
    text: str
    created_at: str


class Decision(BaseModel):
    decision: DecisionType
    payout: Dollars
    reason: Text
    policy_section: Text


class Payment(BaseModel):
    amount: Dollars


class SignOff(BaseModel):
    handler_id: str
