import {
  type Claim,
  type ClaimHistory,
  type Policy,
  useApi,
  useApiOnce,
} from "./api";
import { DecisionPanel } from "./DecisionPanel";
import { date, label } from "./format";
import { Notice, StatusLabel } from "./parts";
import {
  DocumentsPanel,
  HistoryPanel,
  ItemsPanel,
  PolicyPanel,
  StoryPanel,
} from "./Records";
import { SignOffPanel } from "./SignOffPanel";
import { StepsPanel } from "./StepsPanel";

function ClaimHeading({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <header className="claim-heading">
      <h1>{claim.summary}</h1>
      <p>
        <span className="mono">{claim.claim_id}</span>
        <StatusLabel status={claim.status} />
      </p>
      <p className="muted">
        {label(claim.claim_type)} claim from {claim.customer_name}.{" "}
        {claim.incident_location}, {date(claim.incident_date)}. Submitted{" "}
        {date(claim.submitted_on)}.
      </p>
    </header>
  );
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const path = `/api/claims/${claimId}`;
  const { data: claim, error, refresh } = useApi<Claim>(path);
  const { data: policy } = useApiOnce<Policy>(`${path}/policy`);
  const { data: history } = useApiOnce<ClaimHistory>(`${path}/history`);

  return (
    <main>
      <title>{`UnderCover - ${claimId}`}</title>
      <a href="#/">Back to the queue</a>
      <Notice error={error} />
      {!claim && !error && <p className="muted">Loading {claimId}</p>}
      {claim && (
        <>
          <ClaimHeading claim={claim} />
          <div className="columns">
            <div>
              <StoryPanel claim={claim} />
              <ItemsPanel claim={claim} />
              <DocumentsPanel claim={claim} />
              {policy && <PolicyPanel policy={policy} />}
              {history && <HistoryPanel history={history} />}
            </div>
            <div>
              <DecisionPanel claim={claim} />
              {claim.status === "waiting_for_sign_off" && (
                <SignOffPanel claim={claim} onSignOff={refresh} />
              )}
              <StepsPanel claimId={claimId} status={claim.status} />
            </div>
          </div>
        </>
      )}
    </main>
  );
}
