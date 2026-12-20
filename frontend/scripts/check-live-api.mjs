// Opt-in real-provider browser/API evaluation; run from frontend/.
import { chromium } from "@playwright/test";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createHash, randomUUID } from "node:crypto";
import { resolve } from "node:path";

const origin = process.env.LIVE_FRONTEND_ORIGIN ?? "http://localhost:3066";
const directory = resolve(
  process.env.LIVE_EVIDENCE_DIR ??
    "../data/runtime/live-api-validation/original",
);
const phase = process.env.LIVE_PHASE ?? "smoke";
const chosen = process.env.LIVE_CASE;
const gap = Number(process.env.LIVE_CASE_GAP_MS ?? 20000);
if (
  !["smoke", "core", "resume"].includes(phase) ||
  !Number.isFinite(gap) ||
  gap < 0 ||
  gap > 60000
)
  throw new Error("Invalid live evaluation settings");
const url = new URL(origin);
if (url.origin !== origin || !["localhost", "127.0.0.1"].includes(url.hostname))
  throw new Error("Use an exact owned localhost origin");
await mkdir(directory, { recursive: true });
const save = (name, value) =>
  writeFile(resolve(directory, name), JSON.stringify(value, null, 2) + "\n", {
    mode: 0o600,
  });
const hash = (value) =>
  createHash("sha256").update(JSON.stringify(value)).digest("hex");
