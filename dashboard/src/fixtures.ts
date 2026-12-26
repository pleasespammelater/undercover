import { vi } from "vitest";
import type { Claim, ClaimHistory, Policy } from "./api";

export const claim: Claim = {
  claim_id: "CLM-1001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  summary: "Flight home canceled by the airline",
  submitted_on: "2026-06-24",
  amount_claimed: 1250,
  status: "waiting",
  decision: null,
  payout: null,
  amount_paid: null,
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  story: "My flight home from Rome was canceled.",
  items: [
    { description: "Airport hotel", category: "accommodation", amount: 1200 },
    { description: "Dinner", category: "meals", amount: 50 },
  ],
  documents: [
    { name: "Hotel receipt", type: "receipt", content: "Total: $1,200.00." },
  ],
  reason: null,
  policy_section: null,
  decided_at: null,
  signed_off_by: null,
  signed_off_at: null,
  paid_at: null,
};

export const approved: Claim = {
  ...claim,
  status: "waiting_for_sign_off",
  decision: "approve",
  payout: 1250,
  reason: "The delay passed the waiting period. The receipts match.",
  policy_section: "3. Trip Delay",
  decided_at: "2026-07-01T12:00:00+00:00",
};

export const signedOff: Claim = {
  ...approved,
  status: "decided",
  amount_paid: 1250,
  paid_at: "2026-07-01T13:00:00+00:00",
  signed_off_by: "Dana Whitfield",
  signed_off_at: "2026-07-01T13:00:00+00:00",
};

export const policy: Policy = {
  policy_id: "POL-2001",
  plan: {
    name: "UnderCover Premium",
    trip_cancellation_max: 5000,
    trip_delay_waiting_hours: 6,
    trip_delay_max: 800,
    baggage_delay_waiting_hours: 12,
    baggage_delay_max: 300,
    baggage_max: 1500,
    per_item_limit: 300,
    passport_max: 250,
    emergency_medical_max: 100000,
    deductible: 50,
  },
  add_ons: ["electronics_plus"],
  purchased_on: "2026-04-22",
  destination: "Rome, Italy",
  departs_on: "2026-06-10",
  returns_on: "2026-06-18",
  trip_cost: 3100,
  travelers: ["Maya Patel"],
};

export const history: ClaimHistory = {
  customer_name: "Maya Patel",
  customer_since: "2023-04-11",
  previous_claims: [
    {
      claim_id: "CLM-0412",
      filed_on: "2024-08-19",
      claim_type: "baggage_delay",
      summary: "Checked bag arrived 30 hours late",
      outcome: "approved",
      amount_paid: 140,
    },
  ],
};

/** What the stand-in backend replies to each path. Tests can change it. */
export type Replies = Record<string, unknown>;

export const claimReplies = (current: Claim): Replies => ({
  "/api/claims/CLM-1001": current,
  "/api/claims/CLM-1001/policy": policy,
  "/api/claims/CLM-1001/history": history,
  "/api/claims/CLM-1001/steps": [],
  "/api/handlers": [{ handler_id: "HND-01", name: "Dana Whitfield" }],
});

/** Stand in for the backend. A path with no reply is a claim it doesn't know. */
export function stubBackend(replies: Replies) {
  const backend = vi.fn((path: string, init?: RequestInit) => {
    const reply = replies[init?.method ? `${init.method} ${path}` : path];
    if (reply instanceof Response) return Promise.resolve(reply.clone());
    return Promise.resolve(
      reply === undefined
        ? Response.json(
            { detail: "There is no claim CLM-1001." },
            { status: 404 },
          )
        : Response.json(reply),
    );
  });
  vi.stubGlobal("fetch", backend);
  return backend;
}
