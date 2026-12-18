// Run: deno test --no-lock --allow-read tests/
//
// The TEXT_SIGNUP_OPEN switch (functions/_middleware.js): off, unset or failing serves the
// static email-only files untouched; on unwraps the Text option and swaps the notices.
import { assert, assertEquals } from "jsr:@std/assert@1.0.19";
import { NOTICE_OFF, NOTICE_ON, onRequest, openHome, openWaitlistNotice } from "../functions/_middleware.js";

const root = new URL("../", import.meta.url);
const read = (p) => Deno.readTextFileSync(new URL(p, root));
const HOME = read("index.html");
const PREVIEW = read("waitlist/text-preview/index.html");
const TERMS = read("waitlist/terms/index.html");
const PRIVACY = read("waitlist/privacy/index.html");

function ctx(path, env, body, { method = "GET", headers = {}, nextThrows = false } = {}) {
  const seen = [];
  return {
    seen,
    context: {
      request: new Request("https://joinidyll.com" + path, { method, headers }),
      env,
      next: (req) => {
        seen.push(req ?? null);
        if (nextThrows) throw new Error("boom");
        return Promise.resolve(new Response(body, {
          status: 200,
          headers: { "content-type": "text/html; charset=utf-8", etag: '"static"' },
        }));
      },
    },
  };
}

const consentMarkup = (html) => html.match(/<label class="sms text-only">[\s\S]*?<\/label>/)[0];

Deno.test("off / unset / not exactly \"true\": the static page is passed through untouched", async () => {
  for (const env of [{}, { TEXT_SIGNUP_OPEN: "false" }, { TEXT_SIGNUP_OPEN: "TRUE" }, { TEXT_SIGNUP_OPEN: " true" }, undefined]) {
    for (const path of ["/", "/waitlist/terms", "/waitlist/privacy/"]) {
      const body = path === "/" ? HOME : TERMS;
      const { context, seen } = ctx(path, env, body);
      const res = await onRequest(context);
      assertEquals(await res.text(), body);
      assertEquals(res.headers.get("etag"), '"static"');
      assertEquals(seen, [null]); // next() called with the original request
    }
  }
});

Deno.test("off: /thanks/text is 404", async () => {
  const { context } = ctx("/thanks/text", {}, "page");
  assertEquals((await onRequest(context)).status, 404);
});

Deno.test("on: home page gets the Text option, Email still the default", async () => {
  const { context, seen } = ctx("/", { TEXT_SIGNUP_OPEN: "true" }, HOME, { headers: { "if-none-match": '"static"' } });
  const res = await onRequest(context);
  const html = await res.text();
  assertEquals(html.includes("<template"), false);
  assert(html.includes('id="channel-email" checked'));
  assert(html.includes('id="channel-text">'));
  assert(html.includes('name="phone"'));
  assert(html.includes('name="consent_version" value="sms-consent-v1"'));
  assert(html.includes('<form class="capture" id="join" method="POST" action="/subscribe" autocomplete="off">'));
  assertEquals(html.includes('maxlength="254" required'), false);
  assertEquals(res.headers.get("etag"), null);
  assertEquals(res.headers.get("cache-control"), "no-cache");
  assertEquals(seen[0].headers.get("if-none-match"), null);
});

Deno.test("on: the consent box is the preview's, character for character, and unchecked", () => {
  const html = openHome(HOME);
  assertEquals(consentMarkup(html), consentMarkup(PREVIEW));
  assert(consentMarkup(html).includes('<input type="checkbox" name="sms_consent" value="yes">'));
  assertEquals(/sms_consent"[^>]*checked/.test(html), false);
  assertEquals(/name="age18"[^>]*checked/.test(html), false);
});

Deno.test("on: waitlist pages get the on notice; nothing else changes", async () => {
  for (const [path, page] of [["/waitlist/terms", TERMS], ["/waitlist/privacy/", PRIVACY]]) {
    const { context } = ctx(path, { TEXT_SIGNUP_OPEN: "true" }, page);
    const html = await (await onRequest(context)).text();
    assertEquals(html, page.replace(NOTICE_OFF, NOTICE_ON));
    assertEquals(html.includes("Only email sign-up is currently open."), false);
  }
});

Deno.test("on: unexpected page shape → original served (email only)", async () => {
  assertEquals(openHome("<html>nothing</html>"), null);
  assertEquals(openHome(HOME.replace("<template data-text-signup>", "<template>")), null);
  assertEquals(openWaitlistNotice("<p>other</p>"), null);
  const { context } = ctx("/", { TEXT_SIGNUP_OPEN: "true" }, "<html>changed</html>");
  assertEquals(await (await onRequest(context)).text(), "<html>changed</html>");
});

Deno.test("on: next() failing → falls back to the plain static response", async () => {
  let calls = 0;
  const context = {
    request: new Request("https://joinidyll.com/"),
    env: { TEXT_SIGNUP_OPEN: "true" },
    next: (req) => {
      calls++;
      if (req) throw new Error("boom");
      return Promise.resolve(new Response(HOME, { status: 200, headers: { "content-type": "text/html" } }));
    },
  };
  const html = await (await onRequest(context)).text();
  assertEquals(html, HOME);
  assertEquals(calls, 2);
});

Deno.test("on: other paths, POST and non-HTML untouched", async () => {
  for (const [path, opts] of [["/safety", {}], ["/subscribe", { method: "POST" }], ["/styles.css", {}]]) {
    const { context, seen } = ctx(path, { TEXT_SIGNUP_OPEN: "true" }, "body", opts);
    assertEquals(await (await onRequest(context)).text(), "body");
    assertEquals(seen, [null]);
  }
});
