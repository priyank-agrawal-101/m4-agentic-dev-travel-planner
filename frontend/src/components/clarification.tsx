"use client";
import { useState } from "react";
import type { RunStatus } from "@/lib/contracts";
import { humanize } from "@/lib/format";
import styles from "./planner.module.css";
const choices: Record<string, [string, string][]> = {
  interests: [
    ["culture", "Culture"],
    ["local_food", "Local food"],
    ["beaches", "Beaches"],
    ["shopping", "Shopping"],
    ["architecture", "Architecture"],
    ["outdoors", "Outdoors"],
  ],
  transport_preferences: [
    ["walking", "Walking"],
    ["public_transport", "Public transport"],
    ["taxi", "Taxi"],
  ],
};
export function Clarification({
  status,
  onSubmit,
  disabled,
}: {
  status: RunStatus;
  onSubmit: (values: Record<string, string>) => Promise<void>;
  disabled: boolean;
}) {
  const [answers, setAnswers] = useState<Record<string, string>>({}),
    [error, setError] = useState("");
  return (
    <section
      className={`${styles.card} ${styles.clarification}`}
      aria-labelledby="clarification-title"
    >
      <h2 id="clarification-title" tabIndex={-1}>
        A little more detail before we plan.
      </h2>
      <p className={styles.muted}>
        Answer the missing or conflicting requirements for this same trip.
      </p>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const questions = status.clarification_questions ?? [];
          if (questions.some((q) => !answers[q.question_id]?.trim())) {
            setError("Please answer every question.");
            return;
          }
          setError("");
          await onSubmit(
            Object.fromEntries(
              questions.map((q) => [
                q.question_id,
                ["hard_constraints", "soft_preferences"].includes(q.field)
                  ? JSON.stringify(
                      answers[q.question_id]
                        .split("\n")
                        .map((line) => line.trim())
                        .filter(Boolean),
                    )
                  : answers[q.question_id],
              ]),
            ),
          );
        }}
      >
        <div className={styles.clarificationFields}>
          {(status.clarification_questions ?? []).map((question) =>
            choices[question.field] ? (
              <fieldset
                key={question.question_id}
                aria-describedby={`question-${question.question_id}`}
              >
                <legend className={styles.fieldLabel}>
                  {humanize(question.field)}
                </legend>
                <p
                  id={`question-${question.question_id}`}
                  className={styles.help}
                >
                  {question.question}
                </p>
                {choices[question.field].map(([value, label]) => (
                  <label className={styles.choice} key={value}>
                    <input
                      type="checkbox"
                      checked={(
                        JSON.parse(
                          answers[question.question_id] ?? "[]",
                        ) as string[]
                      ).includes(value)}
                      onChange={() =>
                        setAnswers((prior) => {
                          const selected = JSON.parse(
                            prior[question.question_id] ?? "[]",
                          ) as string[];
                          return {
                            ...prior,
                            [question.question_id]: JSON.stringify(
                              selected.includes(value)
                                ? selected.filter((item) => item !== value)
                                : [...selected, value],
                            ),
                          };
                        })
                      }
                    />
                    {label}
                  </label>
                ))}
                <button
                  className={styles.link}
                  type="button"
                  onClick={() =>
                    setAnswers((prior) => ({
                      ...prior,
                      [question.question_id]: "[]",
                    }))
                  }
                >
                  Use no preference
                </button>
              </fieldset>
            ) : (
              <div key={question.question_id} className={styles.field}>
                <label htmlFor={`answer-${question.question_id}`}>
                  {humanize(question.field)}
                </label>
                <p
                  className={styles.help}
                  id={`question-${question.question_id}`}
                >
                  {question.question}
                </p>
                {["hard_constraints", "soft_preferences"].includes(
                  question.field,
                ) ? (
                  <textarea
                    id={`answer-${question.question_id}`}
                    rows={3}
                    placeholder="One preference per line"
                    value={answers[question.question_id] ?? ""}
                    onChange={(event) =>
                      setAnswers((prior) => ({
                        ...prior,
                        [question.question_id]: event.target.value,
                      }))
                    }
                  />
                ) : (
                  <input
                    id={`answer-${question.question_id}`}
                    aria-describedby={`question-${question.question_id}`}
                    type={
                      [
                        "duration_days",
                        "travelers",
                        "total_budget_aed",
                      ].includes(question.field)
                        ? "number"
                        : question.field.endsWith("date")
                          ? "date"
                          : question.field.endsWith("time")
                            ? "time"
                            : "text"
                    }
                    step={question.field === "total_budget_aed" ? "0.01" : "1"}
                    value={answers[question.question_id] ?? ""}
                    onChange={(event) =>
                      setAnswers((prior) => ({
                        ...prior,
                        [question.question_id]: event.target.value,
                      }))
                    }
                  />
                )}
              </div>
            ),
          )}
        </div>
        {error && (
          <p className={styles.fieldError} role="alert">
            {error}
          </p>
        )}
        <button type="submit" className={styles.primary} disabled={disabled}>
          Continue this plan ↗
        </button>
      </form>
    </section>
  );
}
