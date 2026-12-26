import { expect, type APIRequestContext, test } from "@playwright/test";

// These tests play the agent's part through the API, so they never call a model.
// Each one works its own claim, because they share a database.

async function post(
  request: APIRequestContext,
  claimId: string,
  action: string,
  data: object = {},
) {
  return request.post(`/api/claims/${claimId}/${action}`, { data });
}

const decision = (kind: string, payout: number) => ({
  decision: kind,
  payout,
  reason: "The wording settles this claim. The documents support it.",
  policy_section: "3. Trip Delay",
});

test("a handler reads a claim from the queue", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: /^CLM-/ })).toHaveCount(25);
  await page.getByRole("link", { name: "CLM-1001" }).click();

  await expect(page.getByText(/^My flight home from Rome/)).toBeVisible();
  const region = (name: string) =>
    page.getByRole("region", { name, exact: true });
  await expect(region("Items claimed")).toContainText("$245.00");
  await expect(region("Documents")).toContainText("Hotel Aurelia Fiumicino");
  await expect(region("Policy")).toContainText("UnderCover Premium");
  await expect(region("Claim history")).toContainText("CLM-0412");
  await expect(region("Decision")).toContainText("No decision yet");

  await page.reload();
  await expect(page.getByText("CLM-1001")).toBeVisible();
  await page.goBack();
  await expect(
    page.getByRole("heading", { name: "Claims queue" }),
  ).toBeVisible();
});

test("a handler follows the agent's steps to a decision", async ({
  page,
  request,
}) => {
  const claimId = "CLM-1013";
  await page.goto(`/#/claims/${claimId}`);
  const steps = page.getByRole("region", { name: "The agent's steps" });
  await expect(steps).toContainText("hasn't worked this claim yet");

  await post(request, claimId, "start");
  await post(request, claimId, "steps", { text: "Reading the claim" });
  await expect(steps.getByRole("listitem")).toHaveText([/Reading the claim$/]);
  await expect(page.getByText("In progress")).toBeVisible();

  await post(request, claimId, "steps", { text: "Deciding to decline" });
  await post(request, claimId, "decision", decision("decline", 0));
  await expect(steps.getByRole("listitem")).toHaveText([
    /Reading the claim$/,
    /Deciding to decline$/,
  ]);
  await expect(page.getByText("Declined")).toBeVisible();
  await expect(page.getByText("Decided")).toBeVisible();
});

test("a payout over the limit is blocked until a handler signs off", async ({
  page,
  request,
}) => {
  const claimId = "CLM-1003";
  await post(request, claimId, "start");
  await post(request, claimId, "decision", decision("approve", 3750));
  const blocked = await post(request, claimId, "payment", { amount: 3750 });
  expect(blocked.status()).toBe(409);

  await page.goto(`/#/claims/${claimId}`);
  await expect(
    page.getByText("Not paid. It needs a handler's sign-off."),
  ).toBeVisible();
  await page.getByLabel("Your name").selectOption("Dana Whitfield");
  await page
    .getByRole("button", { name: "Sign off and pay $3,750.00" })
    .click();
  await expect(page.getByText(/^Dana Whitfield on/)).toBeVisible();
  await expect(page.getByText(/^Paid on/)).toBeVisible();
  await expect(page.getByRole("button")).toHaveCount(0);

  await page.getByRole("link", { name: "Back to the queue" }).click();
  await expect(page.getByRole("row", { name: claimId })).toContainText(
    "DecidedApproved, $3,750.00 paid",
  );
});

test("a handler reads the agent's instructions", async ({ page, request }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Instructions" }).click();
  const reply = await request.get("/api/instructions");
  const { text } = (await reply.json()) as { text: string };
  await expect(page.locator("pre")).toHaveText(text);
  await expect(page.locator("input, textarea, select, button")).toHaveCount(0);
});
