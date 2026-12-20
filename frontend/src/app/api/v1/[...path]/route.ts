import { NextRequest, NextResponse } from "next/server";
import { parseDto, uuidPattern, type Schemas } from "@/lib/contracts";
import {
  applicationSession,
  backendSignature,
  cookieName,
  serverConfig,
} from "@/lib/server/session";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
type RouteContext = { params: Promise<{ path: string[] }> };
type Target = {
  path: string;
  schema: keyof Schemas;
  input?: keyof Schemas;
  export?: boolean;
};
function targetFor(
  method: string,
  parts: string[],
  query: URLSearchParams,
): Target | null {
  const joined = parts.join("/"),
    isId = (i: number) => uuidPattern.test(parts[i] ?? "");
  let target: Target | null = null;
  if (method === "GET" && joined === "health")
    target = { path: "/health", schema: "HealthResponse" };
  if (method === "POST" && joined === "runs")
    target = {
      path: "/v1/runs",
      schema: "StartRunResponse",
      input: "StartRunRequest",
    };
  if (
    method === "GET" &&
    parts.length === 2 &&
    parts[0] === "submissions" &&
    isId(1)
  )
    target = { path: `/v1/${joined}`, schema: "SubmissionResponse" };
  if (parts[0] === "runs" && isId(1)) {
    if (method === "GET" && parts.length === 2)
      target = { path: `/v1/${joined}`, schema: "RunStatusResponse" };
    if (
      method === "GET" &&
      parts.length === 3 &&
      ["events", "result", "export"].includes(parts[2])
    )
      target = {
        path: `/v1/${joined}`,
        schema: parts[2] === "events" ? "EventsResponse" : "PlanningResult",
        export: parts[2] === "export",
      };
    if (
      method === "POST" &&
      parts.length === 3 &&
      parts[2] === "clarifications"
    )
      target = {
        path: `/v1/${joined}`,
        schema: "ClarificationResponse",
        input: "ClarificationRequest",
      };
  }
  if (!target) return null;
  const allowed =
    parts[2] === "events"
      ? ["after", "limit"]
      : parts[2] === "export"
        ? ["format"]
        : [];
  for (const key of query.keys())
    if (!allowed.includes(key) || query.getAll(key).length !== 1) return null;
  if (query.has("after") && !/^\d{1,15}$/.test(query.get("after")!))
    return null;
  if (
    query.has("limit") &&
    (!/^\d{1,3}$/.test(query.get("limit")!) ||
      Number(query.get("limit")) < 1 ||
      Number(query.get("limit")) > 100)
  )
    return null;
  if (
    query.has("format") &&
    !["json", "markdown", "pdf"].includes(query.get("format")!)
  )
    return null;
  return target;
}
async function readLimited(
  stream: ReadableStream<Uint8Array> | null,
  limit: number,
) {
  if (!stream) return new Uint8Array();
  const reader = stream.getReader(),
    chunks: Uint8Array[] = [];
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > limit) throw new Error("size");
      chunks.push(value);
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
  const output = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    output.set(chunk, offset);
    offset += chunk.length;
  }
  return output;
}
function failure(status: number, code: string, message: string) {
  return NextResponse.json(
    { error: { code, message } },
    { status, headers: { "Cache-Control": "no-store" } },
  );
}
async function proxy(request: NextRequest, context: RouteContext) {
  const target = targetFor(
    request.method,
    (await context.params).path,
    request.nextUrl.searchParams,
  );
  if (!target)
    return failure(404, "record_not_found", "Proxy path not supported");
  try {
    const config = serverConfig();
    if (
      request.method === "POST" &&
      request.headers.get("origin") !== config.origin
    )
      return failure(401, "access_denied", "Allowed frontend origin required");
    const session = applicationSession(
        request.cookies.get(cookieName)?.value,
        config.secret,
      ),
      timestamp = Math.floor(Date.now() / 1000);
    const headers = new Headers({
      "X-Backend-Service-Token": config.token,
      "X-Session-Id": session.id,
      "X-Session-Timestamp": String(timestamp),
      "X-Session-Signature": backendSignature(
        session.id,
        timestamp,
        config.secret,
      ),
    });
    let body: string | undefined;
    if (request.method === "POST") {
      const key = request.headers.get("idempotency-key") ?? "";
      if (
        !/^[A-Za-z0-9_.:-]{1,120}$/.test(key) ||
        !request.headers.get("content-type")?.startsWith("application/json")
      )
        return failure(
          422,
          "invalid_input",
          "JSON and an idempotency key are required",
        );
      try {
        body = new TextDecoder().decode(await readLimited(request.body, 65536));
      } catch {
        return failure(413, "invalid_input", "Request too large");
      }
      try {
        parseDto(target.input!, JSON.parse(body));
      } catch {
        return failure(422, "invalid_input", "Invalid request fields");
      }
      headers.set("Content-Type", "application/json");
      headers.set("Idempotency-Key", key);
      headers.set("Origin", config.origin);
    }
    const url = new URL(target.path, config.backend);
    url.search = request.nextUrl.search;
    const upstream = await fetch(url, {
      method: request.method,
      body,
      headers,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(8000),
    });
    const bytes = await readLimited(upstream.body, 2097152),
      content = new TextDecoder().decode(bytes);
    const markdown =
      target.export &&
      request.nextUrl.searchParams.get("format") === "markdown";
    const pdf =
      target.export && request.nextUrl.searchParams.get("format") === "pdf";
    try {
      if (pdf && upstream.ok) {
        if (
          upstream.headers.get("content-type")?.split(";")[0] !==
            "application/pdf" ||
          new TextDecoder().decode(bytes.slice(0, 5)) !== "%PDF-"
        )
          throw new Error("Invalid PDF response");
      } else if (!markdown || !upstream.ok)
        parseDto(
          upstream.ok ? target.schema : "ErrorResponse",
          JSON.parse(content),
        );
    } catch {
      return failure(
        502,
        "backend_unavailable",
        "Backend response did not match its contract",
      );
    }
    const response = new NextResponse(
      pdf && upstream.ok ? bytes.buffer : content,
      {
        status: upstream.status,
        headers: {
          "Cache-Control": "no-store",
          "Content-Type":
            pdf && upstream.ok
              ? "application/pdf"
              : markdown && upstream.ok
                ? "text/markdown; charset=utf-8"
                : "application/json",
        },
      },
    );
    if (target.export && upstream.ok)
      response.headers.set(
        "Content-Disposition",
        `attachment; filename="dubai-${(await context.params).path[1]}.${pdf ? "pdf" : markdown ? "md" : "json"}"`,
      );
    response.cookies.set(cookieName, session.value, {
      httpOnly: true,
      secure: config.secure,
      sameSite: "lax",
      path: "/",
      expires: new Date(session.expiry * 1000),
    });
    return response;
  } catch {
    return failure(
      503,
      "backend_unavailable",
      "Backend temporarily unavailable",
    );
  }
}
export const GET = proxy;
export const POST = proxy;
