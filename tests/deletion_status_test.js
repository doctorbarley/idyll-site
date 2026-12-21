// Run: deno test --no-lock --allow-read tests/
//
// functions/deletion-status.js: POST only, a malformed token is answered here as an expired
// link and never forwarded, a well-formed one is forwarded as { token } only and the answer is
// returned byte for byte, failures become "unavailable", and nothing is ever logged.
import { assert, assertEquals } from "jsr:@std/assert@1.0.19";
import * as fn from "../functions/deletion-status.js";

const BASE = "https://backend.invalid";
const ENV = { [fn.BACKEND_URL_VAR]: BASE };
const TOKEN = "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789-_abcde"; // 43 base64url characters
const KEYS = ["certificate", "closed_on", "message", "request_id", "state"];

function req(body, { method = "POST", headers = {} } = {}) {
  return new Request("https://joinidyll.com/deletion-status", {
    method,
    headers: { "content-type": "application/json", ...headers },
    body: method === "POST" ? (typeof body === "string" ? body : JSON.stringify(body)) : undefined,
  });
}

/// Runs fn with fetch and every console method stubbed. Returns the backend calls and the logs.
async function stubbed(backend, f) {
  const calls = [];
  const logs = [];
  const realFetch = globalThis.fetch;
  const realConsole = {};
  for (const m of ["log", "info", "warn", "error", "debug", "trace"]) {
    realConsole[m] = console[m];
    console[m] = (...a) => logs.push([m, ...a]);
  }
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), init });
    return backend(url, init);
  };
  try {
    const res = await f();
    return { res, calls, logs };
  } finally {
    globalThis.fetch = realFetch;
    Object.assign(console, realConsole);
  }
}

const answer = (obj, status = 200) => () => new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json" } });

async function expectShape(res, state, status) {
  assertEquals(res.status, status);
  assertEquals(res.headers.get("content-type"), "application/json");
  assertEquals(res.headers.get("cache-control"), "no-store");
  const body = await res.json();
  assertEquals(Object.keys(body).sort(), KEYS);
  assertEquals(body.state, state);
  assertEquals(body.closed_on, null);
  assertEquals(body.certificate, null);
  assert(/^[0-9a-f-]{36}$/.test(body.request_id));
  return body;
}

Deno.test("malformed tokens answer as an expired link and are never forwarded", async () => {
  const bad = [
    {}, { token: "" }, { token: null }, { token: 42 }, { token: TOKEN.slice(1) }, { token: TOKEN + "a" },
    { token: TOKEN.slice(0, 42) + "=" }, { token: TOKEN.slice(0, 42) + "+" }, { token: TOKEN.slice(0, 42) + "/" },
    { token: " " + TOKEN.slice(1) }, { token: TOKEN.slice(0, 42) + "\n" }, { token: [TOKEN] },
    "not json", "", "[]", "null", JSON.stringify({ token: TOKEN, pad: "x".repeat(5000) }),
  ];
  for (const b of bad) {
    const { res, calls, logs } = await stubbed(answer({}), () => fn.onRequestPost({ request: req(b), env: ENV }));
    const body = await expectShape(res, "expired", 200);
    assertEquals(body.message, "This link has expired. Contact support@joinidyll.com.");
    assertEquals(calls.length, 0, `forwarded ${JSON.stringify(b).slice(0, 60)}`);
    assertEquals(logs, []);
  }
});

Deno.test("a well-formed token is forwarded as { token } only, with no key, origin or cookie", async () => {
  const backendBody = '{"request_id":"r1","state":"in_progress","closed_on":"December 20, 2026","certificate":null,"message":"m"}';
  const { res, calls, logs } = await stubbed(
    () => new Response(backendBody, { status: 200 }),
    () => fn.onRequestPost({
      request: req({ token: TOKEN, extra: "dropped" }, {
        headers: { "cf-connecting-ip": "203.0.113.7", origin: "https://joinidyll.com", cookie: "a=b", authorization: "Bearer x" },
      }),
      env: ENV,
    }),
  );
  assertEquals(calls.length, 1);
  assertEquals(calls[0].url, BASE + "/functions/v1/deletion-status");
  assertEquals(calls[0].init.method, "POST");
  assertEquals(calls[0].init.body, JSON.stringify({ token: TOKEN }));
  assertEquals(calls[0].init.headers, { "content-type": "application/json", "x-forwarded-for": "203.0.113.7" });
  assertEquals(res.status, 200);
  assertEquals(await res.text(), backendBody); // unchanged, byte for byte
  assertEquals(logs, []);
});

