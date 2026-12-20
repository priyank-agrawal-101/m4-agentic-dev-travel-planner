"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";
import {
  uuidPattern,
  type ClarificationRequest,
  type ExecutionEvent,
  type PlanningResult,
  type RunStatus,
  type StartRequest,
} from "./contracts";

export type Phase =
  | "editing"
  | "submitting"
  | "queued"
  | "running"
  | "clarification_required"
  | "completed"
  | "constraints_unresolved"
  | "unsupported_request"
  | "failed";
type References = {
  submissionId: string;
  runId?: string;
  resumeSubmissionId?: string;
};
const storageKey = "dubai-planner-reference";
const terminal = new Set([
  "completed",
  "constraints_unresolved",
  "unsupported_request",
  "failed",
]);
const message = (error: unknown) =>
  error instanceof Error
    ? error.message
    : "Connection interrupted. Your visible plan has been kept.";

export function usePlanner() {
  const [phase, setPhase] = useState<Phase>("editing"),
    [mode, setMode] = useState<"fixture" | "live" | null>(null);
  const [runId, setRunId] = useState<string>(),
    [status, setStatus] = useState<RunStatus>();
  const [result, setResult] = useState<PlanningResult>(),
    [events, setEvents] = useState<ExecutionEvent[]>([]);
  const [error, setError] = useState(""),
    [storageNote, setStorageNote] = useState("");
  const [uncertain, setUncertain] = useState(false),
    [canRetryStart, setCanRetryStart] = useState(false),
    [pollVersion, setPollVersion] = useState(0),
    [elapsed, setElapsed] = useState(0);
  const refs = useRef<References | undefined>(undefined),
    pendingStart = useRef<StartRequest | undefined>(undefined);
  const pendingResume = useRef<
    { runId: string; body: ClarificationRequest } | undefined
  >(undefined);
  const epoch = useRef(0),
    busy = useRef(false),
    cursor = useRef(0),
    began = useRef<number | undefined>(undefined);

  const persist = useCallback((value: References | undefined) => {
    refs.current = value;
    try {
      if (value) sessionStorage.setItem(storageKey, JSON.stringify(value));
      else sessionStorage.removeItem(storageKey);
    } catch {
      setStorageNote(
        "Same-tab reload recovery is unavailable in this browser. Keep this tab open.",
      );
    }
  }, []);
  const attach = useCallback(
    (id: string, submissionId: string) => {
      if (!uuidPattern.test(id)) throw new Error("Invalid run reference");
      persist({ runId: id, submissionId });
      setRunId(id);
      setUncertain(false);
      setPhase("queued");
      setError("");
      setPollVersion((v) => v + 1);
    },
    [persist],
  );

  useEffect(() => {
    let alive = true;
    async function restore() {
      try {
        const health = await api.health();
        if (!alive) return;
        setMode(health.execution_mode ?? "fixture");
        let value: unknown;
        try {
          value = JSON.parse(sessionStorage.getItem(storageKey) ?? "null");
        } catch {
          setStorageNote(
            "Same-tab reload recovery is unavailable in this browser.",
          );
        }
        if (
          value &&
          typeof value === "object" &&
          "submissionId" in value &&
          typeof value.submissionId === "string" &&
          uuidPattern.test(value.submissionId)
        ) {
          const raw = value as References;
          const saved: References = { submissionId: raw.submissionId };
          if (typeof raw.runId === "string" && uuidPattern.test(raw.runId))
            saved.runId = raw.runId;
          if (
            typeof raw.resumeSubmissionId === "string" &&
            uuidPattern.test(raw.resumeSubmissionId)
          )
            saved.resumeSubmissionId = raw.resumeSubmissionId;
          if (saved.runId && !uuidPattern.test(saved.runId)) return;
          persist(saved);
          if (saved.runId) attach(saved.runId, saved.submissionId);
          else {
            setPhase("submitting");
            setUncertain(true);
            try {
              const found = await api.submission(saved.submissionId);
              if (alive) attach(found.run_id, saved.submissionId);
            } catch (problem) {
              if (alive) {
                setPhase("failed");
                setError(message(problem));
              }
            }
          }
        }
      } catch (problem) {
        if (alive) setError(message(problem));
      }
    }
    void restore();
    return () => {
      alive = false;
    };
  }, [attach, persist]);

  useEffect(() => {
    if (!runId) return;
    let alive = true,
      timer: ReturnType<typeof setTimeout> | undefined,
      failures = 0;
    const generation = epoch.current;
    const current = () => alive && generation === epoch.current;
    async function poll() {
      try {
        const latest = await api.status(runId!);
        if (!current()) return;
        if (latest.run_id !== runId)
          throw new Error("Run response did not match the requested plan");
        setStatus(latest);
        setPhase(
          latest.status === "awaiting_input"
            ? "clarification_required"
            : (latest.status as Phase),
        );
        for (let page = 0; page < 10; page++) {
          const update = await api.events(runId!, cursor.current);
          if (!current()) return;
          if (update.run_id !== runId)
            throw new Error("Event response did not match the requested plan");
          if ((update.events ?? []).length) {
            const first = update.events?.[0];
            if (first && began.current === undefined)
              began.current = Date.parse(first.timestamp);
            setEvents((prior) => {
              const combined = new Map(
                [...prior, ...(update.events ?? [])].map((e) => [
                  e.event_id,
                  e,
                ]),
              );
              return [...combined.values()].sort(
                (a, b) => a.sequence - b.sequence,
              );
            });
          }
          const previous = cursor.current;
          cursor.current = update.next_cursor ?? previous;
          if (!update.has_more || cursor.current <= previous) break;
        }
        if (latest.result_available) {
          const stored = await api.result(runId!);
          if (!current()) return;
          if (stored.run_id !== runId)
            throw new Error("Result response did not match the requested plan");
          setResult(stored);
          setPhase(stored.status as Phase);
          pendingStart.current = undefined;
          setCanRetryStart(false);
          pendingResume.current = undefined;
        }
        if (!current()) return;
        setError("");
        setUncertain(false);
        failures = 0;
        if (terminal.has(latest.status) && latest.result_available) return;
        if (latest.status === "awaiting_input") return;
      } catch (problem) {
        if (!current()) return;
        setError(message(problem));
        failures++;
        if (problem instanceof ApiError && problem.status === 404) {
          setPhase("failed");
          return;
        }
      }
      if (current())
        timer = setTimeout(
          poll,
          Math.min(
            30000,
            (document.hidden ? 8000 : 2000) * 2 ** Math.min(failures, 4),
          ),
        );
    }
    void poll();
    return () => {
      alive = false;
      if (timer) clearTimeout(timer);
    };
  }, [runId, pollVersion]);

  useEffect(() => {
    const timer = setInterval(() => {
      if (!document.hidden && began.current !== undefined)
        setElapsed(
          Math.max(0, Math.floor((Date.now() - began.current) / 1000)),
        );
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  async function submit(input: Omit<StartRequest, "submission_id">) {
    if (
      busy.current ||
      (uncertain && !pendingStart.current) ||
      ["submitting", "queued", "running", "clarification_required"].includes(
        phase,
      )
    )
      return;
    busy.current = true;
    const body = pendingStart.current ?? {
      ...input,
      submission_id: crypto.randomUUID(),
    };
    if (!pendingStart.current) {
      epoch.current++;
      cursor.current = 0;
      began.current = Date.now();
      setElapsed(0);
      setEvents([]);
      setStatus(undefined);
      setRunId(undefined);
    }
    pendingStart.current = body;
    setCanRetryStart(true);
    persist({ submissionId: body.submission_id });
    setPhase("submitting");
    setError("");
    try {
      if (uncertain) {
        try {
          const found = await api.submission(body.submission_id);
          attach(found.run_id, body.submission_id);
          return;
        } catch (problem) {
          if (!(problem instanceof ApiError && problem.status === 404))
            throw problem;
        }
      }
      try {
        const started = await api.start(body);
        attach(started.run_id, body.submission_id);
      } catch (problem) {
        if (
          problem instanceof ApiError &&
          problem.status >= 400 &&
          problem.status < 500
        ) {
          pendingStart.current = undefined;
          setCanRetryStart(false);
          persist(undefined);
          throw problem;
        }
        try {
          const found = await api.submission(body.submission_id);
          attach(found.run_id, body.submission_id);
        } catch {
          setUncertain(true);
          throw problem;
        }
      }
    } catch (problem) {
      setPhase("failed");
      setError(message(problem));
    } finally {
      busy.current = false;
    }
  }

  async function resume(answers: Record<string, string>) {
    if (busy.current || !runId || !status) return;
    busy.current = true;
    const pending = pendingResume.current ?? {
      runId,
      body: {
        submission_id: crypto.randomUUID(),
        run_version: status.run_version,
        answers: Object.entries(answers).map(([question_id, answer]) => ({
          question_id,
          answer,
        })),
      },
    };
    pendingResume.current = pending;
    persist({
      submissionId: refs.current?.submissionId ?? pending.body.submission_id,
      runId,
      resumeSubmissionId: pending.body.submission_id,
    });
    setError("");
    setPhase("submitting");
    try {
      if (uncertain) {
        try {
          await api.submission(pending.body.submission_id);
          setUncertain(false);
          setPhase("queued");
          setPollVersion((v) => v + 1);
          return;
        } catch (problem) {
          if (!(problem instanceof ApiError && problem.status === 404))
            throw problem;
        }
      }
      await api.resume(pending.runId, pending.body);
      setUncertain(false);
      setPhase("queued");
      setPollVersion((v) => v + 1);
    } catch (problem) {
      if (
        problem instanceof ApiError &&
        problem.status >= 400 &&
        problem.status < 500
      ) {
        pendingResume.current = undefined;
        setPhase("clarification_required");
        if (problem.status === 409) setPollVersion((v) => v + 1);
      } else {
        setUncertain(true);
        setPhase("clarification_required");
      }
      setError(message(problem));
    } finally {
      busy.current = false;
    }
  }

  async function checkStatus() {
    setError("");
    try {
      const health = await api.health();
      setMode(health.execution_mode ?? "fixture");
      if (refs.current?.runId) {
        setPollVersion((v) => v + 1);
        setUncertain(false);
      } else if (refs.current) {
        const found = await api.submission(refs.current.submissionId);
        attach(found.run_id, refs.current.submissionId);
      }
    } catch (problem) {
      setError(message(problem));
    }
  }
  function newRequest() {
    epoch.current++;
    pendingStart.current = undefined;
    setCanRetryStart(false);
    pendingResume.current = undefined;
    persist(undefined);
    setRunId(undefined);
    setStatus(undefined);
    setEvents([]);
    cursor.current = 0;
    began.current = undefined;
    setUncertain(false);
    setError("");
    setPhase("editing");
  }
  return {
    phase,
    mode,
    runId,
    status,
    result,
    events,
    error,
    storageNote,
    uncertain,
    canRetryStart,
    elapsed,
    submit,
    resume,
    checkStatus,
    newRequest,
  };
}
