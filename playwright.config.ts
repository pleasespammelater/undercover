import { defineConfig } from "@playwright/test";

// The tests have their own ports and database, so they never touch the claims
// that npm run dev is showing.
const BACKEND_URL = "http://127.0.0.1:8100";
const DASHBOARD_URL = "http://localhost:5273";

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  outputDir: "e2e/test-results",
  reporter: "list",
  use: { baseURL: DASHBOARD_URL },
  webServer: [
    {
      command:
        "uv run -m backend.seed && uv run -m uvicorn backend.main:app --port 8100",
      url: `${BACKEND_URL}/api/health`,
      env: { UNDERCOVER_DB: "e2e/e2e.db" },
      reuseExistingServer: false,
    },
    {
      command: "npx vite dashboard --port 5273 --strictPort",
      url: DASHBOARD_URL,
      env: { BACKEND_URL },
      reuseExistingServer: false,
    },
  ],
});
