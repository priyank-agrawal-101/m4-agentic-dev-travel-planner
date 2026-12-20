"use client";
import { useEffect, useRef } from "react";
import type { Evidence, Schemas, Source } from "@/lib/contracts";
import { date, humanize, money, safeUrl } from "@/lib/format";
import styles from "./planner.module.css";

export type Detail = {
  title: string;
  sources?: Source[];
  sourceIds?: string[];
  evidence?: Evidence;
  costs?: Schemas["CostLine"][];
  price?: Schemas["PriceEstimate"];
  assumptions?: Schemas["Assumption"][];
  about?: boolean;
  allSources?: boolean;
};
export function DetailDialog({
  detail,
  onDismiss,
}: {
  detail?: Detail;
  onDismiss: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null),
    opener = useRef<HTMLElement | null>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (detail && !dialog.open) {
      opener.current =
        document.activeElement instanceof HTMLElement
          ? document.activeElement
          : null;
      dialog.showModal();
    } else if (!detail && dialog.open) {
      dialog.close();
      opener.current?.focus();
    }
  }, [detail]);
  const sources = (detail?.sources ?? []).filter(
    (source) =>
      detail?.allSources ||
      detail?.sourceIds?.includes(source.source_id) ||
      detail?.evidence?.source_ids?.includes(source.source_id),
  );
  const missing = (
    detail?.sourceIds ??
    detail?.evidence?.source_ids ??
    []
  ).filter((id) => !sources.some((source) => source.source_id === id));
  return (
    <dialog
      ref={ref}
      aria-labelledby="detail-title"
      onCancel={(event) => {
        event.preventDefault();
        onDismiss();
      }}
      onClose={onDismiss}
    >
      <div className={styles.dialogHeader}>
        <h2 id="detail-title">{detail?.title}</h2>
        <button
          type="button"
          className={styles.dialogClose}
          aria-label="Close details"
          onClick={onDismiss}
        >
          ×
        </button>
      </div>
      {detail?.about && (
        <>
          <p>
            Dubai AI Travel Planner brings five roles together: understanding
            your brief, destination research, logistics, budget and review.
          </p>
          <p>
            It builds 1–7-day Dubai trips from a reviewed local catalog, checks
            the whole-party AED budget and revises supported choices when
            constraints fail.
          </p>
          <p>
            Prices, routes and many opening windows are planning estimates. The
            result keeps source evidence, assumptions and unresolved issues
            visible. Hotels are recommendations, never reservations. Flights are
            excluded by default.
          </p>
          <p>
            Fixture mode uses scripted providers; AI mode uses configured model
            providers. Exports read the stored plan.
          </p>
        </>
      )}
      {detail?.evidence && (
        <div className={styles.notice}>
          <strong>
            {humanize(detail.evidence.kind)} ·{" "}
            {humanize(detail.evidence.review_status ?? "unverified")}
          </strong>
          <p>
            Freshness: {humanize(detail.evidence.freshness ?? "unknown")}.
            Reviewed {date(detail.evidence.last_reviewed_at)}.
          </p>
          {detail.evidence.estimate_method && (
            <p>Method: {detail.evidence.estimate_method}</p>
          )}
          {(detail.evidence.assumptions ?? []).map((note, i) => (
            <p key={i}>{note}</p>
          ))}
        </div>
      )}
      {(detail?.costs ?? []).map((line) => (
        <div key={line.cost_line_id} className={styles.source}>
          <strong>{line.description}</strong>
          <p>
            {money(line.total.low)}–{money(line.total.high)} · {line.quantity} ×{" "}
            {humanize(line.basis)}
          </p>
          <small>
            Unit range: {money(line.unit_price.low)}–
            {money(line.unit_price.high)}. {humanize(line.evidence.kind)}.
          </small>
          {line.evidence.estimate_method && (
            <p>{line.evidence.estimate_method}</p>
          )}
          {(line.evidence.assumptions ?? []).map((note, i) => (
            <small key={i}>{note}</small>
          ))}
        </div>
      ))}
      {detail?.price && (
        <div className={styles.source}>
          <strong>
            {money(detail.price.amount.low)}–{money(detail.price.amount.high)}{" "}
            per {humanize(detail.price.basis)}
          </strong>
          {detail.price.applicability && (
            <p>
              {detail.price.applicability.product} · Valid{" "}
              {date(detail.price.applicability.valid_from)} to{" "}
              {date(detail.price.applicability.valid_to)}
            </p>
          )}
          {(detail.price.conditions ?? []).map((note, i) => (
            <p key={i}>{note}</p>
          ))}
        </div>
      )}
      {!detail?.about && !sources.length && (
        <p>
          No source record was supplied for this detail. Treat it as an
          assumption and inspect the review warnings.
        </p>
      )}
      {sources.map((source) => (
        <div key={source.source_id} className={styles.source}>
          <strong>{source.publisher}</strong>
          {safeUrl(source.url) ? (
            <a
              href={safeUrl(source.url)}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open source ↗
            </a>
          ) : (
            <p>No source URL supplied.</p>
          )}
          <small>
            Retrieved {date(source.retrieved_at)} · {humanize(source.origin)}
          </small>
          {source.license_or_usage_note && (
            <small>{source.license_or_usage_note}</small>
          )}
          {(source.effective_from || source.effective_to) && (
            <small>
              Effective {date(source.effective_from)} to{" "}
              {date(source.effective_to)}
            </small>
          )}
        </div>
      ))}
      {!!missing.length && (
        <p>
          Some referenced source records are missing: {missing.join(", ")}.
          Confirm before travel.
        </p>
      )}
      {!!detail?.assumptions?.length && (
        <>
          <h3>Plan assumptions</h3>
          <ul className={styles.dialogList}>
            {detail.assumptions.map((assumption, i) => (
              <li key={i}>{assumption.message}</li>
            ))}
          </ul>
        </>
      )}
    </dialog>
  );
}
