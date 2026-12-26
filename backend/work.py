"""Work on claims, and the rules it follows.

Call the functions that change a claim inside a transaction, so nothing else can
change the claim between the check and the update.
"""

import sqlite3
from datetime import UTC, datetime
from decimal import Decimal
from typing import NoReturn

from fastapi import HTTPException

from backend.claims import find_claim, get_claim
from backend.models import Claim, Decision, Handler, Step

STATUS_LABELS = {
    "in_progress": "in progress",
    "waiting_for_sign_off": "waiting for sign-off",
    "decided": "decided",
}


def refuse(reason: str) -> NoReturn:
    raise HTTPException(409, reason)


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def dollars(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def start(connection: sqlite3.Connection, claim_id: str) -> Claim:
    status = find_claim(connection, claim_id)["status"]
    if status != "waiting":
        refuse(f"{claim_id} is already {STATUS_LABELS[status]}.")
    connection.execute(
        "UPDATE claims SET status = 'in_progress' WHERE claim_id = ?", [claim_id]
    )
    return get_claim(connection, claim_id)


def release(connection: sqlite3.Connection, claim_id: str) -> Claim:
    if find_claim(connection, claim_id)["status"] != "in_progress":
        refuse(f"{claim_id} is not in progress, so it can't be released.")
    connection.execute(
        "UPDATE claims SET status = 'waiting' WHERE claim_id = ?", [claim_id]
    )
    return get_claim(connection, claim_id)


def list_steps(connection: sqlite3.Connection, claim_id: str) -> list[Step]:
    find_claim(connection, claim_id)
    rows = connection.execute(
        "SELECT * FROM steps WHERE claim_id = ? ORDER BY step_id", [claim_id]
    )
    return [Step(**row) for row in rows]


def add_step(connection: sqlite3.Connection, claim_id: str, text: str) -> Step:
    find_claim(connection, claim_id)
    row = connection.execute(
        """INSERT INTO steps (claim_id, text, created_at) VALUES (?, ?, ?)
        RETURNING *""",
        [claim_id, text, now()],
    ).fetchone()
    return Step(**row)


def decide(connection: sqlite3.Connection, claim_id: str, decision: Decision) -> Claim:
    if find_claim(connection, claim_id)["status"] != "in_progress":
        refuse(f"{claim_id} is not in progress, so it can't be decided.")
    payout_cents = int(decision.payout * 100)
    if decision.decision == "approve" and payout_cents == 0:
        refuse("An approved claim needs a payout above zero.")
    if decision.decision != "approve" and payout_cents > 0:
        refuse("A claim that is declined or referred must have a payout of zero.")
    status = "waiting_for_sign_off" if payout_cents > limit(connection) else "decided"
    connection.execute(
        """UPDATE claims SET status = ?, decision = ?, payout_cents = ?, reason = ?,
        policy_section = ?, decided_at = ? WHERE claim_id = ?""",
        [
            status,
            decision.decision,
            payout_cents,
            decision.reason,
            decision.policy_section,
            now(),
            claim_id,
        ],
    )
    return get_claim(connection, claim_id)


def pay(connection: sqlite3.Connection, claim_id: str, amount: Decimal) -> Claim:
    claim = find_claim(connection, claim_id)
    if claim["decision"] != "approve":
        refuse(f"{claim_id} is not approved, so it can't be paid.")
    if claim["status"] == "waiting_for_sign_off":
        refuse(
            f"The payout is over {dollars(limit(connection))}, so a handler must "
            "sign off before it is paid."
        )
    if claim["paid_cents"] is not None:
        refuse(f"{claim_id} is already paid.")
    if amount * 100 != claim["payout_cents"]:
        refuse(
            "The payment must match the approved payout of "
            f"{dollars(claim['payout_cents'])}."
        )
    record_payment(connection, claim_id)
    return get_claim(connection, claim_id)


def sign_off(connection: sqlite3.Connection, claim_id: str, handler_id: str) -> Claim:
    if find_claim(connection, claim_id)["status"] != "waiting_for_sign_off":
        refuse(f"{claim_id} is not waiting for sign-off.")
    if handler_id not in {handler.handler_id for handler in list_handlers(connection)}:
        refuse(f"{handler_id} is not a handler who can sign off a payout.")
    connection.execute(
        """UPDATE claims SET status = 'decided', signed_off_by = ?, signed_off_at = ?
        WHERE claim_id = ?""",
        [handler_id, now(), claim_id],
    )
    record_payment(connection, claim_id)
    return get_claim(connection, claim_id)


def list_handlers(connection: sqlite3.Connection) -> list[Handler]:
    rows = connection.execute("SELECT * FROM handlers WHERE can_approve_over_limit")
    return [Handler(**row) for row in rows]


def limit(connection: sqlite3.Connection) -> int:
    """Return the payout limit in cents. A payout above it needs a sign-off."""
    row = connection.execute("SELECT * FROM settings").fetchone()
    return row["payout_approval_limit_cents"]


def record_payment(connection: sqlite3.Connection, claim_id: str) -> None:
    connection.execute(
        "UPDATE claims SET paid_cents = payout_cents, paid_at = ? WHERE claim_id = ?",
        [now(), claim_id],
    )
