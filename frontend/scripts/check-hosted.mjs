// Seed the actual UI/proxy workflow, then re-read it after an operator backend restart.
import { chromium, expect } from "@playwright/test";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createHash, randomUUID } from "node:crypto";
import { resolve } from "node:path";

const origin = process.env.TARGET_FRONTEND_ORIGIN;
if (!origin) throw new Error("Set TARGET_FRONTEND_ORIGIN to the frontend URL");
const url = new URL(origin);
if (
  url.origin !== origin ||
  (url.protocol !== "https:" &&
    !["localhost", "127.0.0.1"].includes(url.hostname))
)
  throw new Error("Use an exact HTTPS origin or owned localhost server");
const local = ["localhost", "127.0.0.1"].includes(url.hostname);
const directory = resolve(
  process.env.HOSTED_EVIDENCE_DIR ?? "../data/runtime/phase-6-hosted",
);
await mkdir(directory, { recursive: true });
const digest = (value) =>
  createHash("sha256").update(JSON.stringify(value)).digest("hex");
const save = (name, value) =>
  writeFile(resolve(directory, name), JSON.stringify(value, null, 2) + "\n", {
    mode: 0o600,
  });
const browser = await chromium.launch({ channel: "chrome" });
const checks = {};
const errors = [];
try {
  if (process.argv.includes("--verify-restart")) {
    const state = JSON.parse(
      await readFile(resolve(directory, "restart-reference.json"), "utf8"),
    );
    if (state.origin !== origin)
      throw new Error("Restart reference belongs to another frontend");
    const context = await browser.newContext({
      storageState: state.storageState,
    });
    const health = await context.request.get(`${origin}/api/v1/health`);
    checks.health = health.ok() && (await health.json()).status === "ok";
    for (const reference of state.runs) {
      const response = await context.request.get(
        `${origin}/api/v1/runs/${reference.runId}/result`,
      );
      checks[`result-${reference.runId}`] =
        response.ok() && digest(await response.json()) === reference.resultHash;
      const events = await context.request.get(
        `${origin}/api/v1/runs/${reference.runId}/events?limit=100`,
      );
      checks[`events-${reference.runId}`] =
        events.ok() && digest(await events.json()) === reference.eventsHash;
      const lookup = await context.request.get(
        `${origin}/api/v1/submissions/${reference.submissionId}`,
      );
      checks[`submission-${reference.runId}`] =
        lookup.ok() && (await lookup.json()).run_id === reference.runId;
    }
    const summary = {
      origin,
      local,
      phase: "read-after-operator-restart",
      passed: Object.values(checks).every(Boolean),
      checks,
    };
    await save("restart-verification.json", summary);
    console.log(JSON.stringify(summary, null, 2));
    if (!summary.passed) process.exitCode = 1;
  } else {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 1100 },
    });
    const page = await context.newPage();
    page.on("pageerror", (error) => errors.push(error.message));
    let starts = 0;
    page.on("request", (request) => {
      if (request.method() === "POST" && request.url().endsWith("/api/v1/runs"))
        starts++;
    });
    await page.goto(origin);
    const health = await context.request.get(`${origin}/api/v1/health`);
    const mode = await health.json();
    checks.health = health.ok() && mode.status === "ok";
    await page
      .getByRole("button", { name: "Use example", exact: true })
      .click();
    await page.getByRole("button", { name: "Plan my trip" }).click();
    await expect(
      page.getByText("Review passed · Within your budget", { exact: true }),
    ).toBeVisible({ timeout: 120000 });
    const references = [];
    async function capture() {
      const reference = await page.evaluate(() =>
        JSON.parse(sessionStorage.getItem("dubai-planner-reference")),
      );
      const response = await context.request.get(
        `${origin}/api/v1/runs/${reference.runId}/result`,
      );
      const result = await response.json();
      expect(response.ok()).toBe(true);
      expect(result.status).toBe("completed");
      expect(result.sources.length).toBeGreaterThan(0);
      const events = await context.request.get(
        `${origin}/api/v1/runs/${reference.runId}/events?limit=100`,
      );
      const eventPage = await events.json();
      expect(events.ok()).toBe(true);
      expect(
        new Set(eventPage.events.map((event) => event.agent_role)).size,
      ).toBeGreaterThanOrEqual(5);
      for (const format of ["json", "markdown", "pdf"]) {
        const exported = await context.request.get(
          `${origin}/api/v1/runs/${reference.runId}/export?format=${format}`,
        );
        expect(exported.ok()).toBe(true);
        if (format === "json") expect(await exported.json()).toEqual(result);
        else if (format === "pdf")
          expect((await exported.body()).subarray(0, 5).toString()).toBe(
            "%PDF-",
          );
        else expect(await exported.text()).toContain("Dubai");
      }
      const lookup = await context.request.get(
        `${origin}/api/v1/submissions/${reference.submissionId}`,
      );
      expect((await lookup.json()).run_id).toBe(reference.runId);
      references.push({
        ...reference,
        resultHash: digest(result),
        eventsHash: digest(eventPage),
      });
      await save(`${reference.runId}-result.json`, result);
      await save(`${reference.runId}-events.json`, eventPage);
      return { reference, result };
    }
    const first = await capture();
    checks.four_days =
      first.result.days.length === 4 &&
      Number(first.result.budget.planning_total_aed) <= 5000;
    await page.getByRole("tab", { name: "Day 1", exact: true }).focus();
    await page.keyboard.press("ArrowRight");
    await expect(
      page.getByRole("tab", { name: "Day 2", exact: true }),
    ).toHaveAttribute("aria-selected", "true");
    const source = page
      .getByRole("button", { name: "Sources & assumptions ↗" })
      .first();
    await source.click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(source).toBeFocused();
    checks.keyboard_sources = true;
    const beforeReload = starts;
    await page.reload();
    await expect(
      page.getByText("Review passed · Within your budget", { exact: true }),
    ).toBeVisible();
    checks.reload_no_start = starts === beforeReload;
    const other = await browser.newContext();
    for (const path of [
      "",
      "/result",
      "/events",
      "/export?format=json",
      "/export?format=markdown",
      "/export?format=pdf",
    ]) {
      const denied = await other.request.get(
        `${origin}/api/v1/runs/${first.reference.runId}${path}`,
      );
      checks[`isolation${path}`] = denied.status() === 404;
    }
    const deniedResume = await other.request.post(
      `${origin}/api/v1/runs/${first.reference.runId}/clarifications`,
      {
        headers: { Origin: origin, "Idempotency-Key": randomUUID() },
        data: {
          submission_id: randomUUID(),
          run_version: 1,
          answers: [{ question_id: "duration_days", answer: "4" }],
        },
      },
    );
    checks.isolation_resume = deniedResume.status() === 404;
    await other.close();
    await page
      .getByLabel("What does your ideal trip look like?")
      .fill("A cultural trip to Dubai");
    await page.getByLabel("Days", { exact: true }).fill("");
    await page.getByLabel("Total trip budget (AED)").fill("");
    await page.getByRole("button", { name: "Plan my trip" }).click();
    await expect(
      page.getByRole("heading", {
        name: "A little more detail before we plan.",
      }),
    ).toBeVisible({ timeout: 120000 });
    const paused = await page.evaluate(() =>
      JSON.parse(sessionStorage.getItem("dubai-planner-reference")),
    );
    await page.reload();
    await expect(
      page.getByRole("heading", {
        name: "A little more detail before we plan.",
      }),
    ).toBeVisible();
    await page.getByLabel("Duration days", { exact: true }).fill("4");
    await page.getByLabel("Total budget aed", { exact: true }).fill("5000");
    await page.getByRole("button", { name: "Continue this plan" }).click();
    await expect(
      page.getByText("Review passed · Within your budget", { exact: true }),
    ).toBeVisible({ timeout: 120000 });
    const resumed = await capture();
    checks.clarification_same_run = paused.runId === resumed.reference.runId;
    const cookie = (await context.cookies()).find(
      (value) => value.name === "dubai_session",
    );
    checks.cookie =
      cookie?.httpOnly && cookie.sameSite === "Lax" && (local || cookie.secure);
    await page.setViewportSize({ width: 390, height: 844 });
    checks.mobile = await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    );
    checks.browser_errors = errors.length === 0;
    await page.screenshot({
      path: resolve(directory, "mobile.png"),
      fullPage: true,
    });
    await save("restart-reference.json", {
      origin,
      storageState: await context.storageState(),
      runs: references,
    });
    const summary = {
      origin,
      local,
      execution_mode: mode.execution_mode,
      phase: "seed",
      passed: Object.values(checks).every(Boolean),
      checks,
      errors,
      starts,
    };
    await save("verification.json", summary);
    console.log(JSON.stringify(summary, null, 2));
    if (!summary.passed) process.exitCode = 1;
  }
} finally {
  await browser.close();
}
