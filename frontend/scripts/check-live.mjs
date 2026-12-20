import { chromium } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";

const origin = process.env.LIVE_FRONTEND_ORIGIN ?? "http://localhost:3000";
const directory = new URL("../../data/runtime/phase-5-live/", import.meta.url);
await mkdir(directory, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
try {
  const context = await browser.newContext({
      viewport: { width: 1440, height: 1100 },
    }),
    page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(origin);
  await page
    .getByText("AI planning", { exact: true })
    .waitFor({ timeout: 15000 });
  await page
    .getByLabel("What does your ideal trip look like?")
    .fill(
      "Plan a 4-day trip to Dubai for one adult with a total party budget of AED 5000 excluding flights. I enjoy culture, local food and beaches. Use affordable accommodation.",
    );
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await page.locator("#result-title").waitFor({ timeout: 120000 });
  const reference = await page.evaluate(() =>
    JSON.parse(sessionStorage.getItem("dubai-planner-reference")),
  );
  const response = await context.request.get(
    `${origin}/api/v1/runs/${reference.runId}/result`,
  );
  const result = await response.json();
  const eventResponse = await context.request.get(
      `${origin}/api/v1/runs/${reference.runId}/events?limit=100`,
    ),
    eventPage = await eventResponse.json();
  await writeFile(
    new URL("result.json", directory),
    JSON.stringify(result, null, 2) + "\n",
  );
  await writeFile(
    new URL("events.json", directory),
    JSON.stringify(eventPage, null, 2) + "\n",
  );
  await page.screenshot({
    path: new URL("desktop.png", directory).pathname,
    fullPage: true,
  });
  const summary = {
    mode: "live",
    status: result.status,
    total_aed: result.budget?.planning_total_aed,
    days: result.days?.length,
    revisions: result.revisions?.length,
    events: eventPage.events?.length,
    fallbacks: eventPage.events?.filter((e) => e.event_type === "data_fallback")
      .length,
    blocking_issue_codes: result.review?.issues
      .filter((i) => i.severity === "blocking")
      .map((i) => i.code),
    failure: result.failure,
    browser_errors: errors,
  };
  await writeFile(
    new URL("verification.json", directory),
    JSON.stringify(summary, null, 2) + "\n",
  );
  console.log(JSON.stringify(summary, null, 2));
  if (result.status !== "completed" || errors.length) process.exitCode = 2;
} finally {
  await browser.close();
}
