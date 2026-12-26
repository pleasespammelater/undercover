import { type ClaimSummary, type Status, useApi } from "./api";
import { DECISION_LABELS, label, money, STATUS_LABELS } from "./format";
import { Notice, StatusLabel } from "./parts";

function decisionText({ decision, payout, amount_paid }: ClaimSummary) {
  if (!decision) return "None yet";
  if (decision !== "approve") return DECISION_LABELS[decision];
  const payment = amount_paid === null ? "not paid" : "paid";
  return `${DECISION_LABELS.approve}, ${money(payout ?? 0)} ${payment}`;
}

function Queue({ claims }: Readonly<{ claims: ClaimSummary[] }>) {
  const statuses = Object.keys(STATUS_LABELS) as Status[];
  return (
    <>
      <ul className="tiles" aria-label="Claims by status">
        {statuses.map((status) => (
          <li key={status} className="panel tile">
            <span className="count">
              {claims.filter((claim) => claim.status === status).length}
            </span>
            <StatusLabel status={status} />
          </li>
        ))}
      </ul>
      <div className="panel">
        <table className="queue">
          <thead>
            <tr>
              <th scope="col">Claim</th>
              <th scope="col">Customer</th>
              <th scope="col">Type</th>
              <th scope="col" className="amount">
                Claimed
              </th>
              <th scope="col">Status</th>
              <th scope="col">Decision</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr key={claim.claim_id}>
                <td>
                  <a
                    className="mono row-link"
                    href={`#/claims/${claim.claim_id}`}
                  >
                    {claim.claim_id}
                  </a>
                </td>
                <td>{claim.customer_name}</td>
                <td>{label(claim.claim_type)}</td>
                <td className="amount mono">{money(claim.amount_claimed)}</td>
                <td>
                  <StatusLabel status={claim.status} />
                </td>
                <td className={claim.decision ? undefined : "muted"}>
                  {decisionText(claim)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export function QueuePage() {
  const { data: claims, error } = useApi<ClaimSummary[]>("/api/claims");
  return (
    <main>
      <title>UnderCover - Claims Queue</title>
      <h1>Claims Queue!</h1>
      <Notice error={error} />
      {claims ? (
        <Queue claims={claims} />
      ) : (
        !error && <p className="muted">Loading the queue</p>
      )}
    </main>
  );
}
