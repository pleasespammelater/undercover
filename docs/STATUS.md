# Status

The claims pilot is being built from `docs/PLAN.md`. Phases 1 to 5 of 6 are done.

- `backend/`: the business data in SQLite, the operations that read the claims and the records behind them, and the rules for deciding, paying and signing off a claim
- `agent/`: the UnderCover Agent. It reads a claim, decides it, pays it when the rules allow, and records each step through the backend's API
- `dashboard/`: the claims queue, a page for each claim with its records, decision, sign-off and the agent's steps, and the agent's instructions. The pages check for changes every two seconds

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173. The backend loads its data on first start, and http://localhost:8000/docs lists its operations.
- `uv run -m backend.seed`: reset the queue to 25 waiting claims.
- `uv run -m agent`: the agent works every waiting claim in queue order. The backend must be running, and `OPENROUTER_API_KEY` must be in `.env`.
- `uv run -m agent CLM-1001`: the agent works one claim.
- `npm run check`: run every check.

The agent's instructions are in `backend/instructions.md`. The database is `backend/undercover.db`, or the file named in `UNDERCOVER_DB`.

If a run is killed before it can put its claim back, the claim stays in progress. Release it with the `release_claim` operation at http://localhost:8000/docs.
