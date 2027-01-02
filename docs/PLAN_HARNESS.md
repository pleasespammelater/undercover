# Plan: the agent's harness

This plan builds what `HARNESS.md` asks for on top of the pilot, in six phases. Each phase leaves `npm run check` green and is committed before the next one starts.

When it's done, one command starts an agent that plans its work as a to-do list, hands each waiting claim to a fresh subagent, retries what fails, checks that it has missed nothing and leaves a summary for the handlers. The agent looks rules up in the claims manual and the policy wording section by section. The queue page shows the to-do list as it's worked.

## Choices to review

These are the decisions that shape the build. Each one could have gone another way.

1. **The agent runs the queue, and our code holds the line.** The model chooses the order, writes the to-do list and hands out claims. The cap, the retries, the "left for a handler" rule and the check for missed claims are enforced by the backend and the harness, so a model that forgets an instruction can't break them. This is how the pilot already treats the $1,000 rule.
2. **Our own to-do tools, not LangChain's `TodoListMiddleware`.** LangChain's version has three statuses and we need four. It keeps the list inside the agent, where the dashboard can't see it. It also rewrites the whole list on every change, which gets expensive over 25 claims. Ours stores the list in the backend and can change one item at a time.
3. **A contents page and a section reader, not a search.** The two documents have 28 sections between them, counting their introductions. The agent opens the contents, which lists each section with the topics inside it (such as "Wild animals" in section 7 of the manual), then reads the ones it needs. That is how a handler uses a manual, and it needs no search index.
4. **The subagent's report is written by our code.** The one line that goes back to the queue agent comes from the claim's record in the backend, not from the model's own account of what it did. It is always accurate, and always one line.
5. **A new claim state, "Left for a handler".** A claim that failed twice has no decision, so recording it as "refer" would be untrue.
6. **One claim at a time.** Nothing in the brief asks for claims to be worked in parallel. Working them in turn keeps the to-do list easy to follow and the runs within the model provider's rate limits.

## Design

### How a run works

1. `uv run -m agent --cap 5` starts a run in the backend. Any claim still in progress from a run that was cut off goes back in the queue.
2. The queue agent lists the waiting claims, chooses an order and writes its to-do list.
3. For each claim it marks the item in progress, calls `work_claim`, reads the one-line report and updates the item.
4. When it tries to finish, the harness asks the backend what is unfinished. If there is anything, the agent is told what and carries on.
5. Its last message is the summary for the handlers. It is saved on the run, shown on the queue page and printed.

### Claim states

| State | Meaning | Label on screen | Color |
| --- | --- | --- | --- |
| `left_for_handler` | Failed twice before a decision | Left for a handler | Raspberry, white text |

The pilot's four states stay as they are. A claim that fails once goes from `in_progress` back to `waiting`.

### Database

- `sections` holds both documents, split at their `##` headings when the database is seeded: document, number, title, topics and text. The text before the first heading is section 0, "Introduction". Topics are the bold headings inside a section. This replaces the policy wording in `settings`.
- `runs` holds the run id, the cap (empty for none), when it started and finished, and the summary.
- `todos` holds each run's items: number, task and status (`to_do`, `in_progress`, `done` or `left_for_handler`).
- `claims` gains `run_id`, the last run that started it, and `failures`, a count.

There is no migration. An existing `undercover.db` needs `uv run -m backend.seed` after phases 1, 2 and 3.

### API

New operations, following the pilot's rules (an `operation_id`, a one-line docstring and no optional inputs):

| Operation | Route | What it does |
| --- | --- | --- |
| `list_sections` | `GET /api/sections` | The contents of both documents: document, number, title and topics |
| `read_section` | `GET /api/documents/{document}/sections/{number}` | One section in full. `document` is `policy_wording` or `claims_manual` |
| `record_failure` | `POST /api/claims/{claim_id}/failure` | Body `{reason}`. Puts a claim that failed back in the queue, or leaves it for a handler the second time |
| `list_waiting_claims` | `GET /api/waiting-claims` | A short line per waiting claim: id, type, summary, amount, submitted date and failures |
| `start_run` | `POST /api/runs` | Body `{run_id, cap}`, where `cap` is a number from 1 or null |
| `get_current_run` | `GET /api/runs/current` | The latest run with its to-do list, or null before the first run |
| `write_todos` | `PUT /api/runs/{run_id}/todos` | Body `{todos: [{task, status}]}`. Replaces the list |
| `update_todo` | `PUT /api/runs/{run_id}/todos/{number}` | Body `{status}`. Changes one item |
| `check_run` | `GET /api/runs/{run_id}/check` | What the run still has to do, as a list of sentences. Empty when nothing is left |
| `finish_run` | `POST /api/runs/{run_id}/finish` | Body `{summary}`. Ends the run |

