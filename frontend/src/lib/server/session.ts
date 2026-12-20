import "server-only";
import { createHmac, randomUUID, timingSafeEqual } from "node:crypto";
import { uuidPattern } from "../contracts";

export const cookieName = "dubai_session";
export function serverConfig() {
  const backend = new URL(process.env.BACKEND_URL ?? "http://127.0.0.1:8000");
  const origin = new URL(process.env.APP_ORIGIN ?? "http://localhost:3000");
  const token = process.env.BACKEND_SERVICE_TOKEN ?? "",
    secret = process.env.SESSION_SIGNING_SECRET ?? "";
  const local = (url: URL) =>
    ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (
    token.length < 32 ||
    secret.length < 32 ||
    backend.username ||
    backend.password ||
    backend.pathname !== "/" ||
    backend.search ||
    backend.hash ||
    (backend.protocol !== "https:" &&
      !(backend.protocol === "http:" && local(backend))) ||
    (origin.protocol !== "https:" &&
      !(origin.protocol === "http:" && local(origin)))
  )
    throw new Error("Invalid server configuration");
  return {
    backend,
    origin: origin.origin,
    token,
    secret,
    secure: origin.protocol === "https:",
  };
}
function signature(value: string, secret: string) {
  return createHmac("sha256", secret).update(value).digest("hex");
}
function equal(a: string, b: string) {
  if (!/^[0-9a-f]{64}$/.test(a)) return false;
  return timingSafeEqual(Buffer.from(a), Buffer.from(b));
}
export function applicationSession(raw: string | undefined, secret: string) {
  const now = Math.floor(Date.now() / 1000),
    parts = raw?.split(".") ?? [];
  let id = parts[0],
    expiry = Number(parts[1]);
  if (
    parts.length !== 3 ||
    !uuidPattern.test(id ?? "") ||
    !Number.isInteger(expiry) ||
    expiry <= now ||
    expiry > now + 86400 ||
    !equal(parts[2] ?? "", signature(`cookie:${id}:${expiry}`, secret))
  ) {
    id = randomUUID();
    expiry = now + 86400;
  }
  return {
    id,
    value: `${id}.${expiry}.${signature(`cookie:${id}:${expiry}`, secret)}`,
    expiry,
  };
}
export function backendSignature(
  id: string,
  timestamp: number,
  secret: string,
) {
  return signature(`${id}.${timestamp}`, secret);
}
