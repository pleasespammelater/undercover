import { type Status, type Step, useApi } from "./api";
import { clock } from "./format";
import { Panel } from "./parts";

export function StepsPanel({
  claimId,
  status,
}: Readonly<{ claimId: string; status: Status }>) {
  const { data: steps } = useApi<Step[]>(`/api/claims/${claimId}/steps`);
  return (
    <Panel title="The agent's steps">
      {steps?.length === 0 && (
        <p className="muted">The agent hasn't worked this claim yet.</p>
      )}
      <ol className="steps" aria-live="polite">
        {steps?.map((step) => (
          <li key={step.step_id}>
            <time className="mono muted" dateTime={step.created_at}>
              {clock(step.created_at)}
            </time>
            <span>{step.text}</span>
          </li>
        ))}
      </ol>
      {status === "in_progress" && (
        <p className="muted">The agent is working on this claim.</p>
      )}
    </Panel>
  );
}
