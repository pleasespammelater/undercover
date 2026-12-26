# Status

The claims pilot in `docs/SPEC.md` is built, following `docs/PLAN.md`.

- `backend/`: the business data in SQLite, the operations that read the claims and the records behind them, and the rules for deciding, paying and signing off a claim. A payout over $1,000 can't be paid until a handler signs it off.
- `agent/`: the UnderCover Agent. It reads a claim, decides it, pays it when the rules allow, and records each step, all through the backend's API. It works from the policy wording and doesn't use the claims manual.
- `dashboard/`: the claims queue, a page for each claim with its records, decision, sign-off and the agent's steps, and the agent's instructions. The queue, a claim and its steps check for changes every two seconds, and pause while the tab is hidden. The policy, claim history, handlers and instructions load once, when their page opens.
- `e2e/`: tests of the main journeys. They play the agent's part through the API, on their own ports (8100 and 5273) and database.

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard at http://localhost:5173. The backend loads its data on first start, and http://localhost:8000/docs lists its operations.
- `uv run -m agent`: the agent works every waiting claim in queue order. The backend must be running, and `OPENROUTER_API_KEY` must be in `.env`.
- `uv run -m agent CLM-1001`: the agent works one claim.
- `uv run -m backend.seed`: reset the queue to 25 waiting claims.
- `npm run check`: run every check.

## Good to know

- The agent's instructions are in `backend/instructions.md`. An edit applies to its next claim.
- The database is `backend/undercover.db`, or the file named in `UNDERCOVER_DB`.
- If a run is killed before it can put its claim back, the claim stays in progress. Release it with the `release_claim` operation at http://localhost:8000/docs.
