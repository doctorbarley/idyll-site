// Cloudflare Pages Function: POST /deletion-status
//
// The /deletion/ page posts { "token": "..." } here (the token comes from the link's URL
// fragment). This forwards it to the backend's deletion-status function at
// ${SUPABASE_URL}/functions/v1/deletion-status and returns its JSON unchanged:
//   { request_id, state, closed_on, certificate, message }
// so the page never names or calls the backend itself.
//
// - POST only; anything else gets 405 in the same five-key shape (state "unavailable").
// - A token that is not 43 base64url characters is answered here, exactly as the backend
//   answers an unknown or expired link, and is never forwarded.
// - The backend call carries only { token }, no key (the backend function is deployed
//   without JWT checking) and no Origin. The visitor's address (cf-connecting-ip) goes as
//   x-forwarded-for so the backend's per-IP limit counts visitors, not this proxy.
// - A backend failure, a timeout or an answer not in the five-key shape becomes
//   "unavailable" (503).
// - Logs nothing: no token, no answer, no address.

export const BACKEND_URL_VAR = "SUPABASE_URL";
export const BACKEND_PATH = "/functions/v1/deletion-status";
export const TOKEN_SHAPE = /^[A-Za-z0-9_-]{43}$/;
// The backend's own expired text (an unknown link answers the same way).
export const EXPIRED_MESSAGE = "This link has expired. Contact support@joinidyll.com.";
export const KEYS = ["request_id", "state", "closed_on", "certificate", "message"];
const MAX_BODY = 4096;
const TIMEOUT_MS = 10000;

const HEADERS = {
  "content-type": "application/json",
  "cache-control": "no-store",
  "x-robots-tag": "noindex",
};

function page(state, status, message = null) {
  return new Response(
    JSON.stringify({ request_id: crypto.randomUUID(), state, closed_on: null, certificate: null, message }),
    { status, headers: HEADERS },
  );
}

const expired = () => page("expired", 200, EXPIRED_MESSAGE);
const unavailable = (status = 503) => page("unavailable", status);

/// Exactly the five keys, state a string.
export function isPageShape(body) {
  if (!body || typeof body !== "object" || Array.isArray(body)) return false;
  const keys = Object.keys(body).sort();
  const want = [...KEYS].sort();
  return keys.length === want.length && keys.every((k, i) => k === want[i]) && typeof body.state === "string";
}

async function readToken(request) {
  try {
    const text = await request.text();
    if (!text || text.length > MAX_BODY) return null;
    const body = JSON.parse(text);
    return body && typeof body === "object" ? body.token : null;
  } catch {
    return null;
  }
}

export async function onRequestPost({ request, env }) {
  const token = await readToken(request);
  if (typeof token !== "string" || !TOKEN_SHAPE.test(token)) return expired();

  const base = env && env[BACKEND_URL_VAR];
  if (typeof base !== "string" || !base) return unavailable();

  try {
    const headers = { "content-type": "application/json" };
    const ip = request.headers.get("cf-connecting-ip");
    if (ip) headers["x-forwarded-for"] = ip;
    const res = await fetch(base.replace(/\/+$/, "") + BACKEND_PATH, {
      method: "POST",
      headers,
      body: JSON.stringify({ token }),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    const text = await res.text();
    if (!isPageShape(JSON.parse(text))) return unavailable();
    return new Response(text, { status: res.status, headers: HEADERS });
  } catch {
    return unavailable();
  }
}

export async function onRequest() {
  const res = unavailable(405);
  res.headers.set("allow", "POST");
  return res;
}
