import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  timeout: 45000,
  expect: { timeout: 15000 },
  reporter: [
    ["list"],
    ["json", { outputFile: "../data/runtime/phase-5-browser/results.json" }],
  ],
  use: {
    baseURL: "http://localhost:3055",
    channel: "chrome",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: "../.venv/bin/python ../scripts/serve_phase5_fixture.py",
      url: "http://127.0.0.1:8015/health",
      reuseExistingServer: false,
      timeout: 30000,
    },
    {
      command: "npm run start -- --port 3055",
      url: "http://localhost:3055",
      reuseExistingServer: false,
      timeout: 30000,
      env: {
        BACKEND_URL: "http://127.0.0.1:8015",
        APP_ORIGIN: "http://localhost:3055",
        BACKEND_SERVICE_TOKEN: "b".repeat(32),
        SESSION_SIGNING_SECRET: "s".repeat(32),
      },
    },
  ],
});