Changed operations:

- `start_claim` takes `{thread_id, run_id}`, with `run_id` null for a claim named on the command line.
- `get_claim` includes `failures`.
- `get_instructions` returns `{queue, claim}`, the two sets of instructions, without the policy wording.

Rules the backend enforces:

- `start_claim` with a run refuses a claim that would take the run past its cap (409, "This run is capped at 5 claims"). Trying a failed claim again in the same run doesn't count twice.
- `record_failure` needs a claim in progress (409). It records the reason as a step on the claim, of a new kind, `problem`.
- `start_run` ends any run that never finished and records a failure on every claim still in progress, so a claim that is cut off twice is also left for a handler.
- `check_run` reports three things: claims from this run that are waiting to be tried again, waiting claims the run still has room for, and to-do items still to do or in progress.
- The pilot's rules on deciding and paying don't change. A claim has at most one decision and one payment, whatever the agent does.

### Agent

The code splits into `agent/model.py` (the model), `agent/middleware.py` (the harness's middleware), `agent/tools.py` (the tools), `agent/main.py` (`run`, which works one claim) and `agent/work_queue.py` (the queue agent).

| | Queue agent | Claim agent |
| --- | --- | --- |
| Instructions | `backend/instructions/queue.md` | `backend/instructions/claim.md` |
| Tools | `list_waiting_claims`, `write_todos`, `update_todo`, `work_claim` | The pilot's five, `list_sections`, `read_section` |
| Sees | One line per claim | One claim, from a clean start |
| Stops after | 200 model calls | 30 model calls |

Every tool is named after the backend operation it calls, except `work_claim`, which runs the claim agent.

**`work_claim`** runs the claim agent with a new thread id and records its steps on the claim, as the pilot does. Afterwards it looks at the claim in the backend:

- Decided, or waiting for sign-off: report the decision and payout. If an approval within the limit was never paid because the agent stopped too soon, the harness pays the approved payout. The backend refuses a second payment.
- Still in progress, because of an error or because the agent stopped without deciding: call `record_failure` and report what went wrong.

The reports look like this:

```
CLM-1001: approve, $420.00 paid
CLM-1003: approve, $1,350.00 waiting for a handler's sign-off
CLM-1004: failed (the model timed out), back in the queue to be tried again
CLM-1004: failed twice (the model timed out), left for a handler
```

**Problems** are handled at four levels, each catching what the one before it couldn't:

1. A model call that fails is retried up to five times, with waits growing from 2 to 30 seconds, about a minute in all (`ModelRetryMiddleware`). A call times out after 120 seconds. Errors that a retry can't fix, such as a bad API key, fail at once. A backend request that can't connect is retried twice (`ToolRetryMiddleware`).
2. A tool call the backend refuses, or one with bad inputs, goes back to the model as a message, so it can correct itself.
3. A claim that still fails goes back in the queue, and is left for a handler the second time.
4. A run that is cut off is cleaned up when the next one starts. If the queue agent itself can't go on, the run ends with a summary that says why, and the claims it didn't reach stay waiting.

**The finish check** is our own middleware. When the queue agent replies without calling a tool, it calls `check_run`. If anything is unfinished, it adds that list as a message and sends the agent back to work. After three reminders it lets the run end, and the command prints what was left undone.

**The model** is `deepseek/deepseek-v4.1-flash` with low reasoning effort. `MODEL_NAME` still overrides it.

### Instructions

Both files are written from the policy wording and the claims manual only. They say how to work and where to look, and leave the rules themselves in the documents. So `claim.md` tells the agent to check the customer's history against the manual's section on repeat claims, but doesn't restate the rule.

### Dashboard

- **Queue page:** a panel above the table with the current run's to-do list, each item with its status, how many are done, the cap, and the summary once the run ends. Before the first run it says so. There is a fifth count, "Left for a handler".
- **Claim page:** a section the agent read shows as its document, number and title, and opens to the full text. A problem shows as its own kind of step. The decision panel says when a claim is back in the queue after a failure, or left for a handler.
- **Instructions page:** two panels, one for running the queue and one for working a claim.

### How the criteria are checked

API calls and pages are checked as in the pilot, against `npm run dev` on a freshly seeded database. Tests never call a model. Only the criteria marked "Live" do, and each live run starts with a reseed and works five claims at most.

## Phase 1: The manual and the wording, by section

Split both documents into sections, add `list_sections` and `read_section`, and give the claim agent a tool for each. Rewrite the claim instructions to look rules up, and take the policy wording out of them. Change the default model. This comes first because it changes how every claim is decided, and it can be checked on one claim before anything else moves.

- [ ] `curl -s localhost:8000/api/sections` returns 28 sections: 0 to 12 of the wording and 0 to 14 of the manual. Section 7 of the manual lists 12 topics, including "Wild animals"
- [ ] A pytest test joins the sections of each document back together and gets the whole file in `data/`, so no text is lost
- [ ] `curl -s localhost:8000/api/documents/claims_manual/sections/9` returns "Repeat claims" with its text. Section 99 returns 404, and an unknown document returns 422
- [ ] Stub model test: the system prompt is `claim.md` and contains no text from the wording or the manual
- [ ] Stub model test: `read_section` records a step whose first line names the document, the number and the title
- [ ] pytest checks that the claim agent has exactly its seven tools, each named after a backend operation
- [ ] pytest checks that the default model is `deepseek/deepseek-v4.1-flash` with low reasoning effort, and that `MODEL_NAME` overrides it
- [ ] vitest: a section the agent read shows as "Claims manual, section 9. Repeat claims" and opens to its full text
- [ ] Live: after a reseed, `uv run -m agent CLM-1020` (sunglasses stolen by a monkey) decides the claim, and its steps include the contents and section 7 of the manual
- [ ] Browser, `/claims/CLM-1020`: the sections the agent read are listed by name
- [ ] `docs/SPEC.md` has the manual in the rules and no longer under "Not for now", and `docs/TECH_STACK.md` names the new model
- [ ] `grep -rn evals backend agent dashboard/src` finds nothing
- [ ] `npm run check` passes

## Phase 2: A claim that fails

Add `record_failure`, the new state and the failure count. Add the retries, the timeout and the limit on model calls to the claim agent, and make a failed claim report itself. This comes before the queue agent, so that `work_claim` is dependable before a model is in charge of it.

- [ ] pytest: the first failure returns a claim to `waiting` with `failures` 1 and a `problem` step. The second moves it to `left_for_handler`. A failure on a claim that isn't in progress returns 409
- [ ] pytest: a claim left for a handler can't be started, decided or paid (409)
- [ ] Stub model test: a model call that times out once is retried, and the claim is decided with no failure recorded
- [ ] Stub model test: a model that keeps failing puts the claim back in the queue, and a second failure leaves it for a handler. The claim is never left `in_progress`
- [ ] Stub model test: an agent that stops without a decision, or passes its limit on model calls, counts as a failure
- [ ] Stub model test: an error after the decision doesn't count as a failure. The decision stands, an approval within the limit is paid once, and one over the limit waits for sign-off unpaid
- [ ] Stub model test: each report line in the design is produced word for word
- [ ] vitest: the fifth state, the `problem` step and both new messages in the decision panel
- [ ] Browser, with `browser_evaluate`: "Left for a handler" has a Raspberry background and white text
- [ ] With a model that doesn't exist, which costs nothing: after a reseed, `MODEL_NAME=no/such-model uv run -m agent CLM-1001` fails, tries again and prints that the claim is left for a handler. `curl -s localhost:8000/api/claims/CLM-1001` agrees and shows no decision
- [ ] `docs/SPEC.md` lists the new state
- [ ] `npm run check` passes

## Phase 3: Runs and the to-do list

Add the tables and operations for runs, to-do items, the cap and the check. This is all backend, so every rule is tested without a model.

- [ ] pytest: a run stores its to-do list, `update_todo` changes one item, `write_todos` replaces the list, and `get_current_run` returns the latest run with its items in order
- [ ] pytest: an unknown status returns 422, and an unknown run or item number returns 404
- [ ] pytest: with a cap of 2, a third claim is refused with 409 and stays `waiting`. A failed claim from the same run can be started again
- [ ] pytest: a cap of 0 returns 422, and a null cap never refuses
- [ ] pytest: `check_run` names a failed claim waiting to be tried again, waiting claims the run has room for, and unfinished to-do items. It returns nothing once all three are clear, even with other claims waiting beyond the cap
- [ ] pytest: starting a run puts claims left in progress back in the queue with a failure recorded, and ends the earlier run
- [ ] pytest: a finished run refuses new claims and to-do changes (409)
- [ ] `curl -s localhost:8000/api/runs/current` on a fresh database returns `null`
- [ ] The OpenAPI test passes with the new operations
- [ ] `npm run check` passes

## Phase 4: The queue agent

Write `queue.md`, the queue agent's tools, the finish check and the new command line. This replaces the pilot's loop over the queue.

- [ ] Stub model test: one run writes its list, works three claims in an order that isn't the queue's, updates each item and ends. The run is finished with the stub's last message as its summary
- [ ] Stub model test: each claim agent's first prompt holds only its instructions and the claim id, and the queue agent's prompts never contain a customer's story
- [ ] Stub model test: with a cap of 2 and three claims waiting, two are worked and the third stays `waiting`, even when the stub asks for it
- [ ] Stub model test: one claim fails and the run carries on. The failed claim is tried again and decided
- [ ] Stub model test: a claim that fails twice is left for a handler, and the run still finishes
- [ ] Stub model test: a stub that tries to finish with a claim missed is told which one, works it and then finishes. A stub that ignores three reminders ends the run, and the output names the claims it missed
- [ ] Stub model test: when several claims are handed over in one reply, they are worked one after another, never at the same time
- [ ] Stub model test: when the queue agent's own model fails for good, the run ends with a summary saying why and no claim is in progress
- [ ] pytest covers the command line: `uv run -m agent`, `--cap 5` and `CLM-1001`. A claim id together with `--cap` is refused
- [ ] `curl -s localhost:8000/api/instructions` returns `queue` and `claim`, and the instructions page shows both with no input or button on it
- [ ] `npm run check` passes

## Phase 5: The to-do list on the dashboard

Add the run panel to the queue page.

- [ ] vitest: the panel before any run, during one and after one with its summary. Each of the four item statuses has its label
- [ ] vitest, with fake timers: the list changes on the page as items are updated, without a reload
- [ ] e2e: the test starts a run and writes a list through the API. The queue page shows it, then shows an item move from To do to In progress to Done, then the summary, all without a reload. It goes in `agent.spec.ts`, whose tests run one after another, because starting a run puts back claims that other tests have in progress
- [ ] Browser: screenshots of the queue page in light and dark mode follow `BRAND.md`, with the to-do statuses in Cerulean, Marigold, Sea Green and Raspberry
- [ ] Browser: `browser_console_messages` shows no errors on any page
- [ ] `npm run check` passes

## Phase 6: A live run of five claims

Reseed, run five claims on the default model with the queue page open, and bring the documents up to date.

- [ ] Live: `uv run -m agent --cap 5` finishes on its own and prints a line per claim and a summary
- [ ] Live, in the browser: snapshots of the queue page during the run show the list appearing, an item in progress and items being ticked off. At the end every item is done or left for a handler, and matches its claim's state in the table
- [ ] Live: afterwards 20 claims are `waiting` and none is `in_progress`
- [ ] Live: each decided claim has steps for the contents and the sections it read, a section relied on, and a reason of two or three sentences
- [ ] Live: every approval over $1,000 is waiting for sign-off with no payment, and every other approval is paid exactly its payout
- [ ] Live: a run stopped partway through a claim leaves nothing stuck. The next `uv run -m agent --cap 1` puts the claim back in the queue, and it shows the interruption as a step
- [ ] `docs/SPEC.md`, `docs/TECH_STACK.md` and `docs/STATUS.md` describe the product as it now is, with the new commands and the results of the live run
- [ ] `npm run check` passes

## Not in this plan

- Scoring decisions against `data/evals/`. The brief doesn't ask for it, and the process says not to open that folder unless asked. The live run shows that the harness works, not how accurate it is.
- A way for a handler to decide a claim that was left for them. The dashboard shows which claims those are, and reseeding clears them.
- Working claims in parallel, or starting a run from the dashboard.
