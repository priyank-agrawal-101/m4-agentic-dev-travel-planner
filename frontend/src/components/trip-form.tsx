"use client";
import { useEffect, useState, type FormEvent } from "react";
import type { Interest, Schemas, StartRequest } from "@/lib/contracts";
import styles from "./planner.module.css";

const example =
  "Plan 4 days in Dubai for one adult with AED 5000 excluding flights. I enjoy culture, local food and beaches, with affordable accommodation.";
const interests: [Interest, string][] = [
  ["culture", "Culture"],
  ["local_food", "Local food"],
  ["beaches", "Beaches"],
  ["shopping", "Shopping"],
];
type Draft = {
  text: string;
  days: string;
  budget: string;
  travelers: string;
  start: string;
  end: string;
  arrival: string;
  departure: string;
  stay: string;
  hard: string;
  pace: string;
  interests: Interest[];
};
const empty: Draft = {
  text: "",
  days: "",
  budget: "",
  travelers: "",
  start: "",
  end: "",
  arrival: "",
  departure: "",
  stay: "",
  hard: "",
  pace: "",
  interests: [],
};
export function TripForm({
  disabled,
  label,
  onSubmit,
  onHasInputsChange,
}: {
  disabled: boolean;
  label: string;
  onSubmit: (body: Omit<StartRequest, "submission_id">) => Promise<void>;
  onHasInputsChange: (hasInputs: boolean) => void;
}) {
  const [draft, setDraft] = useState<Draft>(empty),
    [errors, setErrors] = useState<Record<string, string>>({}),
    [showExample, setShowExample] = useState(false);
  const hasInputs = Object.values(draft).some((value) =>
    Array.isArray(value) ? value.length > 0 : value.trim().length > 0,
  );
  useEffect(() => {
    onHasInputsChange(hasInputs);
  }, [hasInputs, onHasInputsChange]);
  const change = (key: keyof Draft, value: string) =>
    setDraft((prior) => ({ ...prior, [key]: value }));
  function fillExample() {
    setDraft({
      ...empty,
      text: example,
      days: "4",
      budget: "5000",
      travelers: "1",
      stay: "affordable",
      interests: ["culture", "local_food", "beaches"],
    });
    setErrors({});
    setShowExample(false);
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    const next: Record<string, string> = {};
    if (!draft.text.trim())
      next.text = "Describe your Dubai trip before submitting.";
    if (
      draft.days &&
      (!Number.isInteger(Number(draft.days)) ||
        Number(draft.days) < 1 ||
        Number(draft.days) > 7)
    )
      next.days = "Choose 1–7 days.";
    if (
      draft.budget &&
      (!/^\d+(?:\.\d{1,2})?$/.test(draft.budget) ||
        !Number.isFinite(Number(draft.budget)) ||
        Number(draft.budget) <= 0)
    )
      next.budget = "Enter a positive AED amount with up to two decimals.";
    if (
      draft.travelers &&
      (!Number.isInteger(Number(draft.travelers)) ||
        Number(draft.travelers) < 1 ||
        Number(draft.travelers) > 50)
    )
      next.travelers = "Choose 1–50 travelers.";
    if (draft.hard.split("\n").some((line) => line.trim().length > 500))
      next.hard = "Keep each must-have under 500 characters.";
    setErrors(next);
    if (Object.keys(next).length) {
      document.getElementById(`brief-${Object.keys(next)[0]}`)?.focus();
      return;
    }
    const fields: Schemas["StructuredInputs"] = {
      interests: draft.interests,
      hard_constraints: [],
      soft_preferences: [],
      transport_preferences: [],
    };
    if (draft.days) fields.duration_days = Number(draft.days);
    if (draft.budget) fields.total_budget_aed = draft.budget;
    if (draft.travelers) fields.travelers = Number(draft.travelers);
    if (draft.start) fields.start_date = draft.start;
    if (draft.end) fields.end_date = draft.end;
    if (draft.arrival) fields.arrival_time = `${draft.arrival}:00`;
    if (draft.departure) fields.departure_time = `${draft.departure}:00`;
    if (draft.stay.trim()) fields.accommodation_preference = draft.stay.trim();
    if (draft.hard.trim())
      fields.hard_constraints = draft.hard
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean);
    if (draft.pace) fields.pace = draft.pace as Schemas["Pace"];
    await onSubmit({
      request_text: draft.text.trim(),
      structured_inputs: fields,
    });
  }
  const field = (
    key: Exclude<keyof Draft, "interests">,
    title: string,
    type = "text",
    props: React.InputHTMLAttributes<HTMLInputElement> = {},
  ) => (
    <div className={styles.field}>
      <label htmlFor={`brief-${key}`}>{title}</label>
      <input
        id={`brief-${key}`}
        type={type}
        value={draft[key]}
        onChange={(e) => change(key, e.target.value)}
        aria-invalid={!!errors[key]}
        aria-describedby={errors[key] ? `error-${key}` : undefined}
        {...props}
      />
      {errors[key] && (
        <p id={`error-${key}`} className={styles.fieldError}>
          {errors[key]}
        </p>
      )}
    </div>
  );
  return (
    <section
      id="trip-brief"
      className={`${styles.card} ${styles.brief}`}
      aria-labelledby="brief-title"
    >
      <form onSubmit={submit} noValidate>
        <div className={styles.sectionHeader}>
          <h2 id="brief-title">Your trip brief</h2>
          <button
            type="button"
            className={styles.link}
            onClick={() =>
              draft.text ? setShowExample((v) => !v) : fillExample()
            }
          >
            Use example
          </button>
        </div>
        <p className={styles.muted}>A few details. A more personal plan.</p>
        {showExample && (
          <div className={styles.example}>
            <p>{example}</p>
            <button type="button" className={styles.link} onClick={fillExample}>
              Use this example instead
            </button>
          </div>
        )}
        <div className={styles.briefGrid}>
          <div className={`${styles.field} ${styles.requestField}`}>
            <label htmlFor="brief-text">
              What does your ideal trip look like?
            </label>
            <textarea
              id="brief-text"
              maxLength={8000}
              rows={4}
              value={draft.text}
              onChange={(e) => change("text", e.target.value)}
              placeholder="A few days by the creek, good local food, a little beach time…"
              aria-invalid={!!errors.text}
              aria-describedby={errors.text ? "error-text" : "request-help"}
            />
            {errors.text && (
              <p id="error-text" className={styles.fieldError} role="alert">
                {errors.text}
              </p>
            )}
            <p id="request-help" className={styles.help}>
              Tell us your pace, interests and must-haves. Dubai only, 1–7 days.
            </p>
          </div>
          <div>
            {field("budget", "Total trip budget (AED)", "number", {
              min: "0.01",
              step: "0.01",
              inputMode: "decimal",
              placeholder: "e.g. 5000",
            })}
            <p className={styles.help}>
              For the whole party, excluding flights.
            </p>
            <div className={styles.smallFields}>
              {field("days", "Days", "number", {
                min: 1,
                max: 7,
                placeholder: "Optional",
              })}
              {field("travelers", "Travelers", "number", {
                min: 1,
                max: 50,
                placeholder: "Optional",
              })}
            </div>
          </div>
          <fieldset className={styles.preferences}>
            <legend className={styles.fieldLabel}>Your interests</legend>
            <div className={styles.chips}>
              {interests.map(([key, title]) => (
                <button
                  key={key}
                  type="button"
                  className={styles.chip}
                  aria-pressed={draft.interests.includes(key)}
                  onClick={() =>
                    setDraft((prior) => ({
                      ...prior,
                      interests: prior.interests.includes(key)
                        ? prior.interests.filter((i) => i !== key)
                        : [...prior.interests, key],
                    }))
                  }
                >
                  {title}
                </button>
              ))}
            </div>
            <p className={styles.help}>
              Optional. Choose what makes a trip yours.
            </p>
          </fieldset>
        </div>
        <details className={styles.advanced}>
          <summary>Dates, accommodation and must-haves</summary>
          <div className={styles.advancedGrid}>
            {field("start", "Start date", "date")}
            {field("end", "End date", "date")}
            <div className={styles.field}>
              <label htmlFor="brief-pace">Pace</label>
              <select
                id="brief-pace"
                value={draft.pace}
                onChange={(e) => change("pace", e.target.value)}
              >
                <option value="">Let the request decide</option>
                <option value="relaxed">Relaxed</option>
                <option value="balanced">Balanced</option>
                <option value="active">Active</option>
              </select>
            </div>
            {field("arrival", "Arrival time", "time")}
            {field("departure", "Departure time", "time")}
            {field("stay", "Accommodation preference", "text", {
              maxLength: 500,
              placeholder: "e.g. affordable",
            })}
            <div className={`${styles.field} ${styles.wide}`}>
              <label htmlFor="brief-hard">Must-haves, one per line</label>
              <textarea
                id="brief-hard"
                rows={2}
                value={draft.hard}
                onChange={(e) => change("hard", e.target.value)}
                placeholder="Include beach time&#10;No taxis"
                aria-invalid={!!errors.hard}
              />
              {errors.hard && (
                <p className={styles.fieldError}>{errors.hard}</p>
              )}
              <p className={styles.help}>
                Unsupported requirements stay visible as unresolved constraints.
              </p>
            </div>
          </div>
        </details>
        <div className={styles.briefFooter}>
          <p className={styles.help}>
            Source-aware estimates · No bookings
            <br />
            Missing essentials can be answered through clarification.
          </p>
          <button className={styles.primary} disabled={disabled} type="submit">
            {label} <span aria-hidden="true">↗</span>
          </button>
        </div>
      </form>
    </section>
  );
}
