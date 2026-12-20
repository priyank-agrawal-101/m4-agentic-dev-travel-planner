import { test, expect, type Page } from "@playwright/test";
import { readFile, mkdir } from "node:fs/promises";

async function open(page: Page) {
  await page.goto("/");
  await expect(page.getByText("Fixture mode", { exact: true })).toBeVisible();
}
async function plan(page: Page, budget = "5000") {
  await open(page);
  await page.getByRole("button", { name: "Use example", exact: true }).click();
  await page.getByLabel("Total trip budget (AED)").fill(budget);
  await page.getByRole("button", { name: "Plan my trip" }).click();
}
test("checked itinerary, keyboard days, source dialog, exports and refresh recovery", async ({
  page,
  context,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  let starts = 0;
  page.on("request", (r) => {
    if (r.method() === "POST" && r.url().endsWith("/api/v1/runs")) starts++;
  });
  await plan(page);
  await expect(
    page.getByText("Review passed · Within your budget"),
  ).toBeVisible();
  await expect(page.getByText("AED 3,775.75", { exact: true })).toBeVisible();
  const tab = page.getByRole("tab", { name: "Day 1", exact: true });
  await tab.focus();
  await page.keyboard.press("ArrowRight");
  await expect(
    page.getByRole("tab", { name: "Day 2", exact: true }),
  ).toBeFocused();
  await expect(
    page.getByRole("tab", { name: "Day 2", exact: true }),
  ).toHaveAttribute("aria-selected", "true");
  const source = page
    .getByRole("button", { name: "Sources & assumptions ↗" })
    .first();
  await source.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await expect(source).toBeFocused();
  const downloaded = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSON" }).click();
  const download = await downloaded;
  const path = await download.path();
  const result = JSON.parse(await readFile(path!, "utf8"));
  expect(result.status).toBe("completed");
  expect(result.budget.planning_total_aed).toBe("3775.75");
  const pdfDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download PDF" }).click();
  const pdf = await pdfDownload;
  expect(pdf.suggestedFilename()).toMatch(/\.pdf$/);
  expect((await readFile((await pdf.path())!)).subarray(0, 5).toString()).toBe(
    "%PDF-",
  );
  const references = await page.evaluate(() =>
    JSON.parse(sessionStorage.getItem("dubai-planner-reference")!),
  );
  expect(Object.keys(references).sort()).toEqual(["runId", "submissionId"]);
  await page.reload();
  await expect(
    page.getByText("Review passed · Within your budget"),
  ).toBeVisible();
  expect(starts).toBe(1);
  const cookies = await context.cookies();
  expect(cookies.find((c) => c.name === "dubai_session")?.httpOnly).toBe(true);
  expect(errors).toEqual([]);
});
test("missing essentials clarify the same run and preserve the draft", async ({
  page,
}) => {
  await open(page);
  await page
    .getByLabel("What does your ideal trip look like?")
    .fill("A cultural trip to Dubai");
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await expect(
    page.getByRole("heading", { name: "A little more detail before we plan." }),
  ).toBeVisible();
  const before = await page.evaluate(
    () => JSON.parse(sessionStorage.getItem("dubai-planner-reference")!).runId,
  );
  await page.getByLabel("Duration days", { exact: true }).fill("4");
  await page.getByLabel("Total budget aed", { exact: true }).fill("5000");
  await page.getByRole("button", { name: "Continue this plan" }).click();
  await expect(
    page.getByText("Review passed · Within your budget"),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () =>
        JSON.parse(sessionStorage.getItem("dubai-planner-reference")!).runId,
    ),
  ).toBe(before);
  await expect(
    page.getByLabel("What does your ideal trip look like?"),
  ).toHaveValue("A cultural trip to Dubai");
});
test("genuine preference conflict uses normal choices and resumes the same run", async ({
  page,
}) => {
  await open(page);
  await page
    .getByLabel("What does your ideal trip look like?")
    .fill("Preference clarification fixture: Dubai culture.");
  await page.getByLabel("Days", { exact: true }).fill("4");
  await page.getByLabel("Total trip budget (AED)").fill("5000");
  await page.getByRole("button", { name: "Shopping", exact: true }).click();
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await expect(
    page.getByRole("heading", { name: "A little more detail before we plan." }),
  ).toBeVisible();
  const before = await page.evaluate(
    () => JSON.parse(sessionStorage.getItem("dubai-planner-reference")!).runId,
  );
  await page.getByRole("checkbox", { name: "Shopping", exact: true }).check();
  await page.getByRole("button", { name: "Continue this plan" }).click();
  await expect(
    page.getByText("Review passed · Within your budget", { exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () =>
        JSON.parse(sessionStorage.getItem("dubai-planner-reference")!).runId,
    ),
  ).toBe(before);
});
test("real fixture budget revision and an impossible budget remain honest", async ({
  page,
}) => {
  await plan(page, "3400");
  await expect(
    page.getByText("Review passed · Within your budget"),
  ).toBeVisible();
  await expect(page.getByRole("region", { name: "Revision 1" })).toBeVisible();
  await expect(
    page.getByText("AED 3,152.05", { exact: true }).first(),
  ).toBeVisible();
  await page.getByLabel("Total trip budget (AED)").fill("1");
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await expect(
    page.getByText("Some constraints could not be satisfied", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Over your budget", { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Export JSON" })).toBeVisible();
});
test("lost start response resolves its submission and does not generate twice", async ({
  page,
}) => {
  await open(page);
  let posts = 0;
  await page.route("**/api/v1/runs", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    posts++;
    await route.fetch();
    await route.abort("connectionreset");
  });
  await page.getByRole("button", { name: "Use example", exact: true }).click();
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await expect(
    page.getByText("Review passed · Within your budget"),
  ).toBeVisible();
  expect(posts).toBe(1);
});
test("read failures preserve a previous result and the edited brief", async ({
  page,
}) => {
  await plan(page);
  await expect(
    page.getByText("Review passed · Within your budget"),
  ).toBeVisible();
  await page
    .getByLabel("What does your ideal trip look like?")
    .fill("A quieter second trip to Dubai");
  await page.route("**/api/v1/runs/*", async (route) => {
    if (
      route.request().method() === "GET" &&
      !route.request().url().includes("/result") &&
      !route.request().url().includes("/events")
    )
      return route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "backend_unavailable", message: "Offline" },
        }),
      });
    return route.continue();
  });
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(
    page.getByText("Previous plan · Your new request is being checked."),
  ).toBeVisible();
  await expect(page.getByText("AED 3,775.75", { exact: true })).toBeVisible();
  await expect(
    page.getByLabel("What does your ideal trip look like?"),
  ).toHaveValue("A quieter second trip to Dubai");
});
test("proxy strips spoofed identity, denies cross-session reads and arbitrary routes", async ({
  page,
  browser,
}) => {
  await plan(page);
  await expect(
    page.getByText("Review passed · Within your budget"),
  ).toBeVisible();
  const ref = await page.evaluate(() =>
    JSON.parse(sessionStorage.getItem("dubai-planner-reference")!),
  );
  const other = await browser.newContext();
  await other.request.get("http://localhost:3055/api/v1/health");
  const denied = await other.request.get(
    `http://localhost:3055/api/v1/runs/${ref.runId}/result`,
    {
      headers: {
        "X-Session-Id": "00000000-0000-0000-0000-000000000000",
        "X-Backend-Service-Token": "spoofed",
      },
    },
  );
  expect(denied.status()).toBe(404);
  expect(
    (await page.request.get("/api/v1/anything/https://example.com")).status(),
  ).toBe(404);
  const cross = await page.request.post("/api/v1/runs", {
    headers: {
      Origin: "https://untrusted.example",
      "Idempotency-Key": crypto.randomUUID(),
    },
    data: {
      submission_id: crypto.randomUUID(),
      request_text: "Dubai",
      structured_inputs: {},
    },
  });
  expect(cross.status()).toBe(401);
  await other.close();
});
test("invalid fields, example protection, native dialog and reduced motion", async ({
  page,
}) => {
  await open(page);
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await expect(
    page.getByText("Describe your Dubai trip before submitting."),
  ).toBeVisible();
  await expect(
    page.getByLabel("What does your ideal trip look like?"),
  ).toBeFocused();
  await page
    .getByLabel("What does your ideal trip look like?")
    .fill("Keep my original request");
  await page.getByRole("button", { name: "Use example", exact: true }).click();
  await expect(
    page.getByLabel("What does your ideal trip look like?"),
  ).toHaveValue("Keep my original request");
  await page.emulateMedia({ reducedMotion: "reduce" });
  const about = page.getByRole("button", { name: "How it works" });
  await about.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(about).toBeFocused();
});
test("an uncertain start after refresh requires lookup, not a new submission", async ({
  page,
}) => {
  await open(page);
  let posts = 0;
  await page.route("**/api/v1/submissions/*", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "backend_unavailable", message: "Lookup unavailable" },
      }),
    }),
  );
  await page.route("**/api/v1/runs", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    posts++;
    await route.fetch();
    await route.abort("connectionreset");
  });
  await page.getByRole("button", { name: "Use example", exact: true }).click();
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Check previous request first" }),
  ).toBeDisabled();
  expect(posts).toBe(1);
  await page.unroute("**/api/v1/submissions/*");
  await page.getByRole("button", { name: "Check planning status" }).click();
  await expect(
    page.getByText("Review passed · Within your budget", { exact: true }),
  ).toBeVisible();
  expect(posts).toBe(1);
});
for (const [status, code, label] of [
  [
    "unsupported_request",
    "unsupported_request",
    "This request is outside the supported scope",
  ],
  ["failed", "provider_unavailable", "Planning could not complete"],
])
  test(`stored ${status} result keeps its draft and honest status`, async ({
    page,
  }) => {
    await page.route("**/api/v1/runs/*/result", async (route) => {
      const response = await route.fetch(),
        value = await response.json();
      value.status = status;
      value.failure = { code, message: "Controlled adverse fixture outcome" };
      await route.fulfill({ response, json: value });
    });
    await plan(page);
    await expect(page.getByText(label, { exact: true })).toBeVisible();
    await expect(
      page.getByText("Review passed · Within your budget", { exact: true }),
    ).not.toBeVisible();
    await expect(
      page.getByRole("button", { name: "Export JSON" }),
    ).toBeVisible();
    await expect(
      page.getByText("Controlled adverse fixture outcome"),
    ).toBeVisible();
  });
