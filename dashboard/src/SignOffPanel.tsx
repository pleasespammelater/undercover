import { useState, useTransition } from "react";
import { type Claim, type Handler, request, useApiOnce } from "./api";
import { money } from "./format";
import { Notice, Panel } from "./parts";

export function SignOffPanel({
  claim,
  onSignOff,
}: Readonly<{ claim: Claim; onSignOff: () => Promise<void> }>) {
  const { data: handlers } = useApiOnce<Handler[]>("/api/handlers");
  const [handlerId, setHandlerId] = useState("");
  const [error, setError] = useState<string>();
  const [sending, startSending] = useTransition();

  async function signOff() {
    try {
      await request(`/api/claims/${claim.claim_id}/sign-off`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ handler_id: handlerId }),
      });
      await onSignOff();
    } catch (reason) {
      setError((reason as Error).message);
    }
  }

  return (
    <Panel title="Sign-off">
      <p>
        This payout is over the limit, so it waits for a handler. Signing off
        pays it.
      </p>
      <Notice error={error} />
      <form
        className="sign-off"
        onSubmit={(event) => {
          event.preventDefault();
          startSending(signOff);
        }}
      >
        <label htmlFor="handler">Your name</label>
        <select
          id="handler"
          required
          value={handlerId}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
        >
          <option value="">Choose your name</option>
          {handlers?.map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}
            </option>
          ))}
        </select>
        <button type="submit" disabled={sending}>
          Sign off and pay {money(claim.payout ?? 0)}
        </button>
      </form>
    </Panel>
  );
}
