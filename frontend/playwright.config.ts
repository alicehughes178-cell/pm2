import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

// Tests run against the FastAPI server, which serves the static build in out/.
// They use their own port and database file, so they never touch the app you
// run day to day on port 8000, and a stale server can never be reused.
// Set PLAYWRIGHT_CHANNEL=msedge to use an installed Edge instead of Chromium.
const port = 8100;

export default defineConfig({
  testDir: "./tests",
  // One user, one board, one database: tests reset and change the same board,
  // so they must run one at a time.
  workers: 1,
  timeout: 60_000,
  expect: {
    timeout: 10_000,
  },
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: "retain-on-failure",
  },
  webServer: {
    command: `uv run uvicorn app.main:app --host 127.0.0.1 --port ${port}`,
    cwd: "../backend",
    url: `http://127.0.0.1:${port}/api/hello`,
    reuseExistingServer: false,
    env: { PM_DB_PATH: path.resolve(__dirname, "../backend/data/e2e.db") },
    timeout: 120_000,
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], channel: process.env.PLAYWRIGHT_CHANNEL },
    },
  ],
});