test("long stop names and missing evidence stay readable at 390px", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 1100 });
  const longName =
    "A very long Dubai neighborhood name " + "heritage".repeat(55);
  await page.route("**/api/v1/runs/*/result", async (route) => {
    const response = await route.fetch(),
      value = await response.json();
    value.days[0].stops[0].name = longName;
    value.sources = [];
    await route.fulfill({ response, json: value });
  });
  await plan(page);
  await expect(
    page.getByText("Review passed · Within your budget", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: longName, exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page
    .getByRole("button", { name: "Sources & assumptions ↗" })
    .first()
    .click();
  await expect(
    page.getByText(
      "No source record was supplied for this detail. Treat it as an assumption and inspect the review warnings.",
    ),
  ).toBeVisible();
  await page.keyboard.press("Escape");
});
test("tampered session cookies do not recover another session's result", async ({
  page,
  context,
}) => {
  await plan(page);
  await expect(
    page.getByText("Review passed · Within your budget", { exact: true }),
  ).toBeVisible();
  const reference = await page.evaluate(() =>
    JSON.parse(sessionStorage.getItem("dubai-planner-reference")!),
  );
  const cookie = (await context.cookies()).find(
    (c) => c.name === "dubai_session",
  )!;
  await context.addCookies([
    {
      ...cookie,
      value:
        cookie.value.slice(0, -1) + (cookie.value.endsWith("0") ? "1" : "0"),
    },
  ]);
  const denied = await page.request.get(
    `/api/v1/runs/${reference.runId}/result`,
  );
  expect(denied.status()).toBe(404);
  expect(denied.headers()["cache-control"]).toBe("no-store");
});
test("proxy rejects oversized bodies and invalid idempotency keys", async ({
  page,
}) => {
  await open(page);
  const common = {
    Origin: "http://localhost:3055",
    "Content-Type": "application/json",
    "Idempotency-Key": crypto.randomUUID(),
  };
  expect(
    (
      await page.request.post("/api/v1/runs", {
        headers: common,
        data: "x".repeat(70000),
      })
    ).status(),
  ).toBe(413);
  expect(
    (
      await page.request.post("/api/v1/runs", {
        headers: { ...common, "Idempotency-Key": "not valid" },
        data: {
          submission_id: crypto.randomUUID(),
          request_text: "Dubai",
          structured_inputs: {},
        },
      })
    ).status(),
  ).toBe(422);
});
for (const width of [390, 768, 1280, 1440])
  test(`layout at ${width}px keeps the brief above the itinerary`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 1100 });
    await plan(page);
    await expect(
      page.getByText("Review passed · Within your budget"),
    ).toBeVisible();
    const geometry = await page.evaluate(() => ({
      scroll: document.documentElement.scrollWidth,
      width: innerWidth,
      brief: document.getElementById("trip-brief")!.getBoundingClientRect()
        .bottom,
      result: document.getElementById("result-title")!.getBoundingClientRect()
        .top,
    }));
    expect(geometry.scroll).toBeLessThanOrEqual(geometry.width);
    expect(geometry.brief).toBeLessThan(geometry.result);
    await mkdir("../data/runtime/phase-5-browser", { recursive: true });
    await page.screenshot({
      path: `../data/runtime/phase-5-browser/layout-${width}.png`,
      fullPage: true,
    });
  });

