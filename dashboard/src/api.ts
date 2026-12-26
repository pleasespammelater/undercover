import { useCallback, useEffect, useState } from "react";

export type Status =
  "waiting" | "in_progress" | "waiting_for_sign_off" | "decided";
export type DecisionType = "approve" | "decline" | "refer";

export interface ClaimSummary {
  claim_id: string;
  customer_name: string;
  claim_type: string;
  summary: string;
  submitted_on: string;
  amount_claimed: number;
  status: Status;
  decision: DecisionType | null;
  payout: number | null;
  amount_paid: number | null;
}

export interface Claim extends ClaimSummary {
  incident_date: string;
  incident_location: string;
  story: string;
  items: { description: string; category: string; amount: number }[];
  documents: { name: string; type: string; content: string }[];
  reason: string | null;
  policy_section: string | null;
  decided_at: string | null;
  signed_off_by: string | null;
  signed_off_at: string | null;
  paid_at: string | null;
}

export interface Policy {
  policy_id: string;
  plan: {
    name: string;
    trip_cancellation_max: number;
    trip_delay_waiting_hours: number;
    trip_delay_max: number;
    baggage_delay_waiting_hours: number;
    baggage_delay_max: number;
    baggage_max: number;
    per_item_limit: number;
    passport_max: number;
    emergency_medical_max: number;
    deductible: number;
  };
  add_ons: string[];
  purchased_on: string;
  destination: string;
  departs_on: string;
  returns_on: string;
  trip_cost: number;
  travelers: string[];
}

export interface ClaimHistory {
  customer_name: string;
  customer_since: string;
  previous_claims: {
    claim_id: string;
    filed_on: string;
    claim_type: string;
    summary: string;
    outcome: string;
    amount_paid: number;
  }[];
}

export interface Step {
  step_id: number;
  text: string;
  created_at: string;
}

export interface Handler {
  handler_id: string;
  name: string;
}

interface Live<T> {
  data: T | undefined;
  error: string | undefined;
  refresh: () => Promise<void>;
}

const REFRESH_MS = 2000;

export async function request(
  path: string,
  init?: RequestInit,
): Promise<unknown> {
  const response = await fetch(path, init).catch(() => undefined);
  if (!response || response.status >= 500) {
    throw new Error("The backend isn't responding.");
  }
  const body: unknown = await response.json();
  if (!response.ok) throw new Error((body as { detail: string }).detail);
  return body;
}

function useLoad<T>(path: string, live: boolean): Live<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();

  const refresh = useCallback(async () => {
    try {
      setData((await request(path)) as T);
      setError(undefined);
    } catch (reason) {
      setError((reason as Error).message);
    }
  }, [path]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const checking = live || data === undefined;
  useEffect(() => {
    if (!checking) return;
    const check = () => {
      if (!document.hidden) void refresh();
    };
    const timer = setInterval(check, REFRESH_MS);
    document.addEventListener("visibilitychange", check);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, [checking, refresh]);

  return { data, error, refresh };
}

/** Load from the API and check for changes every two seconds while the tab is visible. */
export function useApi<T>(path: string): Live<T> {
  return useLoad(path, true);
}

/** Load from the API once, trying every two seconds until it succeeds. */
export function useApiOnce<T>(path: string): Live<T> {
  return useLoad(path, false);
}
