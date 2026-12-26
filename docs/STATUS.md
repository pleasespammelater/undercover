# Status

The claims pilot is being built from `docs/PLAN.md`. Phase 1 of 6 is done.

- `backend/`: the business data in SQLite, and the operations that read the claims, policies, claim history, policy wording and the agent's instructions
- `agent/`: a hello-world skeleton
- `dashboard/`: a page that shows whether the backend is up

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173. The backend loads its data on first start, and http://localhost:8000/docs lists its operations.
- `uv run -m backend.seed`: reset the queue to 25 waiting claims.
- `npm run check`: run every check.

The database is `backend/undercover.db`, or the file named in `UNDERCOVER_DB`.
