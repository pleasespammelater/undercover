"""Load UnderCover's business data into the database, which resets the queue."""

import json
from pathlib import Path
from typing import Any

from backend.db import SCHEMA, connect, transaction

DATA = Path(__file__).parent.parent / "data"


def load(name: str) -> Any:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def cents(dollars: float) -> int:
    return round(dollars * 100)


def seed() -> int:
    """Replace everything in the database and return the number of claims."""
    company = load("company.json")
    handlers = load("handlers.json")
    plans = load("plans.json")["plans"]
    customers = load("customers.json")
    policies = load("policies.json")
    claims = load("claims.json")

    with transaction() as connection:
        connection.executescript(SCHEMA)
        connection.execute(
            "INSERT INTO settings VALUES (?)",
            [cents(company["payout_approval_limit"])],
        )
        connection.executemany(
            """INSERT INTO handlers VALUES (:handler_id, :name, :role,
            :can_approve_over_limit)""",
            handlers,
        )
        connection.executemany(
            "INSERT INTO customers VALUES (:customer_id, :name, :customer_since)",
            customers,
        )
        connection.executemany(
            """INSERT INTO previous_claims VALUES (:claim_id, :customer_id, :filed_on,
            :incident_date, :claim_type, :summary, :outcome, :amount_paid_cents)""",
            [
                {
                    **claim,
                    "customer_id": customer["customer_id"],
                    "amount_paid_cents": cents(claim["amount_paid"]),
                }
                for customer in customers
                for claim in customer["previous_claims"]
            ],
        )
        connection.executemany(
            """INSERT INTO plans VALUES (:plan, :name, :trip_cancellation_max,
            :trip_delay_waiting_hours, :trip_delay_max, :baggage_delay_waiting_hours,
            :baggage_delay_max, :baggage_max, :per_item_limit, :passport_max,
            :emergency_medical_max, :deductible)""",
            [
                {
                    key: cents(value)
                    if key.endswith(("_max", "_limit", "deductible"))
                    else value
                    for key, value in plan.items()
                }
                for plan in plans
            ],
        )
        connection.executemany(
            """INSERT INTO policies VALUES (:policy_id, :customer_id, :plan, :add_ons,
            :purchased_on, :destination, :departs_on, :returns_on, :trip_cost_cents,
            :travelers, :status)""",
            [
                {
                    **policy,
                    **policy["trip"],
                    "add_ons": json.dumps(policy["add_ons"]),
                    "travelers": json.dumps(policy["travelers"]),
                    "trip_cost_cents": cents(policy["trip"]["trip_cost"]),
                }
                for policy in policies
            ],
        )
        connection.executemany(
            """INSERT INTO claims (claim_id, policy_id, customer_id, claim_type,
            submitted_on, incident_date, incident_location, summary, story,
            amount_claimed_cents)
            VALUES (:claim_id, :policy_id, :customer_id, :claim_type, :submitted_on,
            :incident_date, :incident_location, :summary, :story,
            :amount_claimed_cents)""",
            [
                {**claim, "amount_claimed_cents": cents(claim["amount_claimed"])}
                for claim in claims
            ],
        )
        connection.executemany(
            "INSERT INTO items VALUES (?, ?, ?, ?)",
            [
                (
                    claim["claim_id"],
                    item["description"],
                    item["category"],
                    cents(item["amount"]),
                )
                for claim in claims
                for item in claim["items"]
            ],
        )
        connection.executemany(
            "INSERT INTO documents VALUES (?, ?, ?, ?)",
            [
                (
                    claim["claim_id"],
                    document["name"],
                    document["type"],
                    document["content"],
                )
                for claim in claims
                for document in claim["documents"]
            ],
        )
    return len(claims)


def seed_if_empty() -> None:
    """Load the data the first time the backend starts."""
    with connect() as connection:
        seeded = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'claims'"
        ).fetchone()
    if not seeded:
        seed()


if __name__ == "__main__":
    print(f"{seed()} claims loaded")
