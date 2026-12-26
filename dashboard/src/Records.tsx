import type { Claim, ClaimHistory, Policy } from "./api";
import { date, label, money } from "./format";
import { Panel } from "./parts";

export function StoryPanel({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <Panel title="The customer's story">
      <blockquote className="story">{claim.story}</blockquote>
    </Panel>
  );
}

export function ItemsPanel({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <Panel title="Items claimed">
      <ul className="lines">
        {claim.items.map((item) => (
          <li key={item.description}>
            <span>{item.description}</span>
            <span className="mono">{money(item.amount)}</span>
          </li>
        ))}
        <li className="total">
          <span>Total claimed</span>
          <span className="mono">{money(claim.amount_claimed)}</span>
        </li>
      </ul>
    </Panel>
  );
}

export function DocumentsPanel({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <Panel title="Documents">
      {claim.documents.map((document) => (
        <article key={document.name} className="document">
          <h3>{document.name}</h3>
          <p>{document.content}</p>
        </article>
      ))}
    </Panel>
  );
}

export function PolicyPanel({ policy }: Readonly<{ policy: Policy }>) {
  const { plan } = policy;
  const facts = [
    ["Policy number", policy.policy_id],
    ["Plan", plan.name],
    ["Add-ons", policy.add_ons.map(label).join(", ") || "None"],
    ["Purchased", date(policy.purchased_on)],
    ["Destination", policy.destination],
    ["Trip dates", `${date(policy.departs_on)} to ${date(policy.returns_on)}`],
    ["Trip cost", money(policy.trip_cost)],
    ["Travelers", policy.travelers.join(", ")],
  ];
  const limits = [
    ["Trip cancellation or interruption", money(plan.trip_cancellation_max)],
    [
      `Trip delay, after ${String(plan.trip_delay_waiting_hours)} hours`,
      money(plan.trip_delay_max),
    ],
    [
      `Baggage delay, after ${String(plan.baggage_delay_waiting_hours)} hours`,
      money(plan.baggage_delay_max),
    ],
    ["Baggage", money(plan.baggage_max)],
    ["Baggage, per item", money(plan.per_item_limit)],
    ["Passport", money(plan.passport_max)],
    ["Emergency medical", money(plan.emergency_medical_max)],
    ["Deductible", money(plan.deductible)],
  ];
  return (
    <Panel title="Policy">
      <dl className="facts">
        {facts.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <h3>Plan limits</h3>
      <ul className="lines">
        {limits.map(([name, value]) => (
          <li key={name}>
            <span>{name}</span>
            <span className="mono">{value}</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

export function HistoryPanel({ history }: Readonly<{ history: ClaimHistory }>) {
  return (
    <Panel title="Claim history">
      <p className="muted">
        {history.customer_name}, customer since {date(history.customer_since)}
      </p>
      {history.previous_claims.length === 0 && <p>No earlier claims.</p>}
      {history.previous_claims.map((claim) => (
        <article key={claim.claim_id} className="document">
          <h3>
            {label(claim.claim_type)}, {claim.outcome} for{" "}
            {money(claim.amount_paid)}
          </h3>
          <p>
            {claim.summary}. Filed {date(claim.filed_on)},{" "}
            <span className="mono">{claim.claim_id}</span>.
          </p>
        </article>
      ))}
    </Panel>
  );
}
