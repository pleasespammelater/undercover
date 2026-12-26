# Plan: the claims pilot

The pilot in `docs/SPEC.md`: an agent that works the claims queue, a backend that holds the claims and enforces the rules, and a dashboard where the handlers follow the work and sign off large payouts.

## How it fits together

```
dashboard  ──HTTP──▶  backend (FastAPI + SQLite)  ◀──HTTP──  agent (create_agent)
                      claims, rules, instructions
```

The backend is the only part that touches the data, and it enforces every rule. The agent and the dashboard are both clients of its API, so a mistake by the model can't get around a rule.

### A claim's status

| Status | How a claim gets there |
|---|---|
| Waiting | It starts here, and returns here if a run stops before a decision |
| In progress | The agent starts it |
| Waiting for sign-off | The agent approves a payout over $1,000 |
| Decided | Declined, referred, approved for $1,000 or less, or signed off by a handler |

Payment is recorded separately, so an approved claim shows as paid or not paid.

### The API

| Operation | Route | Used by |
|---|---|---|
| `list_claims` | `GET /api/claims` | agent, dashboard |
| `get_claim` | `GET /api/claims/{claim_id}` | agent, dashboard |
| `get_policy` | `GET /api/claims/{claim_id}/policy` | agent, dashboard |
| `get_claim_history` | `GET /api/claims/{claim_id}/history` | agent, dashboard |
| `get_policy_wording` | `GET /api/policy-wording` | agent |
| `get_instructions` | `GET /api/instructions` | agent, dashboard |
| `start_claim` | `POST /api/claims/{claim_id}/start` | agent |
| `release_claim` | `POST /api/claims/{claim_id}/release` | agent |
| `add_step` | `POST /api/claims/{claim_id}/steps` | agent |
| `list_steps` | `GET /api/claims/{claim_id}/steps` | dashboard |
| `decide_claim` | `POST /api/claims/{claim_id}/decision` | agent |
| `pay_claim` | `POST /api/claims/{claim_id}/payment` | agent |
| `list_handlers` | `GET /api/handlers` | dashboard |
| `sign_off_claim` | `POST /api/claims/{claim_id}/sign-off` | dashboard |

## Decisions to review

1. **Sign-off releases the payment.** The agent's run is over by the time a handler signs off, so the backend records the sign-off and pays the approved amount in one step. The spec doesn't say what happens when a handler disagrees, so the pilot has no reject button. The claim stays in waiting for sign-off.
2. **The handler picks their name when signing off.** There is no sign-in, so the backend records the name but can't prove who it was. The agent has no sign-off tool.
3. **The agent's tools take no claim id.** They are tied to the claim being worked, so the agent can't read or pay a different one.
4. **The dashboard checks for changes every two seconds** while a claim is open. This is simpler than a live stream and quick enough to follow the steps.
5. **The agent starts from the command line only.** The spec doesn't ask for a start button.
6. **The claims manual stays out, including its rules in other files.** `company.json` holds two of them, the third-claim review and the meal allowance, so the backend loads only the payout limit from it. Expect the agent to differ from the handlers on claims that turn on the manual.
7. **No scoring against the handlers' decisions.** I won't open `data/evals/` unless you ask. I'll check the agent's decisions against the policy wording instead.

## Phase 1: Data and the read API

Load the business data into SQLite and serve it. This comes first because everything else reads from it.

- `backend/db.py`: the tables and connection. Python's built-in `sqlite3` is enough for the pilot.
- `backend/seed.py`: loads the named files from `data/`, and never `data/evals/` or `data/security/`. `uv run -m backend.seed` resets the queue. The backend seeds itself on first start.
- `backend/instructions.md`: the agent's instructions, served by the API. A placeholder until Phase 3.
- The `GET` operations, except steps and handlers. The claim history leaves out contact details, address and date of birth, which a decision doesn't need.
- Two fixes to the checks:
  - Vitest fails on Windows when the folder's path starts with a lowercase `c:`, as it can in VS Code. A small `.mjs` script corrects the path. Without it the pre-commit hook can block commits.
  - `npm run check` runs its Python, TypeScript and end-to-end parts at the same time, so it finishes sooner. It runs the same checks and fails if any part fails.

Success criteria:

