// Run: deno test --no-lock tests/
//
// 1. Email path unchanged: every email case is run through today's live function
//    (tests/fixtures/subscribe_main_b637822.js, a byte copy of functions/subscribe.js at
//    main@b637822) and through the new one, with the same stubbed backend. The redirects
//    and every backend call must be identical.
// 2. Text path: switch off stores nothing; field checks; the Edge Function call.
import { assert, assertEquals } from "jsr:@std/assert@1.0.19";
import * as baseline from "./fixtures/subscribe_main_b637822.js";
import * as current from "../functions/subscribe.js";

const ENV = { SUPABASE_URL: "https://proj.supabase.co", SUPABASE_ANON_KEY: "sb_publishable_test" };
const ENV_JWT = { SUPABASE_URL: "https://proj.supabase.co", SUPABASE_ANON_KEY: "eyJhbGciOi.test" };

function post(fields) {
  const body = new URLSearchParams(fields);
  return new Request("https://joinidyll.com/subscribe", {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: body.toString(),
  });
}

/// Runs a handler with fetch stubbed; returns the redirect and the backend calls.
async function run(handler, request, env, backend) {
  const calls = [];
  const realFetch = globalThis.fetch;
  globalThis.fetch = (url, init) => {
    calls.push({ url: String(url), method: init?.method, headers: init?.headers, body: init?.body });
    return backend();
  };
  try {
    const res = await handler({ request, env });
    return { status: res.status, location: res.headers.get("location"), calls };
  } finally {
    globalThis.fetch = realFetch;
  }
}

const ok = () => Promise.resolve(new Response(null, { status: 204 }));
const refused = () => Promise.resolve(new Response('{"code":"P0001"}', { status: 400 }));
const down = () => Promise.reject(new TypeError("network"));

const EMAIL_CASES = [
  { email: "person@example.com", age18: "yes" },
  { email: "  Person@Example.COM ", age18: "yes" },
  { email: "person@example.com" },
  { email: "person@example.com", age18: "no" },
  { email: "not-an-email", age18: "yes" },
  { email: "", age18: "yes" },
  { age18: "yes" },
  { email: "a".repeat(250) + "@x.co", age18: "yes" },
  // The Text option on the page, Email chosen: the text fields are ignored.
  { channel: "email", email: "person@example.com", age18: "yes", phone: "3754550134", state: "NY",
    sms_consent: "yes", consent_version: "sms-consent-v1", website: "" },
  { channel: "email", email: "person@example.com", age18: "yes", website: "filled" },
  // The v2 form (Text first, nothing chosen on load) with Email chosen: same email path.
  { channel_offered: "yes", channel: "email", email: "person@example.com", age18: "yes", phone: "",
    state: "", consent_version: "sms-consent-v2", client_consent_checked_at: "", client_submitted_at: "",
    website: "" },
  { channel_offered: "yes", channel: "email", email: "not-an-email", age18: "yes" },
  // A field the email path never reads.
  { email: "person@example.com", age18: "yes", source: "evil", p_source: "evil" },
];

for (const [i, fields] of EMAIL_CASES.entries()) {
  for (const [envName, env] of [["publishable", ENV], ["jwt", ENV_JWT], ["no env", {}],
                                ["switch on", { ...ENV, TEXT_SIGNUP_OPEN: "true", SITE_SIGNUP_SECRET: "s" }]]) {
    for (const [backendName, backend] of [["ok", ok], ["refused", refused], ["down", down]]) {
      Deno.test(`email path unchanged: case ${i} / ${envName} / backend ${backendName}`, async () => {
        const a = await run(baseline.onRequestPost, post(fields), env, backend);
        const b = await run(current.onRequestPost, post(fields), env, backend);
        assertEquals(b, a);
      });
    }
  }
}

Deno.test("email path unchanged: an unreadable body goes to #join-email in both", async () => {
  const bad = () => new Request("https://joinidyll.com/subscribe", { method: "POST", body: "x", headers: { "content-type": "multipart/form-data; boundary=zz" } });
  const a = await run(baseline.onRequestPost, bad(), ENV, ok);
  const b = await run(current.onRequestPost, bad(), ENV, ok);
  assertEquals(b, a);
  assertEquals(a.location, "https://joinidyll.com/#join-email");
});

// ── Text path ─────────────────────────────────────────────────────

