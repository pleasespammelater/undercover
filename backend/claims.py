"""Read claims and the records behind them."""

import json
import sqlite3

from fastapi import HTTPException

from backend.models import (
    Claim,
    ClaimHistory,
    ClaimSummary,
    Document,
    Item,
    Plan,
    Policy,
    PreviousClaim,
)


def list_claims(connection: sqlite3.Connection) -> list[ClaimSummary]:
    rows = connection.execute(
        """SELECT claims.*, customers.name AS customer_name,
        amount_claimed_cents / 100.0 AS amount_claimed,
        payout_cents / 100.0 AS payout, paid_cents / 100.0 AS amount_paid
        FROM claims JOIN customers USING (customer_id)
        ORDER BY claims.rowid"""
    )
    return [ClaimSummary(**row) for row in rows]


def find_claim(connection: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    """Return a claim as it is stored, with its money in cents."""
    row = connection.execute(
        "SELECT * FROM claims WHERE claim_id = ?", [claim_id]
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no claim {claim_id}.")
    return row


def get_claim(connection: sqlite3.Connection, claim_id: str) -> Claim:
    find_claim(connection, claim_id)
    row = connection.execute(
        """SELECT claims.*, customers.name AS customer_name,
        handlers.name AS handler_name,
        amount_claimed_cents / 100.0 AS amount_claimed,
        payout_cents / 100.0 AS payout, paid_cents / 100.0 AS amount_paid
        FROM claims JOIN customers USING (customer_id)
        LEFT JOIN handlers ON handler_id = signed_off_by
        WHERE claim_id = ?""",
        [claim_id],
    ).fetchone()
    items = connection.execute(
        """SELECT description, category, amount_cents / 100.0 AS amount
        FROM items WHERE claim_id = ? ORDER BY rowid""",
        [claim_id],
    )
    documents = connection.execute(
        "SELECT name, type, content FROM documents WHERE claim_id = ? ORDER BY rowid",
        [claim_id],
    )
    return Claim(
        **{
            **row,
            "signed_off_by": row["handler_name"],
            "items": [Item(**item) for item in items],
            "documents": [Document(**document) for document in documents],
        }
    )


def get_policy(connection: sqlite3.Connection, claim_id: str) -> Policy:
    claim = find_claim(connection, claim_id)
    row = connection.execute(
        """SELECT *, trip_cost_cents / 100.0 AS trip_cost
        FROM policies WHERE policy_id = ?""",
        [claim["policy_id"]],
    ).fetchone()
    plan = connection.execute(
        """SELECT name, trip_delay_waiting_hours, baggage_delay_waiting_hours,
        trip_cancellation_max_cents / 100.0 AS trip_cancellation_max,
        trip_delay_max_cents / 100.0 AS trip_delay_max,
        baggage_delay_max_cents / 100.0 AS baggage_delay_max,
        baggage_max_cents / 100.0 AS baggage_max,
        per_item_limit_cents / 100.0 AS per_item_limit,
        passport_max_cents / 100.0 AS passport_max,
        emergency_medical_max_cents / 100.0 AS emergency_medical_max,
        deductible_cents / 100.0 AS deductible
        FROM plans WHERE plan = ?""",
        [row["plan"]],
    ).fetchone()
    return Policy(
        **{
            **row,
            "plan": Plan(**plan),
            "add_ons": json.loads(row["add_ons"]),
            "travelers": json.loads(row["travelers"]),
        }
    )


def get_claim_history(connection: sqlite3.Connection, claim_id: str) -> ClaimHistory:
    claim = find_claim(connection, claim_id)
    customer = connection.execute(
        "SELECT * FROM customers WHERE customer_id = ?", [claim["customer_id"]]
    ).fetchone()
    previous_claims = connection.execute(
        """SELECT *, amount_paid_cents / 100.0 AS amount_paid
        FROM previous_claims WHERE customer_id = ? ORDER BY filed_on""",
        [customer["customer_id"]],
    )
    return ClaimHistory(
        customer_name=customer["name"],
        customer_since=customer["customer_since"],
        previous_claims=[PreviousClaim(**row) for row in previous_claims],
    )
