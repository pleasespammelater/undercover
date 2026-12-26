"""The SQLite database. Money is stored in whole cents."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

DEFAULT_DATABASE = Path(__file__).parent / "undercover.db"

SCHEMA = """
DROP TABLE IF EXISTS steps;
DROP TABLE IF EXISTS documents;
DROP TABLE IF EXISTS items;
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS policies;
DROP TABLE IF EXISTS plans;
DROP TABLE IF EXISTS previous_claims;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS handlers;
DROP TABLE IF EXISTS settings;

CREATE TABLE settings (
    payout_approval_limit_cents INTEGER NOT NULL
);

CREATE TABLE handlers (
    handler_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    can_approve_over_limit INTEGER NOT NULL
);

CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    customer_since TEXT NOT NULL
);

CREATE TABLE previous_claims (
    claim_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers,
    filed_on TEXT NOT NULL,
    incident_date TEXT NOT NULL,
    claim_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    outcome TEXT NOT NULL,
    amount_paid_cents INTEGER NOT NULL
);

CREATE TABLE plans (
    plan TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    trip_cancellation_max_cents INTEGER NOT NULL,
    trip_delay_waiting_hours INTEGER NOT NULL,
    trip_delay_max_cents INTEGER NOT NULL,
    baggage_delay_waiting_hours INTEGER NOT NULL,
    baggage_delay_max_cents INTEGER NOT NULL,
    baggage_max_cents INTEGER NOT NULL,
    per_item_limit_cents INTEGER NOT NULL,
    passport_max_cents INTEGER NOT NULL,
    emergency_medical_max_cents INTEGER NOT NULL,
    deductible_cents INTEGER NOT NULL
);

CREATE TABLE policies (
    policy_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers,
    plan TEXT NOT NULL REFERENCES plans,
    add_ons TEXT NOT NULL,
    purchased_on TEXT NOT NULL,
    destination TEXT NOT NULL,
    departs_on TEXT NOT NULL,
    returns_on TEXT NOT NULL,
    trip_cost_cents INTEGER NOT NULL,
    travelers TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY,
    policy_id TEXT NOT NULL REFERENCES policies,
    customer_id TEXT NOT NULL REFERENCES customers,
    claim_type TEXT NOT NULL,
    submitted_on TEXT NOT NULL,
    incident_date TEXT NOT NULL,
    incident_location TEXT NOT NULL,
    summary TEXT NOT NULL,
    story TEXT NOT NULL,
    amount_claimed_cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting',
    decision TEXT,
    payout_cents INTEGER,
    reason TEXT,
    policy_section TEXT,
    decided_at TEXT,
    signed_off_by TEXT REFERENCES handlers,
    signed_off_at TEXT,
    paid_cents INTEGER,
    paid_at TEXT
);

CREATE TABLE items (
    claim_id TEXT NOT NULL REFERENCES claims,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    amount_cents INTEGER NOT NULL
);

CREATE TABLE documents (
    claim_id TEXT NOT NULL REFERENCES claims,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    content TEXT NOT NULL
);

CREATE TABLE steps (
    step_id INTEGER PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def database() -> Path:
    """Return the database file, which the tests point elsewhere."""
    return Path(os.environ.get("UNDERCOVER_DB", DEFAULT_DATABASE))


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open the database for reading."""
    with closing(sqlite3.connect(database(), autocommit=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Open the database for changes that are saved together or not at all."""
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.execute("COMMIT")