const ON = { ...ENV, TEXT_SIGNUP_OPEN: "true", SITE_SIGNUP_SECRET: "site-secret" };
const TEXT = {
  channel_offered: "yes", channel: "text", phone: "(375) 455-0134", state: "NY", age18: "yes",
  sms_consent: "yes", consent_version: "sms-consent-v2", website: "", email: "ignored@example.com",
  client_consent_checked_at: "", client_submitted_at: "",
};
const CHECKED = "2026-12-22T15:04:05.123Z";
const SUBMITTED = "2026-12-22T15:04:09.456Z";
const edge = (status, body) => () => Promise.resolve(new Response(JSON.stringify(body), { status }));

Deno.test("text: switch off, unset or not exactly \"true\" → retry, no backend call", async () => {
  for (const env of [ENV, { ...ENV, TEXT_SIGNUP_OPEN: "false" }, { ...ENV, TEXT_SIGNUP_OPEN: "TRUE" },
                     { ...ENV, TEXT_SIGNUP_OPEN: "1" }, { ...ON, TEXT_SIGNUP_OPEN: undefined }]) {
    const r = await run(current.onRequestPost, post(TEXT), env, edge(200, { ok: true }));
    assertEquals(r.location, "https://joinidyll.com/#join-retry");
    assertEquals(r.calls.length, 0);
  }
});

Deno.test("text: success → /thanks/text; the Edge Function gets only the text fields and the secret", async () => {
  const r = await run(current.onRequestPost, post(TEXT), ON, edge(200, { ok: true }));
  assertEquals([r.status, r.location], [303, "https://joinidyll.com/thanks/text"]);
  assertEquals(r.calls.length, 1);
  const c = r.calls[0];
  assertEquals(c.url, "https://proj.supabase.co/functions/v1/waitlist-text-signup");
  assertEquals(c.headers["x-idyll-site-secret"], "site-secret");
  // No JavaScript: no client-reported times, and none are sent.
  assertEquals(JSON.parse(c.body), {
    phone: "+13754550134", state: "NY", age18: true, sms_consent: true,
    consent_version: "sms-consent-v2", form_url: "https://joinidyll.com/",
  });
});

Deno.test("text: client-reported times are passed on only when exactly in the browser's ISO shape", async () => {
  const r = await run(current.onRequestPost,
    post({ ...TEXT, client_consent_checked_at: CHECKED, client_submitted_at: SUBMITTED }), ON, edge(200, { ok: true }));
  assertEquals(r.location, "https://joinidyll.com/thanks/text");
  assertEquals(JSON.parse(r.calls[0].body), {
    phone: "+13754550134", state: "NY", age18: true, sms_consent: true,
    consent_version: "sms-consent-v2", form_url: "https://joinidyll.com/",
    client_consent_checked_at: CHECKED, client_submitted_at: SUBMITTED,
  });
  for (const bad of ["2026-12-22", "2026-12-22T15:04:05Z", "2026-02-30T10:00:00.000Z", "2026-12-22T15:04:05.123+01:00", "2026-13-40T99:99:99.999Z",
                     " " + CHECKED, CHECKED + "x", "yesterday", "1766415845123"]) {
    const r2 = await run(current.onRequestPost,
      post({ ...TEXT, client_consent_checked_at: bad, client_submitted_at: bad }), ON, edge(200, { ok: true }));
    const sent = JSON.parse(r2.calls[0].body);
    assertEquals("client_consent_checked_at" in sent || "client_submitted_at" in sent, false, bad);
  }
  assertEquals(current.clientTime(CHECKED), CHECKED);
  assertEquals(current.clientTime(null), null);
});

Deno.test("text: no channel chosen on the Text-first form → #join-channel, nothing sent", async () => {
  for (const over of [{ channel: "" }, { channel: undefined }, { channel: "fax" }]) {
    const fields = { ...TEXT, ...over };
    if (over.channel === undefined) delete fields.channel;
    for (const env of [ON, ENV]) {
      const r = await run(current.onRequestPost, post(fields), env, edge(200, { ok: true }));
      assertEquals(r.location, "https://joinidyll.com/#join-channel", JSON.stringify(over));
      assertEquals(r.calls.length, 0);
    }
  }
});

