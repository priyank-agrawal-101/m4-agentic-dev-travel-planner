import {
  parseDto,
  type Schemas,
  type StartRequest,
  type ClarificationRequest,
} from "./contracts";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}
const messages: Record<string, string> = {
  access_denied:
    "Your session could not be verified. Reload the page and try again.",
  record_not_found:
    "This plan is no longer available, or planning has not started yet.",
  conflict:
    "This request changed or the plan needs refreshed clarification. Check its status.",
  invalid_input: "Please check the request fields and try again.",
  execution_limit: "Your planning allowance is exhausted. Try again later.",
  backend_unavailable:
    "We cannot reach the planner right now. Your visible plan has been kept.",
};
export async function requestDto<N extends keyof Schemas>(
  path: string,
  name: N,
  init?: RequestInit,
): Promise<Schemas[N]> {
  let response: Response;
  try {
    response = await fetch(`/api/v1/${path}`, {
      ...init,
      cache: "no-store",
      credentials: "same-origin",
      signal: AbortSignal.timeout(10000),
    });
  } catch {
    throw new ApiError(
      0,
      "connection",
      "Connection interrupted. Check planning status before retrying.",
    );
  }
  const value: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    let code = "backend_unavailable";
    try {
      code = parseDto("ErrorResponse", value).error.code;
    } catch {
      /* A broken proxy is a connection error. */
    }
    throw new ApiError(
      response.status,
      code,
      messages[code] ?? "The planner could not complete this operation.",
    );
  }
  try {
    return parseDto(name, value);
  } catch {
    throw new ApiError(
      502,
      "contract",
      "The planner returned an incomplete response. Your visible plan has been kept.",
    );
  }
}
const write = (id: string, body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json", "Idempotency-Key": id },
  body: JSON.stringify(body),
});
export const api = {
  health: () => requestDto("health", "HealthResponse"),
  start: (body: StartRequest) =>
    requestDto("runs", "StartRunResponse", write(body.submission_id, body)),
  submission: (id: string) =>
    requestDto(`submissions/${id}`, "SubmissionResponse"),
  status: (id: string) => requestDto(`runs/${id}`, "RunStatusResponse"),
  events: (id: string, cursor: number) =>
    requestDto(`runs/${id}/events?after=${cursor}&limit=100`, "EventsResponse"),
  result: (id: string) => requestDto(`runs/${id}/result`, "PlanningResult"),
  resume: (id: string, body: ClarificationRequest) =>
    requestDto(
      `runs/${id}/clarifications`,
      "ClarificationResponse",
      write(body.submission_id, body),
    ),
};
export async function exportResult(
  id: string,
  format: "json" | "markdown" | "pdf",
): Promise<void> {
  const response = await fetch(`/api/v1/runs/${id}/export?format=${format}`, {
    cache: "no-store",
    credentials: "same-origin",
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok)
    throw new Error("Export unavailable. Your visible plan has been kept.");
  const blob = await response.blob(),
    url = URL.createObjectURL(blob),
    link = document.createElement("a");
  link.href = url;
  link.download = `dubai-${id}.${format === "markdown" ? "md" : format}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