Deno.test("a trailing slash on the base URL is tolerated; no address header without cf-connecting-ip", async () => {
  const { calls } = await stubbed(
    answer({ request_id: "r", state: "expired", closed_on: null, certificate: null, message: "x" }),
    () => fn.onRequestPost({ request: req({ token: TOKEN }), env: { [fn.BACKEND_URL_VAR]: BASE + "/" } }),
  );
  assertEquals(calls[0].url, BASE + "/functions/v1/deletion-status");
  assertEquals(calls[0].init.headers, { "content-type": "application/json" });
});

Deno.test("each backend state and status passes through unchanged", async () => {
  const cases = [
    [{ request_id: "a", state: "complete", closed_on: null, certificate: { kind: "complete", subject: "s", text: "t", date: "d" }, message: null }, 200],
    [{ request_id: "b", state: "status", closed_on: null, certificate: { kind: "status", subject: "s", text: "t", date: "d" }, message: null }, 200],
    [{ request_id: "c", state: "expired", closed_on: null, certificate: null, message: "This link has expired. Contact support@joinidyll.com." }, 200],
    [{ request_id: "d", state: "rate_limited", closed_on: null, certificate: null, message: null }, 429],
    [{ request_id: "e", state: "unavailable", closed_on: null, certificate: null, message: null }, 503],
  ];
  for (const [obj, status] of cases) {
    const { res, logs } = await stubbed(answer(obj, status), () => fn.onRequestPost({ request: req({ token: TOKEN }), env: ENV }));
    assertEquals(res.status, status);
    assertEquals(await res.json(), obj);
    assertEquals(logs, []);
  }
});

Deno.test("backend failures become unavailable (503)", async () => {
  const failures = [
    () => { throw new TypeError("network"); },
    () => new Response("<html>gateway</html>", { status: 502 }),
    () => new Response("", { status: 500 }),
    answer({ state: "complete" }), // missing keys
    answer({ request_id: "x", state: "expired", closed_on: null, certificate: null, message: "m", account_id: "leak" }), // extra key
    answer([1, 2]),
    answer({ request_id: "x", state: 3, closed_on: null, certificate: null, message: null }),
  ];
  for (const backend of failures) {
    const { res, logs } = await stubbed(backend, () => fn.onRequestPost({ request: req({ token: TOKEN }), env: ENV }));
    const body = await expectShape(res, "unavailable", 503);
    assertEquals(body.message, null);
    assertEquals(logs, []);
  }
});

Deno.test("missing backend setting: unavailable, nothing sent", async () => {
  for (const env of [{}, undefined, { [fn.BACKEND_URL_VAR]: "" }]) {
    const { res, calls } = await stubbed(answer({}), () => fn.onRequestPost({ request: req({ token: TOKEN }), env }));
    await expectShape(res, "unavailable", 503);
    assertEquals(calls.length, 0);
  }
});

Deno.test("POST only: other methods get 405 in the same shape and nothing is sent", async () => {
  for (const method of ["GET", "HEAD", "PUT", "DELETE", "PATCH", "OPTIONS"]) {
    const { res, calls, logs } = await stubbed(answer({}), () => fn.onRequest({ request: req(null, { method }), env: ENV }));
    assertEquals(res.headers.get("allow"), "POST");
    await expectShape(res, "unavailable", 405);
    assertEquals(calls.length, 0);
    assertEquals(logs, []);
  }
});

Deno.test("the function source has no logging call", async () => {
  const src = await Deno.readTextFile(new URL("../functions/deletion-status.js", import.meta.url));
  assert(!/console\./.test(src));
});
