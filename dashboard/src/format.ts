import type { DecisionType, Status } from "./api";

export const STATUS_LABELS: Record<Status, string> = {
  waiting: "Waiting",
  in_progress: "In progress",
  waiting_for_sign_off: "Waiting for sign-off",
  decided: "Decided",
};

export const DECISION_LABELS: Record<DecisionType, string> = {
  approve: "Approved",
  decline: "Declined",
  refer: "Referred",
};

const dollars = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});
const day = new Intl.DateTimeFormat("en-US", {
  dateStyle: "long",
  timeZone: "UTC",
});
const moment = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});
const timeOfDay = new Intl.DateTimeFormat("en-US", { timeStyle: "medium" });

export const money = (amount: number) => dollars.format(amount);

/** Format a date such as 2026-06-18, which has no time zone. */
export const date = (value: string) => day.format(new Date(value));

/** Format a date and time in the reader's time zone. */
export const time = (value: string) => moment.format(new Date(value));

export const clock = (value: string) => timeOfDay.format(new Date(value));

/** Turn a name in the data, such as trip_delay, into a label. */
export function label(name: string): string {
  const words = name.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}