const browser = await chromium.launch({ channel: "chrome" });
const rows = [];
const recovery = {};
const cases = {
  baseline: {
    text: "Plan a four-day trip to Dubai for one adult with a total party budget of AED 5000, flights excluded. I enjoy culture, local food and beaches. Use affordable accommodation.",
    days: 4,
    budget: 5000,
    travelers: 1,
    status: "completed",
  },
  "tight-budget": {
    text: "Plan four days in Dubai for one adult with a total party budget of AED 3400 excluding flights. I enjoy culture, local food and beaches and need affordable accommodation.",
    days: 4,
    budget: 3400,
    travelers: 1,
    status: "completed",
  },
  "one-day": {
    text: "Plan one day in Dubai for one adult, total party budget AED 1000 excluding flights. I enjoy culture. No hotel night is needed.",
    days: 1,
    budget: 1000,
    travelers: 1,
    status: "completed",
  },
  "seven-day": {
    text: "Plan seven days in Dubai for two adults, total party budget AED 10000 excluding flights. We enjoy beaches and want affordable accommodation and a relaxed pace.",
    days: 7,
    budget: 10000,
    travelers: 2,
    status: "completed",
  },
  clarification: {
    text: "A cultural trip to Dubai.",
    pause: true,
    status: "awaiting_input",
  },
  conflict: {
    text: "Plan four days in Dubai for one adult with AED 5000 excluding flights, culture, local food and beaches.",
    fieldDays: "1",
    answers: { duration_days: "4" },
    days: 4,
    budget: 5000,
    travelers: 1,
    status: "completed",
  },
  impossible: {
    text: "Plan four days in Dubai for one adult with a total party budget of AED 1, excluding flights. I enjoy culture, local food and beaches.",
    days: 4,
    budget: 1,
    travelers: 1,
    status: "constraints_unresolved",
  },
  unsupported: {
    text: "Plan four days in Paris, France, for one adult with a total budget of AED 5000 excluding flights. The destination is Paris.",
    status: "unsupported_request",
  },
};
const minor = (value) => Math.round(Number(value) * 100);
async function waitStatus(context, page, previousVersion = 0) {
  let reference;
  for (let i = 0; i < 240; i++) {
    reference = await page.evaluate(() =>
      JSON.parse(sessionStorage.getItem("dubai-planner-reference") ?? "null"),
    );
    if (reference?.runId) {
      const response = await context.request.get(
        `${origin}/api/v1/runs/${reference.runId}`,
      );
      if (response.ok()) {
        const status = await response.json();
        if (
          status.result_available ||
          (status.status === "awaiting_input" &&
            status.run_version > previousVersion)
        )
          return { reference, status };
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error("No terminal/clarification status within 120 seconds");
}
async function answer(context, page, status, answers) {
  await page.locator("#clarification-title").waitFor({ timeout: 15000 });
  for (const question of status.clarification_questions) {
    if (!(question.field in answers))
      throw new Error(`Unexpected clarification: ${question.field}`);
    await page
      .locator(`#answer-${question.question_id}`)
      .fill(answers[question.field]);
  }
  await page.getByRole("button", { name: "Continue this plan" }).click();
  return waitStatus(context, page, status.run_version);
}
async function capture(
  context,
  page,
  name,
  state,
  spec,
  started,
  errors,
  starts,
  lastStart,
  lastResume,
) {
  const { reference, status } = state;
  const response = await context.request.get(
    `${origin}/api/v1/runs/${reference.runId}/result`,
  );
  if (!response.ok()) throw new Error(`Result HTTP ${response.status()}`);
  const result = await response.json();
  const eventsResponse = await context.request.get(
    `${origin}/api/v1/runs/${reference.runId}/events?limit=100`,
  );
  const eventPage = await eventsResponse.json();
  const checks = {
    status: result.status === spec.status,
    browser_errors: errors.length === 0,
    ordered_unique_events:
      new Set(eventPage.events.map((e) => e.event_id)).size ===
      eventPage.events.length,
  };
  if (spec.days && result.requirements) {
    checks.requirements =
      result.requirements.duration_days === spec.days &&
      Number(result.requirements.total_budget_aed) === spec.budget &&
      result.requirements.travelers === spec.travelers;
  }
  if (result.status === "completed") {
    checks.days = result.days.length === spec.days;
    checks.three_meals_each_day = result.days.every(
      (d) => d.stops.filter((s) => s.role === "meal").length === 3,
    );
    checks.budget = Number(result.budget.planning_total_aed) <= spec.budget;
    checks.cost_reconciliation =
      result.budget.categories.reduce((n, c) => n + minor(c.amount.high), 0) ===
        minor(result.budget.subtotal.high) &&
      minor(result.budget.subtotal.high) +
        minor(result.budget.contingency_aed) ===
        minor(result.budget.planning_total_aed);
    checks.review =
      result.review.passed &&
      !result.review.issues.some((i) => i.severity === "blocking");
    checks.evidence =
      result.sources.length > 0 && result.assumptions.length > 0;
    checks.real_provider = !result.assumptions.some(
      (a) => a.code === "EXECUTION_MODE",
    );
    checks.five_roles =
      new Set(eventPage.events.map((e) => e.agent_role).filter(Boolean)).size >=
      5;
    const attractions = result.days.flatMap((d) =>
      d.stops.filter((s) => s.role === "attraction").map((s) => s.place_id),
    );
    checks.unique_attractions =
      new Set(attractions).size === attractions.length;
    if (spec.days === 1) checks.no_hotel = result.accommodation === null;
  }
  if (name === "impossible")
    checks.no_relaxation =
      Number(result.requirements?.total_budget_aed) === 1 &&
      result.review?.issues.some(
        (i) => i.code === "BUDGET_EXCEEDED" && i.severity === "blocking",
      ) &&
      status.attempt <= 2;
  for (const format of ["json", "markdown", "pdf"]) {
    const exported = await context.request.get(
      `${origin}/api/v1/runs/${reference.runId}/export?format=${format}`,
    );
    checks[`export_${format}`] = exported.ok();
    if (exported.ok()) {
      if (format === "json")
        checks.export_json = hash(await exported.json()) === hash(result);
      else if (format === "pdf") {
        const data = await exported.body();
        checks.export_pdf =
          exported.headers()["content-type"] === "application/pdf" &&
          data.subarray(0, 5).toString() === "%PDF-";
        await writeFile(resolve(directory, `${name}.pdf`), data, {
          mode: 0o600,
        });
      } else checks.export_markdown = (await exported.text()).includes("Dubai");
    }
  }
  if (lastStart) {
    const duplicate = await context.request.post(`${origin}/api/v1/runs`, {
      headers: { Origin: origin, "Idempotency-Key": lastStart.key },
      data: lastStart.body,
    });
    checks.duplicate_start =
      duplicate.ok() && (await duplicate.json()).run_id === reference.runId;
  }
  if (lastResume) {
    const duplicate = await context.request.post(
      `${origin}/api/v1/runs/${reference.runId}/clarifications`,
      {
        headers: { Origin: origin, "Idempotency-Key": lastResume.key },
        data: lastResume.body,
      },
    );
    checks.duplicate_resume =
      duplicate.ok() && (await duplicate.json()).run_id === reference.runId;
  }
  if (name === "baseline") {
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
        `${origin}/api/v1/runs/${reference.runId}${path}`,
      );
      checks[`isolation${path}`] = denied.status() === 404;
    }
    await other.close();
    const before = starts();
    await page.reload();
    await page.locator("#result-title").waitFor({ timeout: 15000 });
    checks.reload_no_start = starts() === before;
    const again = await context.request.get(
      `${origin}/api/v1/runs/${reference.runId}/result`,
    );
    checks.reload_same_result = hash(await again.json()) === hash(result);
    await page.setViewportSize({ width: 390, height: 844 });
    checks.mobile_no_overflow = await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    );
    const invalid = await context.request.post(`${origin}/api/v1/runs`, {
      headers: { Origin: origin, "Idempotency-Key": randomUUID() },
      data: {
        submission_id: randomUUID(),
        request_text: "Dubai",
        structured_inputs: { duration_days: 8, total_budget_aed: "5000" },
      },
    });
    checks.invalid_duration = invalid.status() === 422;
  }
  const row = {
    case: name,
    run_id: reference.runId,
    status: result.status,
    passed: Object.values(checks).every(Boolean),
    wall_seconds: Math.round((performance.now() - started) / 10) / 100,
    total_aed: result.budget?.planning_total_aed,
    days: result.days.length,
    revisions: result.revisions.length,
    fallbacks: eventPage.events
      .filter((e) => e.event_type === "data_fallback")
      .map((e) => e.summary),
    node_duration_ms: eventPage.events
      .filter((e) => e.duration_ms !== null)
      .map((e) => ({ node: e.node, attempt: e.attempt, ms: e.duration_ms })),
    failure: result.failure,
    blocking_issues: result.review?.issues.filter(
      (i) => i.severity === "blocking",
    ),
    checks,
    errors,
  };
  await save(`${name}-result.json`, result);
  await save(`${name}-events.json`, eventPage);
  await save(`${name}-session.json`, {
    origin,
    reference,
    storageState: await context.storageState(),
    resultHash: hash(result),
    eventsHash: hash(eventPage),
  });
  await save(`${name}-verification.json`, row);
  rows.push(row);
  console.log(JSON.stringify(row));
}
async function run(name, spec, saved) {
  const started = performance.now();
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1100 },
    ...(saved ? { storageState: saved.storageState } : {}),
  });
  const page = await context.newPage();
  const errors = [];
  let starts = 0,
    lastStart,
    lastResume;
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().endsWith("/api/v1/runs")) {
      starts++;
      lastStart = {
        body: request.postDataJSON(),
        key: request.headers()["idempotency-key"],
      };
    }
    if (
      request.method() === "POST" &&
      request.url().endsWith("/clarifications")
    )
      lastResume = {
        body: request.postDataJSON(),
        key: request.headers()["idempotency-key"],
      };
  });
  try {
    if (saved)
      await page.addInitScript(
        (reference) =>
          sessionStorage.setItem(
            "dubai-planner-reference",
            JSON.stringify(reference),
          ),
        saved.reference,
      );
    await page.goto(origin);
    await page
      .getByText("AI planning", { exact: true })
      .waitFor({ timeout: 15000 });
    let state;
    if (saved) {
      const before = await context.request.get(
        `${origin}/api/v1/runs/${saved.reference.runId}/events?limit=100`,
      );
      recovery.clarification_events_preserved =
        hash(await before.json()) === saved.eventsHash;
      state = await waitStatus(context, page);
      recovery.clarification_same_run =
        state.reference.runId === saved.reference.runId;
      state = await answer(context, page, state.status, {
        duration_days: "4",
        total_budget_aed: "5000",
      });
    } else {
      await page
        .getByLabel("What does your ideal trip look like?")
        .fill(spec.text);
      if (spec.fieldDays)
        await page.getByLabel("Days", { exact: true }).fill(spec.fieldDays);
      await page.getByRole("button", { name: "Plan my trip" }).click();
      state = await waitStatus(context, page);
      if (spec.pause) {
        const fields = state.status.clarification_questions
          .map((q) => q.field)
          .sort();
        const eventResponse = await context.request.get(
          `${origin}/api/v1/runs/${state.reference.runId}/events?limit=100`,
        );
        const eventPage = await eventResponse.json();
        await save("paused.json", {
          origin,
          reference: state.reference,
          status: state.status,
          storageState: await context.storageState(),
          eventsHash: hash(eventPage),
        });
        const row = {
          case: name,
          run_id: state.reference.runId,
          status: state.status.status,
          passed:
            state.status.status === "awaiting_input" &&
            JSON.stringify(fields) ===
              JSON.stringify(["duration_days", "total_budget_aed"]),
          wall_seconds: Math.round((performance.now() - started) / 10) / 100,
          questions: fields,
        };
        rows.push(row);
        await save("clarification-paused-verification.json", row);
        console.log(JSON.stringify(row));
        return;
      }
      if (spec.answers && state.status.status === "awaiting_input")
        state = await answer(context, page, state.status, spec.answers);
    }
    await page.locator("#result-title").waitFor({ timeout: 15000 });
    await capture(
      context,
      page,
      name,
      state,
      spec,
      started,
      errors,
      () => starts,
      lastStart,
      lastResume,
    );
  } catch (error) {
    const row = {
      case: name,
      passed: false,
      error: error.message,
      browser_errors: errors,
      wall_seconds: Math.round((performance.now() - started) / 10) / 100,
    };
    rows.push(row);
    await save(`${name}-verification.json`, row);
    console.log(JSON.stringify(row));
  } finally {
    await context.close();
  }
}
try {
  const healthContext = await browser.newContext();
  const health = await healthContext.request.get(`${origin}/api/v1/health`);
  if (!health.ok() || (await health.json()).execution_mode !== "live")
    throw new Error("Backend is not ready in live mode");
  await healthContext.close();
  if (phase === "resume") {
    for (const name of ["baseline", "one-day", "seven-day"]) {
      try {
        const session = JSON.parse(
          await readFile(resolve(directory, `${name}-session.json`), "utf8"),
        );
        const context = await browser.newContext({
          storageState: session.storageState,
        });
        const result = await context.request.get(
          `${origin}/api/v1/runs/${session.reference.runId}/result`,
        );
        const events = await context.request.get(
          `${origin}/api/v1/runs/${session.reference.runId}/events?limit=100`,
        );
        recovery[`stored-${name}`] =
          result.ok() &&
          events.ok() &&
          hash(await result.json()) === session.resultHash &&
          hash(await events.json()) === session.eventsHash;
        await context.close();
      } catch {
        recovery[`stored-${name}`] = false;
      }
    }
    const paused = JSON.parse(
      await readFile(resolve(directory, "paused.json"), "utf8"),
    );
    await run(
      "clarification-resumed",
      { status: "completed", days: 4, budget: 5000, travelers: 1 },
      paused,
    );
  }
  const names = chosen
    ? [chosen]
    : phase === "smoke"
      ? ["baseline"]
      : phase === "core"
        ? ["baseline", "one-day", "seven-day", "clarification"]
        : ["conflict", "impossible", "unsupported"];
  for (const [index, name] of names.entries()) {
    if (index > 0 || phase === "resume")
      await new Promise((resolve) => setTimeout(resolve, gap));
    if (!cases[name]) throw new Error("Unknown live case");
    await run(name, cases[name]);
  }
  const summary = {
    phase,
    origin,
    execution_mode: "live",
    passed:
      rows.every((r) => r.passed) && Object.values(recovery).every(Boolean),
    recovery,
    cases: rows,
  };
  await save(`${phase}-verification.json`, summary);
  console.log(JSON.stringify(summary, null, 2));
  if (!summary.passed) process.exitCode = 1;
} finally {
  await browser.close();
}