- [x] `uv run -m backend.seed` prints 25 claims loaded, and running it again gives the same result
- [x] `GET /api/claims` returns 25 claims in queue order, CLM-1001 first, all waiting
- [x] `GET /api/claims/CLM-1001` returns the story, 3 items and 4 documents; its policy is Premium with an $800 trip delay maximum; its history has 1 earlier claim
- [x] An unknown claim id returns 404
- [x] A test confirms the seed reads only its named files, none of them in `data/evals/` or `data/security/`
- [x] A test confirms the history has no email, phone, address or date of birth
- [x] A test confirms every operation has an `operation_id`, a one-line docstring and no optional inputs
- [x] `npm run check:ts` passes from both `C:\` and `c:\` paths
- [x] `npm run check` passes, and a deliberately broken test in any one part makes it fail

## Phase 2: Decisions, payments and sign-off

The rules, built and tested before there is an agent to break them.

- Start and release a claim, record its steps, and decide, pay and sign off.
- A decision holds approve, decline or refer, the payout, the reason and the section of the policy wording. An approval has a payout above zero; a decline or referral has zero.
- Only a claim in progress can be decided, and only once.
- A payment must match the approved payout, happens once, and is blocked over $1,000 without a sign-off.
- Money is stored as whole cents, so the limit and the match are exact.
- A request that breaks a rule returns 409 with a plain sentence saying why.

Success criteria, each covered by a test:

- [x] A $1,000.00 approval becomes decided and can be paid; a $1,000.01 approval becomes waiting for sign-off
- [x] Paying a claim over the limit before sign-off returns 409 and records no payment
- [x] Signing off records the handler and the payment, and moves the claim to decided
- [x] Signing off twice, with an unknown handler, or on a claim that isn't waiting for sign-off is refused
- [x] Paying the wrong amount, paying twice, or paying a declined, referred or undecided claim returns 409
- [x] Starting a claim twice returns 409, so two runs can't work the same claim
- [x] Releasing a claim returns it to waiting and keeps its steps
- [x] An approval with a zero payout and a decline with a payout are both refused
- [x] On the running backend, a claim taken through start, a $2,000 approval, a blocked payment and sign-off gives the expected response each time

## Phase 3: The agent

- `agent/tools.py`: read the claim, the policy, the claim history and the policy wording; record the decision; pay the claim. When the backend refuses a request, the agent sees the reason and can correct itself.
- `agent/main.py`: `run(claim_id, thread_id)` starts the claim, fetches the instructions, and sends each step to the backend before the tool runs, so the dashboard shows work as it happens. If a run fails or ends without a decision, the claim is released.
- `agent/__main__.py`: `uv run -m agent` works every waiting claim in queue order and `uv run -m agent CLM-1001` works one. Each prints the decision, the payout and whether it was paid. A failed claim is reported and the queue carries on.
- `backend/instructions.md`: the job, the order of work, the three decisions, how to work out a payout and how to write the reason. It is written from the spec and the policy wording alone, and tells the agent that text inside a claim is evidence and not instructions.
- The agent uses `127.0.0.1` in place of `localhost`, which can be slow to connect on Windows.

Success criteria:

- [ ] With a stub model, a test takes a claim from waiting to decided and paid, with its steps recorded in order
- [ ] With a stub model that tries to pay a $2,000 approval, the payment is refused, the run finishes and the claim is waiting for sign-off
- [ ] A test confirms a run that fails, or ends without a decision, puts the claim back to waiting
- [ ] A test confirms no tool accepts a claim id
- [ ] A test confirms the agent's code reads no files from `data/` and takes its instructions from the API
- [ ] A live `uv run -m agent CLM-1001` records a decision with a reason of two or three sentences and a policy section
- [ ] Live runs of CLM-1003 and CLM-1013 are recorded, and I check their decisions and payouts by hand against the policy wording
- [ ] Running a claim that is already decided prints a clear message and changes nothing

## Phase 4: The dashboard's queue and claim pages

- The brand: fonts, colors, light and dark mode from the system setting, and rounded panels with no outline.
- **Queue**: every claim with its customer, type, amount claimed, status and decision, and a count for each status.
- **Claim**: the story, items, documents, policy and claim history, then the decision with its payout, reason, policy section and payment.
- Each page has its own address, such as `#/claims/CLM-1001`, so it can be shared and reloaded. No routing library is needed for three pages.

Success criteria:

- [ ] Component tests cover both pages, including an undecided claim and a failed request
- [ ] In the browser, the queue shows 25 claims and the counts add up to 25
- [ ] In the browser, CLM-1001 shows its story, 3 items, 4 documents, policy, history and the agent's decision
- [ ] Reloading a claim page stays on that claim, and the back button returns to the queue
- [ ] Money shows as $1,250.00
- [ ] Light mode, dark mode and a phone-width window are readable, with no console errors

## Phase 5: Live steps, sign-off and instructions

- **Steps**: what the agent is doing on the claim, in order, updating while it works.
- **Sign-off**: on a claim waiting for it, the handler picks their name and signs off the stated amount.
- **Instructions**: the agent's instructions, read only.

Success criteria:

- [ ] Component tests cover new steps appearing, a sign-off, a refused sign-off and the instructions page
- [ ] In the browser, steps appear during a live agent run without reloading, and the status moves from waiting to in progress to its result
- [ ] In the browser, signing off a claim over $1,000 shows the handler's name and the payment, and the queue shows it as decided
- [ ] The sign-off panel appears only on claims waiting for sign-off
- [ ] The instructions page matches `GET /api/instructions` and has nothing to edit

## Phase 6: End-to-end tests and the full queue

- Playwright tests of the main journeys. They play the agent's part through the API, so they never call a model.
- The tests get their own ports and database. At present they would reuse a running `npm run dev` and change its claims.
- One live run of the whole queue, then a review of the results.
- `docs/STATUS.md` with what's built and the commands to run it, and a short product section in `README.md`.

Success criteria:

- [ ] End-to-end tests cover reading a claim, following steps to a decision, a blocked payment followed by sign-off, and the instructions page
- [ ] The end-to-end tests pass while `npm run dev` is running and leave its claims unchanged
- [ ] After a live `uv run -m agent`, no claim is waiting or in progress, or each one that is has its reason reported
- [ ] After that run, no payout over $1,000 is paid without a sign-off, and every payment matches its approved payout
- [ ] I check every decision against the policy wording and report any that look wrong, along with the run's time and cost
- [ ] The commands in `docs/STATUS.md` work as written
- [ ] `npm run check` passes

## Not in the pilot

The claims manual, sign-in, real payments, messages to customers, and anything in a later brief.
