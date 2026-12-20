"use client";
import { useRef, useState } from "react";
import { usePlanner } from "@/lib/use-planner";
import { exportResult } from "@/lib/api";
import { DubaiArt } from "./art";
import { TripForm } from "./trip-form";
import { Results } from "./results";
import { DetailDialog, type Detail } from "./detail-dialog";
import { Progress } from "./progress";
import { Clarification } from "./clarification";
import styles from "./planner.module.css";

export function Planner() {
  const planner = usePlanner();
  const itineraryRef = useRef<HTMLElement>(null);
  const [hasInputs, setHasInputs] = useState(false);
  const [detail, setDetail] = useState<Detail>(),
    [exportError, setExportError] = useState("");
  const working = [
    "submitting",
    "queued",
    "running",
    "clarification_required",
  ].includes(planner.phase);
  const showItinerary = hasInputs || working || Boolean(planner.result);
  return (
    <div className={styles.container}>
      <header className={styles.header}>
        <a href="#trip-brief" className={styles.brand}>
          <span className={styles.brandIcon} aria-hidden="true">
            D
          </span>
          <span>
            Dubai, at your pace.<small>AI TRAVEL PLANNER</small>
          </span>
        </a>
        <nav className={styles.nav} aria-label="Main navigation">
          <a href="#trip-brief">Plan a trip</a>
          <button
            type="button"
            className={styles.link}
            onClick={() =>
              setDetail({ title: "A thoughtful plan, together.", about: true })
            }
          >
            How it works
          </button>
          <span className={styles.badge}>
            {planner.mode === "fixture"
              ? "Fixture mode"
              : planner.mode === "live"
                ? "AI planning"
                : "Connecting"}
          </span>
        </nav>
      </header>
      <main>
        <section className={styles.hero}>
          <div>
            <p className={styles.eyebrow}>
              A city of possibilities. A plan that fits.
            </p>
            <h1>Dubai, at your pace.</h1>
            <p>
              Culture by the creek. A taste of local life. Room for the coast.
              One practical plan for your interests and budget.
            </p>
          </div>
          <DubaiArt />
        </section>
        {planner.mode === "fixture" && (
          <div className={styles.notice}>
            <strong>Fixture mode · No live AI calls.</strong> Add days and a
            budget, or answer clarification. Itineraries use the reviewed local
            catalog and scripted providers.
          </div>
        )}
        {(planner.error || exportError) && (
          <div className={styles.error} role="alert">
            <p>{planner.error || exportError}</p>
            <div className={styles.errorActions}>
              {planner.error && (
                <button
                  type="button"
                  className={styles.link}
                  onClick={() => planner.checkStatus()}
                >
                  Check planning status
                </button>
              )}
              {(planner.uncertain || planner.phase === "failed") && (
                <button
                  type="button"
                  className={styles.link}
                  onClick={planner.newRequest}
                >
                  Start a new request
                </button>
              )}
              {exportError && (
                <button
                  className={styles.link}
                  onClick={() => setExportError("")}
                >
                  Dismiss export error
                </button>
              )}
            </div>
          </div>
        )}
        {planner.storageNote && (
          <p className={styles.notice} role="status">
            {planner.storageNote}
          </p>
        )}
        <TripForm
          onHasInputsChange={setHasInputs}
          disabled={
            !planner.mode ||
            working ||
            (planner.uncertain && !planner.canRetryStart)
          }
          label={
            planner.phase === "submitting"
              ? "Confirming request…"
              : working
                ? "Planning in progress"
                : planner.uncertain
                  ? planner.canRetryStart
                    ? "Retry same request"
                    : "Check previous request first"
                  : "Plan my trip"
          }
          onSubmit={async (input) => {
            const submission = planner.submit(input);
            requestAnimationFrame(() => {
              itineraryRef.current?.focus({ preventScroll: true });
              itineraryRef.current?.scrollIntoView({
                behavior: window.matchMedia("(prefers-reduced-motion: reduce)")
                  .matches
                  ? "auto"
                  : "smooth",
                block: "start",
              });
            });
            await submission;
          }}
        />
        <section
          id="itinerary"
          ref={itineraryRef}
          className={styles.itinerary}
          aria-label="Your itinerary"
          tabIndex={-1}
          hidden={!showItinerary}
        >
          {planner.status?.clarification_questions?.length &&
          (planner.phase === "clarification_required" ||
            planner.phase === "submitting") ? (
            <Clarification
              key={planner.status.run_version}
              status={planner.status}
              disabled={planner.phase === "submitting"}
              onSubmit={planner.resume}
            />
          ) : null}
          {working && (
            <Progress
              phase={planner.phase}
              status={planner.status}
              events={planner.events}
              elapsed={planner.elapsed}
            />
          )}
          {planner.result ? (
            <Results
              key={planner.result.run_id}
              result={planner.result}
              previous={
                !!planner.runId && planner.runId !== planner.result.run_id
              }
              onDetail={setDetail}
              onExport={async (format) => {
                setExportError("");
                try {
                  await exportResult(planner.result!.run_id, format);
                } catch (error) {
                  setExportError(
                    error instanceof Error ? error.message : "Export failed.",
                  );
                }
              }}
            />
          ) : (
            <div className={styles.workspace}>
              <section
                className={`${styles.card} ${styles.empty}`}
                aria-labelledby="empty-title"
              >
                <p className={styles.eyebrow}>Made around your brief</p>
                <h2 id="empty-title">
                  Good days begin with a little direction.
                </h2>
                <p>
                  Your day plans, transportation and review will appear here
                  after you submit. You can inspect sources and export the
                  stored result.
                </p>
                <div className={styles.emptyLine} aria-hidden="true" />
                <div className={styles.emptyLine} aria-hidden="true" />
              </section>
              <aside className={styles.card}>
                <p className={styles.eyebrow}>A budget you can understand</p>
                <h3 style={{ marginTop: 12 }}>Every part of the trip.</h3>
                <p className={styles.help}>
                  Accommodation, food, transportation, activities and
                  contingency, with clear AED estimates.
                </p>
                <p className={styles.help}>
                  The whole party. Flights excluded.
                </p>
              </aside>
            </div>
          )}
        </section>
        {!working && planner.events.length > 0 && (
          <Progress
            phase={planner.phase}
            status={planner.status}
            events={planner.events}
            elapsed={planner.elapsed}
          />
        )}
      </main>
      <footer className={styles.footer}>
        <p>Dubai AI Travel Planner · Source-aware estimates, never bookings.</p>
        <p>1–7 days · AED party budget · Asia/Dubai</p>
      </footer>
      <DetailDialog detail={detail} onDismiss={() => setDetail(undefined)} />
    </div>
  );
}
