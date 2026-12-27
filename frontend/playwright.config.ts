import { existsSync } from "node:fs";

import { defineConfig, devices } from "@playwright/test";

const API = "http://127.0.0.1:8010";
const APP = "http://127.0.0.1:3010";
const VENV_PYTHON = "../backend/.venv/bin/python";
const python = process.env.E2E_PYTHON ?? (existsSync(VENV_PYTHON) ? VENV_PYTHON : "python3");

// Its own build directory, because the API address is fixed when the app is built.
const env = { NEXT_DIST_DIR: ".next/e2e", NEXT_PUBLIC_API_URL: API };

export default defineConfig({
  testDir: "./e2e",
  // One database and one user, so the tests take turns.
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  reporter: [["list"]],
  expect: { timeout: 10_000 },
  use: {
    ...devices["Desktop Chrome"],
    baseURL: APP,
    timezoneId: "Asia/Kolkata",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "with demo data", testIgnore: /first-launch/ },
    { name: "first launch", testMatch: /first-launch/, dependencies: ["with demo data"] },
  ],
  webServer: [
    { command: `${python} e2e/serve_api.py`, url: `${API}/api/health`, timeout: 90_000 },
    {
      command: "npx next build && npx next start --hostname 127.0.0.1 --port 3010",
      url: APP,
      env,
      timeout: 240_000,
    },
  ],
});
