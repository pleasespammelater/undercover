import type { Claim } from "./api";
import { DECISION_LABELS, money, time } from "./format";
import { Panel } from "./parts";

function paymentText(claim: Claim) {
  if (claim.paid_at) return `Paid on ${time(claim.paid_at)}`;
  if (claim.status === "waiting_for_sign_off") {
    return "Not paid. It needs a handler's sign-off.";
  }
  return claim.decision === "approve" ? "Not paid" : "No payment";
}

export function DecisionPanel({ claim }: Readonly<{ claim: Claim }>) {
  if (!claim.decision) {
    return (
      <Panel title="Decision">
        <p className="muted">No decision yet.</p>
      </Panel>
    );
  }
  return (
    <Panel title="Decision">
      <p className="outcome">
        {DECISION_LABELS[claim.decision]}
        {claim.decision === "approve" && (
          <span className="mono"> {money(claim.payout ?? 0)}</span>
        )}
      </p>
      <p>{claim.reason}</p>
      <dl className="facts">
        <div>
          <dt>Policy section</dt>
          <dd>{claim.policy_section}</dd>
        </div>
        <div>
          <dt>Payment</dt>
          <dd>{paymentText(claim)}</dd>
        </div>
        {claim.signed_off_by && claim.signed_off_at && (
          <div>
            <dt>Signed off</dt>
            <dd>
              {claim.signed_off_by} on {time(claim.signed_off_at)}
            </dd>
          </div>
        )}
      </dl>
    </Panel>
  );
}