Deno.test("text: a number that opted out gets the same answer as any other refusal, never the thanks page", async () => {
  const optedOut = await run(current.onRequestPost, post(TEXT), ON, edge(409, { error: "opted_out" }));
  assertEquals(optedOut.location, "https://joinidyll.com/#join-retry");
  assertEquals(optedOut.calls.length, 1);
  for (const backend of [edge(409, { error: "other" }), edge(409, "x"), () => Promise.resolve(new Response("not json", { status: 409 })),
                         edge(429, { error: "rate_limited" }), edge(503, { error: "unavailable" })]) {
    const r2 = await run(current.onRequestPost, post(TEXT), ON, backend);
    assertEquals(r2.location, optedOut.location, "indistinguishable from other refusals");
  }
});

Deno.test("text: the thanks page only when the backend says the number is on the waitlist (200)", async () => {
  const ok = await run(current.onRequestPost, post(TEXT), ON, edge(200, { ok: true }));
  assertEquals(ok.location, "https://joinidyll.com/thanks/text");
  for (const status of [201, 202, 204, 400, 401, 409, 422, 429, 500, 503]) {
    const r = await run(current.onRequestPost, post(TEXT), ON, edge(status, { ok: true }));
    assert(!r.location.includes("/thanks"), String(status));
  }
});

Deno.test("text: field checks redirect without a backend call", async () => {
  const cases = [
    [{ state: "other" }, "join-other-state"],
    [{ state: "other", phone: "" }, "join-other-state"],
    [{ phone: "" }, "join-phone"],
    [{ phone: "12345" }, "join-phone"],
    [{ phone: "call me" }, "join-phone"],
    [{ state: "" }, "join-state"],
    [{ state: "NJ" }, "join-state"],
    [{ age18: "" }, "join-age"],
    [{ sms_consent: "" }, "join-sms"],
    [{ consent_version: "sms-consent-v0" }, "join-retry"],
    // A page served before v2 posts v1: refused as stale, nothing stored.
    [{ consent_version: "sms-consent-v1" }, "join-retry"],
  ];
  for (const [over, hash] of cases) {
    const r = await run(current.onRequestPost, post({ ...TEXT, ...over }), ON, edge(200, { ok: true }));
    assertEquals(r.location, "https://joinidyll.com/#" + hash, JSON.stringify(over));
    assertEquals(r.calls.length, 0);
  }
});

Deno.test("text: honeypot filled → thanks page, nothing sent on", async () => {
  const r = await run(current.onRequestPost, post({ ...TEXT, website: "https://spam.example" }), ON, edge(200, {}));
  assertEquals(r.location, "https://joinidyll.com/thanks/text");
  assertEquals(r.calls.length, 0);
});

Deno.test("text: Edge Function answers map to the form's messages", async () => {
  const cases = [
    [edge(422, { error: "phone" }), "#join-phone"],
    [edge(422, { error: "state" }), "#join-state"],
    [edge(422, { error: "age" }), "#join-age"],
    [edge(422, { error: "consent" }), "#join-sms"],
    [edge(422, { error: "other" }), "#join-retry"],
    [edge(503, { error: "retry" }), "#join-retry"],
    [edge(401, { error: "unauthorized" }), "#join-retry"],
    [down, "#join-retry"],
  ];
  for (const [backend, hash] of cases) {
    const r = await run(current.onRequestPost, post(TEXT), ON, backend);
    assertEquals(r.location, "https://joinidyll.com/" + hash);
  }
});

Deno.test("text: no secret or URL configured → retry, no call", async () => {
  for (const env of [{ ...ON, SITE_SIGNUP_SECRET: "" }, { ...ON, SUPABASE_URL: "" }]) {
    const r = await run(current.onRequestPost, post(TEXT), env, edge(200, {}));
    assertEquals(r.location, "https://joinidyll.com/#join-retry");
    assertEquals(r.calls.length, 0);
  }
});

Deno.test("text: usDigits", () => {
  assertEquals(current.usDigits("+1 (375) 455-0134"), "+13754550134");
  assertEquals(current.usDigits("375.455.0134"), "+13754550134");
  assertEquals(current.usDigits("13754550134"), "+13754550134");
  assertEquals(current.usDigits("375455013"), null);
  assertEquals(current.usDigits("23754550134"), null);
  assertEquals(current.usDigits("375-455-0134x2"), null);
  assertEquals(current.usDigits(null), null);
});
