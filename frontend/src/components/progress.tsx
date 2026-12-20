import type { ExecutionEvent, RunStatus } from "@/lib/contracts";
import { humanize } from "@/lib/format";
import type { Phase } from "@/lib/use-planner";
import styles from "./planner.module.css";
const roles = [
  "orchestrator",
  "destination",
  "logistics",
  "budget",
  "review",
] as const;
const labels = {
  orchestrator: "Your brief",
  destination: "Destinations",
  logistics: "Logistics",
  budget: "Budget",
  review: "Review",
};
export function Progress({
  phase,
  status,
  events,
  elapsed,
}: {
  phase: Phase;
  status?: RunStatus;
  events: ExecutionEvent[];
  elapsed: number;
}) {
  const working = ["queued", "running", "submitting"].includes(phase);
  return (
    <section
      className={`${styles.card} ${styles.progress}`}
      aria-label="Planning activity"
    >
      <div className={styles.progressHeader}>
        <div>
          <h2>
            {working
              ? "Bringing your Dubai days together."
              : "How your plan came together."}
          </h2>
          <p className={styles.muted} role="status">
            {phase === "queued"
              ? "Queued for planning"
              : phase === "running"
                ? `${humanize(status?.current_agent ?? "planning")} is working`
                : phase === "submitting"
                  ? "Confirming your request"
                  : phase === "clarification_required"
                    ? "Waiting for your clarification"
                    : "Stored planning activity"}
            {status?.attempt ? ` · Revision ${status.attempt}` : ""}
          </p>
        </div>
        {working && (
          <small className={styles.muted}>
            {elapsed}s elapsed since request
          </small>
        )}
      </div>
      <div className={styles.agentGrid}>
        {roles.map((role) => {
          const latest = [...events]
            .reverse()
            .find(
              (e) =>
                e.agent_role === role &&
                (e.event_type === "node_started" ||
                  e.event_type === "node_completed"),
            );
          const active = latest?.event_type === "node_started",
            done = latest?.event_type === "node_completed";
          return (
            <div
              key={role}
              className={`${styles.agent} ${active ? styles.agentActive : done ? styles.agentDone : ""}`}
            >
              <strong>{labels[role]}</strong>
              <span>
                {active ? "Working" : done ? "Stage finished" : "Waiting"}
              </span>
            </div>
          );
        })}
      </div>
      {!!events.length && (
        <details className={styles.activity}>
          <summary>Agent activity · {events.length} events</summary>
          {events.map((event) => (
            <div className={styles.event} key={event.event_id}>
              <small>
                {humanize(event.agent_role ?? "planner")} · Attempt{" "}
                {event.attempt} ·{" "}
                {new Date(event.timestamp).toLocaleTimeString("en", {
                  hour: "2-digit",
                  minute: "2-digit",
                  timeZone: "Asia/Dubai",
                })}
              </small>
              <p>{event.summary}</p>
              {(event.issues ?? []).map((issue, i) => (
                <p
                  key={i}
                  className={
                    issue.severity === "blocking" ? styles.danger : styles.muted
                  }
                >
                  {issue.message}
                </p>
              ))}
            </div>
          ))}
        </details>
      )}
    </section>
  );
}