test("seven-day beach trip keeps breakfast, lunch and dinner within budget", async ({
  page,
  context,
}) => {
  await open(page);
  await page.getByRole("button", { name: "Use example", exact: true }).click();
  await page.getByLabel("Days", { exact: true }).fill("7");
  await page.getByLabel("Total trip budget (AED)").fill("10000");
  await page.getByLabel("Travelers", { exact: true }).fill("2");
  await page.getByRole("button", { name: "Culture", exact: true }).click();
  await page.getByRole("button", { name: "Local food", exact: true }).click();
  await page
    .getByText("Dates, accommodation and must-haves", { exact: true })
    .click();
  await page.getByLabel("Pace", { exact: true }).selectOption("relaxed");
  await page.getByRole("button", { name: "Plan my trip" }).click();
  await expect(
    page.getByText("Review passed · Within your budget", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("tab", { name: "Day 7", exact: true }),
  ).toBeVisible();
  const reference = await page.evaluate(() =>
    JSON.parse(sessionStorage.getItem("dubai-planner-reference")!),
  );
  const response = await context.request.get(
    `/api/v1/runs/${reference.runId}/result`,
  );
  expect(response.ok()).toBe(true);
  const result = await response.json();
  expect(result.status).toBe("completed");
  expect(Number(result.budget.planning_total_aed)).toBeLessThanOrEqual(10000);
  for (const day of result.days) {
    const meals = day.stops.filter(
      (stop: { role: string }) => stop.role === "meal",
    );
    expect(meals).toHaveLength(3);
    for (const meal of meals)
      expect(meal.cost_line_ids.length).toBeGreaterThan(0);
  }
});
