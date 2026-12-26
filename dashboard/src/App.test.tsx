import {
  act,
  cleanup,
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
  signedOff,
  stubBackend,
} from "./fixtures";

beforeEach(() => {
  window.location.hash = "";
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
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
    expect(
      await screen.findByRole("heading", { name: "Claims queue" }),
    ).toBeDefined();
  });
});
