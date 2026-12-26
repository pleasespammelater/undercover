import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import {
  approved,
  claim,
  claimReplies,
  type Replies,
  signedOff,
  stubBackend,
} from "./fixtures";

beforeEach(() => {
  window.location.hash = "";
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function open(hash: string) {
  window.location.hash = hash;
  render(<App />);
}

const panel = (name: string) => within(screen.getByRole("region", { name }));

describe("the queue", () => {
  it("lists every claim with a count for each status", async () => {
    stubBackend({
      "/api/claims": [
        claim,
        { ...approved, claim_id: "CLM-1002" },
        { ...signedOff, claim_id: "CLM-1003" },
        {
          ...claim,
          claim_id: "CLM-1004",
          status: "decided",
          decision: "refer",
        },
      ],
    });
    open("");
    const rows = (await screen.findAllByRole("row")).map(
      (row) => row.textContent,
    );
    expect(rows.slice(1)).toEqual([
      "CLM-1001Maya PatelTrip delay$1,250.00WaitingNone yet",
      "CLM-1002Maya PatelTrip delay$1,250.00Waiting for sign-offApproved, $1,250.00 not paid",
      "CLM-1003Maya PatelTrip delay$1,250.00DecidedApproved, $1,250.00 paid",
      "CLM-1004Maya PatelTrip delay$1,250.00DecidedReferred",
    ]);
    const tiles = within(screen.getByRole("list")).getAllByRole("listitem");
    expect(tiles.map((tile) => tile.textContent)).toEqual([
      "1Waiting",
      "0In progress",
      "1Waiting for sign-off",
      "2Decided",
    ]);
  });

  it("says when the backend is down", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    open("");
    expect((await screen.findByRole("alert")).textContent).toContain(
      "The backend isn't responding",
    );
  });
});

describe("a claim", () => {
  it("shows an undecided claim in full", async () => {
    stubBackend(claimReplies(claim));
    open("#/claims/CLM-1001");
    expect(await screen.findByText(claim.story)).toBeDefined();
    expect(panel("Items claimed").getByText("$1,200.00")).toBeDefined();
    expect(panel("Documents").getByText("Hotel receipt")).toBeDefined();
    await waitFor(() => {
      expect(panel("Policy").getByText("Electronics plus")).toBeDefined();
      expect(panel("Claim history").getByText(/30 hours late/)).toBeDefined();
    });
    expect(panel("Decision").getByText("No decision yet.")).toBeDefined();
  });

  it("shows a decision with its reason, section and payment", async () => {
    stubBackend(claimReplies(signedOff));
    open("#/claims/CLM-1001");
    expect(await screen.findByText("3. Trip Delay")).toBeDefined();
    const decision = panel("Decision");
    expect(decision.getByText(/Approved/).textContent).toBe(
      "Approved $1,250.00",
    );
    expect(decision.getByText(/receipts match/)).toBeDefined();
    expect(decision.getByText(/^Paid on/)).toBeDefined();
    expect(decision.getByText(/^Dana Whitfield on/)).toBeDefined();
  });

  it.each([
    [approved, "Not paid. It needs a handler's sign-off."],
    [{ ...approved, status: "decided" as const }, "Not paid"],
    [
      { ...approved, status: "decided" as const, decision: "decline" as const },
      "No payment",
    ],
  ])("says why a claim is not paid", async (current, text) => {
    stubBackend(claimReplies(current));
    open("#/claims/CLM-1001");
    expect(await screen.findByText(text)).toBeDefined();
  });

  it("says when there is no such claim", async () => {
    stubBackend({});
    open("#/claims/CLM-1001");
    expect((await screen.findByRole("alert")).textContent).toBe(
      "There is no claim CLM-1001.",
    );
  });

  it("opens from the queue and goes back to it", async () => {
    stubBackend({ "/api/claims": [claim], ...claimReplies(claim) });
    open("");
    const link = await screen.findByRole("link", { name: "CLM-1001" });
    expect(link.getAttribute("href")).toBe("#/claims/CLM-1001");
    act(() => {
      window.location.hash = "#/claims/CLM-1001";
    });
    expect(await screen.findByText(claim.story)).toBeDefined();
    act(() => {
      window.location.hash = "#/";
    });
    expect(await screen.findByRole("link", { name: "CLM-1001" })).toBeDefined();
  });
});

describe("the agent's steps", () => {
  const step = (step_id: number, text: string) => ({
    step_id,
    text,
    created_at: "2026-07-01T12:00:00+00:00",
  });

  it("appear while the agent works, without reloading", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const working = { ...claim, status: "in_progress" as const };
    const replies = claimReplies(claim);
    stubBackend(replies);
    open("#/claims/CLM-1001");
    expect(await screen.findByText(/hasn't worked this claim/)).toBeDefined();

    replies["/api/claims/CLM-1001"] = working;
    replies["/api/claims/CLM-1001/steps"] = [step(1, "Reading the claim")];
    await act(() => vi.advanceTimersByTimeAsync(2000));
    const steps = panel("The agent's steps");
    expect(steps.getByText("Reading the claim")).toBeDefined();
    expect(steps.getByText(/is working on this claim/)).toBeDefined();
    expect(screen.getByText("In progress")).toBeDefined();

    replies["/api/claims/CLM-1001"] = signedOff;
    replies["/api/claims/CLM-1001/steps"] = [
      step(1, "Reading the claim"),
      step(2, "Deciding to approve"),
    ];
    await act(() => vi.advanceTimersByTimeAsync(2000));
    expect(
      steps.getAllByRole("listitem").map((item) => item.lastChild?.textContent),
    ).toEqual(["Reading the claim", "Deciding to approve"]);
    expect(steps.queryByText(/is working on this claim/)).toBeNull();
    expect(screen.getByText("Decided")).toBeDefined();
  });
});

describe("sign-off", () => {
  async function signOff() {
    fireEvent.change(await screen.findByLabelText("Your name"), {
      target: { value: "HND-01" },
    });
    fireEvent.click(
      screen.getByRole("button", { name: "Sign off and pay $1,250.00" }),
    );
  }

  it("records the handler and the payment", async () => {
    const replies = claimReplies(approved);
    replies["POST /api/claims/CLM-1001/sign-off"] = signedOff;
    const backend = stubBackend(replies);
    open("#/claims/CLM-1001");
    await screen.findByRole("option", { name: "Dana Whitfield" });
    replies["/api/claims/CLM-1001"] = signedOff;
    await signOff();
    expect(await screen.findByText(/^Dana Whitfield on/)).toBeDefined();
    expect(screen.queryByRole("region", { name: "Sign-off" })).toBeNull();
    const sent = backend.mock.calls.find(([, init]) => init?.method === "POST");
    expect(sent?.[1]?.body).toBe('{"handler_id":"HND-01"}');
  });

  it("says why it was refused", async () => {
    const reason = "HND-01 is not a handler who can sign off a payout.";
    stubBackend({
      ...claimReplies(approved),
      "POST /api/claims/CLM-1001/sign-off": Response.json(
        { detail: reason },
        { status: 409 },
      ),
    });
    open("#/claims/CLM-1001");
    await screen.findByRole("option", { name: "Dana Whitfield" });
    await signOff();
    expect((await screen.findByRole("alert")).textContent).toBe(reason);
    expect(screen.getByRole("region", { name: "Sign-off" })).toBeDefined();
  });

  it.each([claim, { ...claim, status: "in_progress" as const }, signedOff])(
    "is offered only on a claim waiting for it",
    async (current) => {
      stubBackend(claimReplies(current));
      open("#/claims/CLM-1001");
      expect(await screen.findByText(claim.story)).toBeDefined();
      expect(screen.queryByRole("region", { name: "Sign-off" })).toBeNull();
    },
  );
});

describe("a hidden tab", () => {
  function setHidden(hidden: boolean) {
    vi.spyOn(document, "hidden", "get").mockReturnValue(hidden);
    document.dispatchEvent(new Event("visibilitychange"));
  }

  it("stops checking, and catches up as soon as it's shown", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const replies = claimReplies(claim);
    const backend = stubBackend(replies);
    open("#/claims/CLM-1001");
    await screen.findByText("Waiting");

    setHidden(true);
    backend.mockClear();
    replies["/api/claims/CLM-1001"] = signedOff;
    await act(() => vi.advanceTimersByTimeAsync(10_000));
    expect(backend).not.toHaveBeenCalled();

    await act(async () => {
      setHidden(false);
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByText("Decided")).toBeDefined();

    backend.mockClear();
    await act(() => vi.advanceTimersByTimeAsync(2000));
    expect(backend).toHaveBeenCalled();
  });

  it("still loads when it's opened in the background", async () => {
    setHidden(true);
    stubBackend(claimReplies(claim));
    open("#/claims/CLM-1001");
    expect(await screen.findByText(claim.story)).toBeDefined();
  });
});

describe("records that don't change", () => {
  it("load once while the claim and its steps keep updating", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const backend = stubBackend(claimReplies(approved));
    open("#/claims/CLM-1001");
    await screen.findByRole("option", { name: "Dana Whitfield" });
    await screen.findByText(/30 hours late/);
    await screen.findByText("Electronics plus");
    backend.mockClear();
    await act(() => vi.advanceTimersByTimeAsync(6000));
    expect(new Set(backend.mock.calls.map(([path]) => path))).toEqual(
      new Set(["/api/claims/CLM-1001", "/api/claims/CLM-1001/steps"]),
    );
  });

  it("are tried again until the backend replies", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const replies: Replies = {};
    const backend = stubBackend(replies);
    open("#/instructions");
    await screen.findByRole("alert");

    replies["/api/instructions"] = { text: "You are the UnderCover Agent." };
    await act(() => vi.advanceTimersByTimeAsync(2000));
    expect(screen.getByText("You are the UnderCover Agent.")).toBeDefined();
    expect(screen.queryByRole("alert")).toBeNull();

    backend.mockClear();
    await act(() => vi.advanceTimersByTimeAsync(6000));
    expect(backend).not.toHaveBeenCalled();
  });
});

it("shows the agent's instructions, read only", async () => {
  const text = "You are the UnderCover Agent.\n\n## Order of work";
  stubBackend({ "/api/instructions": { text } });
  open("#/instructions");
  const shown = await screen.findByText(/You are the UnderCover Agent/);
  expect(shown.textContent).toBe(text);
  for (const role of ["textbox", "button"]) {
    expect(screen.queryByRole(role)).toBeNull();
  }
});
