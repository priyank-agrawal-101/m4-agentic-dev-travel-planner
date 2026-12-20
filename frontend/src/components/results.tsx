"use client";
import { useState } from "react";
import type { PlanningResult, Schemas } from "@/lib/contracts";
import { clock, date, humanize, money } from "@/lib/format";
import type { Detail } from "./detail-dialog";
import styles from "./planner.module.css";

export function Results({
  result,
  onDetail,
  onExport,
  previous,
}: {
  result: PlanningResult;
  onDetail: (value: Detail) => void;
  onExport: (format: "json" | "markdown" | "pdf") => Promise<void>;
  previous: boolean;
}) {
  const [selected, setSelected] = useState(0),
    [exporting, setExporting] = useState(false);
  const days = result.days ?? [],
    day = days[selected] ?? days[0],
    budget = result.budget,
    requirements = result.requirements;
  const lines = result.cost_lines ?? [],
    sources = result.sources ?? [],
    blocking = (result.review?.issues ?? []).filter(
      (issue) => issue.severity === "blocking",
    ),
    warnings = (result.review?.issues ?? []).filter(
      (issue) => issue.severity === "warning",
    );
  const detailForCosts = (title: string, costs: Schemas["CostLine"][]) =>
    onDetail({
      title,
      costs,
      sources,
      sourceIds: [
        ...new Set(costs.flatMap((line) => line.evidence.source_ids ?? [])),
      ],
      evidence: costs[0]?.evidence,
    });
  async function download(format: "json" | "markdown" | "pdf") {
    setExporting(true);
    try {
      await onExport(format);
    } finally {
      setExporting(false);
    }
  }
  function selectDay(next: number, focus = false) {
    setSelected(next);
    if (focus)
      requestAnimationFrame(() =>
        document.getElementById(`day-tab-${next}`)?.focus(),
      );
  }
  const status =
    result.status === "completed"
      ? "Review passed · Within your budget"
      : result.status === "constraints_unresolved"
        ? "Some constraints could not be satisfied"
        : result.status === "unsupported_request"
          ? "This request is outside the supported scope"
          : "Planning could not complete";
  return (
    <div className={styles.workspace}>
      <section className={styles.result} aria-labelledby="result-title">
        {previous && (
          <p className={styles.previous}>
            Previous plan · Your new request is being checked.
          </p>
        )}
        <div className={styles.resultHeader}>
          <p className={styles.eyebrow}>Your trip, day by day</p>
          <h2 id="result-title">
            {result.status === "completed"
              ? "A little culture. A little coast."
              : result.status === "constraints_unresolved"
                ? "Your draft, with a few open questions."
                : "Your available planning result."}
          </h2>
          <div className={styles.resultMeta}>
            {requirements && (
              <>
                <span>{requirements.duration_days} days in Dubai</span>
                <span>
                  {requirements.travelers ?? 1} traveler
                  {(requirements.travelers ?? 1) !== 1 ? "s" : ""}
                </span>
                <span>{humanize(requirements.pace ?? "balanced")} pace</span>
                <span>{money(requirements.total_budget_aed)} party budget</span>
              </>
            )}
            {result.assumptions?.some((a) => a.code === "EXECUTION_MODE") && (
              <span>Fixture result</span>
            )}
          </div>
          <div className={styles.toolbar}>
            <span
              className={`${styles.status} ${result.status !== "completed" ? styles.danger : ""}`}
            >
              <span aria-hidden="true">
                {result.status === "completed" ? "✓" : "!"}
              </span>
              <span>{status}</span>
            </span>
            <div className={styles.exportButtons}>
              <button
                className={styles.outline}
                type="button"
                disabled={exporting}
                onClick={() => download("pdf")}
              >
                Download PDF ↓
              </button>
              <button
                className={styles.outline}
                type="button"
                disabled={exporting}
                onClick={() => download("json")}
              >
                Export JSON ↓
              </button>
              <button
                className={styles.outline}
                type="button"
                disabled={exporting}
                onClick={() => download("markdown")}
              >
                Markdown ↓
              </button>
            </div>
          </div>
        </div>
        {result.failure && (
          <div className={styles.error}>
            <strong>{humanize(result.failure.code)}</strong>
            <p>{result.failure.message}</p>
          </div>
        )}
        {!!days.length && (
          <>
            <div
              role="tablist"
              aria-label="Itinerary days"
              className={styles.dayTabs}
            >
              {days.map((item, index) => (
                <button
                  key={item.day}
                  id={`day-tab-${index}`}
                  role="tab"
                  aria-selected={selected === index}
                  tabIndex={selected === index ? 0 : -1}
                  aria-controls="day-panel"
                  className={styles.dayTab}
                  onClick={() => selectDay(index)}
                  onKeyDown={(event) => {
                    let next = index;
                    if (event.key === "ArrowRight")
                      next = (index + 1) % days.length;
                    else if (event.key === "ArrowLeft")
                      next = (index + days.length - 1) % days.length;
                    else if (event.key === "Home") next = 0;
                    else if (event.key === "End") next = days.length - 1;
                    else return;
                    event.preventDefault();
                    selectDay(next, true);
                  }}
                >
                  Day {item.day}
                </button>
              ))}
            </div>
            {day && (
              <div
                className={styles.card}
                id="day-panel"
                role="tabpanel"
                aria-labelledby={`day-tab-${selected}`}
                tabIndex={0}
              >
                <div className={styles.dayHeader}>
                  <div>
                    <h3>{day.theme}</h3>
                    <p>
                      {day.date
                        ? date(day.date)
                        : "Undated trip · Confirm opening hours before travel"}
                    </p>
                  </div>
                  <span className={styles.dayNumber} aria-hidden="true">
                    {String(day.day).padStart(2, "0")}
                  </span>
                </div>
                <div className={styles.timeline}>
                  {(day.stops ?? []).map((stop) => {
                    const costs = lines.filter((line) =>
                      stop.cost_line_ids?.includes(line.cost_line_id),
                    );
                    return (
                      <div key={stop.stop_id}>
                        {(day.transit_legs ?? [])
                          .filter(
                            (leg) => leg.destination_stop_id === stop.stop_id,
                          )
                          .map((leg) => (
                            <div className={styles.transit} key={leg.leg_id}>
                              <span>
                                {clock(leg.start)}–{clock(leg.end)} ·{" "}
                                {humanize(leg.estimate.mode)} ·{" "}
                                {leg.estimate.duration_minutes.low}–
                                {leg.estimate.duration_minutes.high} min
                              </span>
                              <br />
                              <button
                                className={styles.link}
                                type="button"
                                onClick={() =>
                                  onDetail({
                                    title: "Transportation evidence",
                                    evidence: leg.estimate.evidence,
                                    sources,
                                    costs: lines.filter((line) =>
                                      leg.cost_line_ids?.includes(
                                        line.cost_line_id,
                                      ),
                                    ),
                                  })
                                }
                              >
                                Estimated route · Source & method ↗
                              </button>
                            </div>
                          ))}
                        <div className={styles.stop}>
                          <div className={styles.time}>
                            <time>{clock(stop.start)}</time>
                            <small>to {clock(stop.end)}</small>
                          </div>
                          <span className={styles.marker} aria-hidden="true" />
                          <div>
                            <h4>{stop.name}</h4>
                            {stop.reason && <p>{stop.reason}</p>}
                            <div className={styles.stopMeta}>
                              <span>{humanize(stop.role)}</span>
                              {costs.map((cost) => (
                                <span key={cost.cost_line_id}>
                                  {money(cost.total.high)} estimate
                                </span>
                              ))}
                              <button
                                type="button"
                                className={styles.link}
                                onClick={() => detailForCosts(stop.name, costs)}
                              >
                                Sources & assumptions ↗
                              </button>
                            </div>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
                {(day.notes ?? []).map((note, i) => (
                  <p key={i} className={styles.help}>
                    {note}
                  </p>
                ))}
              </div>
            )}
          </>
        )}
        {!days.length && (
          <div className={styles.card}>
            <p>
              No defensible day plan was available. The failure and review
              details are preserved below.
            </p>
          </div>
        )}
        {(result.revisions ?? []).map((revision) => (
          <section
            className={styles.revision}
            key={revision.revision}
            aria-label={`Revision ${revision.revision}`}
          >
            <h3>A better fit, after a second look.</h3>
            <p>
              Revision {revision.revision} ·{" "}
              {revision.issue_codes.map(humanize).join(", ")}
            </p>
            <div className={styles.comparison}>
              <div>
                Before
                <strong>
                  {revision.before_total_aed
                    ? money(revision.before_total_aed)
                    : "Not available"}
                </strong>
              </div>
              <div>
                After
                <strong>
                  {revision.after_total_aed
                    ? money(revision.after_total_aed)
                    : "Not available"}
                </strong>
              </div>
            </div>
            {revision.changes.map((change, i) => (
              <p key={i}>{change.description}</p>
            ))}
            <p>
              {revision.unresolved_issue_codes?.length
                ? `Still unresolved: ${revision.unresolved_issue_codes.map(humanize).join(", ")}`
                : "No blocking issues remained after this revision."}
            </p>
          </section>
        ))}
        <section
          className={`${styles.card} ${styles.review}`}
          aria-labelledby="review-title"
        >
          <h3 id="review-title">Review & uncertainties</h3>
          <p className={styles.muted}>
            {result.review?.passed
              ? "Deterministic checks passed for this draft."
              : "Review found constraints needing attention."}{" "}
            Prices and routes remain estimates where labeled.
          </p>
          {blocking.map((issue, i) => (
            <div key={i} className={`${styles.issue} ${styles.blocking}`}>
              <strong>{humanize(issue.code)}</strong>
              <p>{issue.message}</p>
              {issue.suggested_action && <p>{issue.suggested_action}</p>}
              {!!issue.affected_ids?.length && (
                <small>
                  Affected:{" "}
                  {issue.affected_ids
                    .map(
                      (id) =>
                        days
                          .flatMap((d) => d.stops ?? [])
                          .find((s) => s.stop_id === id)?.name ??
                        lines.find((l) => l.cost_line_id === id)?.description ??
                        humanize(id),
                    )
                    .join(", ")}
                </small>
              )}
            </div>
          ))}
          {!!warnings.length && (
            <details>
              <summary>
                {warnings.length} estimate and evidence warnings
              </summary>
              {warnings.map((issue, i) => (
                <div className={styles.issue} key={i}>
                  <strong>{humanize(issue.code)}</strong>
                  <p>{issue.message}</p>
                </div>
              ))}
            </details>
          )}
          {(result.review?.qualitative_notes ?? []).map((note, i) => (
            <p className={styles.help} key={i}>
              {note}
            </p>
          ))}
          <button
            type="button"
            className={styles.link}
            onClick={() =>
              onDetail({
                title: "Sources & plan assumptions",
                sources,
                allSources: true,
                assumptions: result.assumptions ?? [],
              })
            }
          >
            Inspect all sources & assumptions ↗
          </button>
        </section>
      </section>
      <aside className={styles.rail} aria-label="Budget and accommodation">
        {budget ? (
          <section className={styles.card} aria-labelledby="budget-title">
            <h3 id="budget-title" className={styles.eyebrow}>
              Your estimated budget
            </h3>
            <div className={styles.total}>
              {money(budget.planning_total_aed)}
            </div>
            <p className={styles.help}>
              Whole party · Includes contingency
              <br />
              Flights excluded
            </p>
            <div
              className={`${styles.remaining} ${Number(budget.remaining_aed) < 0 ? styles.over : ""}`}
            >
              <span>
                {Number(budget.remaining_aed) < 0
                  ? "Over your budget"
                  : "Room in your budget"}
              </span>
              <strong>{money(Math.abs(Number(budget.remaining_aed)))}</strong>
            </div>
            {budget.categories.map((category) => (
              <div className={styles.category} key={category.category}>
                <button
                  type="button"
                  className={styles.link}
                  onClick={() =>
                    detailForCosts(
                      `${humanize(category.category)} costs`,
                      lines.filter(
                        (line) => line.category === category.category,
                      ),
                    )
                  }
                >
                  {humanize(category.category)}
                </button>
                <strong>{money(category.amount.high)}</strong>
              </div>
            ))}
            <div className={styles.budgetRule}>
              <div className={styles.category}>
                <span>Subtotal</span>
                <strong>{money(budget.subtotal.high)}</strong>
              </div>
              <div className={styles.category}>
                <span>Contingency</span>
                <strong>{money(budget.contingency_aed)}</strong>
              </div>
            </div>
            <p className={styles.help}>
              Conservative high estimates. No live price or availability
              guarantee.
            </p>
          </section>
        ) : (
          <section className={styles.card}>
            <h3>Budget not available</h3>
            <p className={styles.help}>
              Missing costs are not treated as free.
            </p>
          </section>
        )}
        <section className={`${styles.card} ${styles.stay}`}>
          <p className={styles.eyebrow}>Your base</p>
          {result.accommodation ? (
            <>
              <h3>{result.accommodation.option.name}</h3>
              <p>
                {humanize(result.accommodation.option.area_id)} ·{" "}
                {result.accommodation.nights} nights ·{" "}
                {result.accommodation.rooms} room
                {result.accommodation.rooms !== 1 ? "s" : ""}
              </p>
              <p>
                {money(result.accommodation.option.nightly_price.amount.low)}–
                {money(result.accommodation.option.nightly_price.amount.high)}{" "}
                per room-night
              </p>
              <button
                type="button"
                className={styles.link}
                onClick={() =>
                  onDetail({
                    title: "Accommodation estimate",
                    sources,
                    price: result.accommodation!.option.nightly_price,
                    evidence:
                      result.accommodation!.option.nightly_price.evidence,
                    sourceIds:
                      result.accommodation!.option.nightly_price.evidence
                        .source_ids,
                  })
                }
              >
                Stay costs & evidence ↗
              </button>
              <p className={styles.help}>
                An area recommendation, not a reservation.
              </p>
            </>
          ) : (
            <p>
              {requirements?.duration_days === 1
                ? "One-day trip · No hotel nights assumed."
                : "No accommodation estimate was available."}
            </p>
          )}
        </section>
      </aside>
    </div>
  );
}
