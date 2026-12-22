// Run: deno test --no-lock --allow-read tests/
//
// The TEXT_SIGNUP_OPEN switch (functions/_middleware.js): off, unset or failing serves the
// static email-only files untouched; on unwraps the Text option and swaps the notices.
import { assert, assertEquals } from "jsr:@std/assert@1.0.19";
import {
  NOTICE_OFF,
  NOTICE_ON,
  onRequest,
  openHome,
  openWaitlistNotice,
  SMS_SENDER_DISPLAY,
  SMS_SENDER_TOKEN,
  WAITLIST_SENTENCES,
} from "../functions/_middleware.js";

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

const channelMarkup = (html) => html.match(/<fieldset class="opts channel">[\s\S]*?<\/fieldset>/)[0];

Deno.test("on: home page gets the Text option, Text listed first, no channel chosen", async () => {
  const { context, seen } = ctx("/", { TEXT_SIGNUP_OPEN: "true" }, HOME, { headers: { "if-none-match": '"static"' } });
  const res = await onRequest(context);
  const html = await res.text();
  assertEquals(html.includes("<template"), false);
  const channel = channelMarkup(html);
  assert(channel.indexOf('id="channel-text"') < channel.indexOf('id="channel-email"'), "Text before Email");
  assertEquals(/checked/.test(channel), false, "no channel chosen on load");
  assert(html.includes('<input type="hidden" name="channel_offered" value="yes">'));
  assert(html.includes('name="phone"'));
  assert(html.includes('name="consent_version" value="sms-consent-v2"'));
  assert(html.includes('<input type="hidden" name="client_consent_checked_at" value="">'));
  assert(html.includes('<input type="hidden" name="client_submitted_at" value="">'));
  assert(html.includes('<p class="err served" id="join-channel" role="alert">Choose Text or Email.</p>'));
  assert(html.includes('<form class="capture" id="join" method="POST" action="/subscribe" autocomplete="off">'));
  assertEquals(html.includes('maxlength="254" required'), false);
  assertEquals(res.headers.get("etag"), null);
  assertEquals(res.headers.get("cache-control"), "no-cache");
  assertEquals(seen[0].headers.get("if-none-match"), null);
});

Deno.test("on: the START hint is the attorney's text, shown to everyone, with the number from the one constant", () => {
  assertEquals(SMS_SENDER_DISPLAY, "(607) 424-7618");
  assertEquals(HOME.split(SMS_SENDER_TOKEN).length - 1, 1);
  assertEquals(HOME.includes(SMS_SENDER_DISPLAY), false, "the static page never carries the number itself");
  const html = openHome(HOME);
  // The attorney's wording (Dec 22), character for character.
  const HINT = "If you opted out, text START to (607) 424-7618 from that phone, then sign up again.";
  assertEquals(html.split(HINT).length - 1, 1);
  // A plain hint with the Text fields, not an error: never tied to a submitted number.
  assert(html.includes(`<p class="hint text-only" id="start-hint">${HINT}</p>`));
  assertEquals(html.includes(SMS_SENDER_TOKEN), false);
  // No token, or two: the page is not the expected one, so email only.
  assertEquals(openHome(HOME.replace(SMS_SENDER_TOKEN, "")), null);
  assertEquals(openHome(HOME.replace("</form>", SMS_SENDER_TOKEN + "</form>")), null);
});

Deno.test("the page has no number-specific opted-out message, on or off", () => {
  for (const html of [HOME, openHome(HOME)]) {
    assertEquals(html.includes("join-opted-out"), false);
    assertEquals(html.includes("This number opted out"), false);
  }
});

Deno.test("on: the channel choice and consent box are the preview's, character for character, and unchecked", () => {
  const html = openHome(HOME);
  assertEquals(consentMarkup(html), consentMarkup(PREVIEW));
  assertEquals(channelMarkup(html), channelMarkup(PREVIEW));
  assert(consentMarkup(html).includes('<input type="checkbox" name="sms_consent" value="yes">'));
  assertEquals(/sms_consent"[^>]*checked/.test(html), false);
  assertEquals(/name="age18"[^>]*checked/.test(html), false);
});

const TERMS_OFF = WAITLIST_SENTENCES[0][0];
const TERMS_ON = WAITLIST_SENTENCES[0][1];
const PRIVACY_OFF = WAITLIST_SENTENCES[1][0];
const PRIVACY_ON = WAITLIST_SENTENCES[1][1];

Deno.test("the approved edit: 'When text sign-up opens, ' removed and the next word capitalised, nothing else", () => {
  assertEquals(TERMS_OFF,
    "When text sign-up opens, New York residents can choose the Text option, enter their own U.S. mobile number, check the separate SMS consent box and submit the form.");
  assertEquals(TERMS_ON,
    "New York residents can choose the Text option, enter their own U.S. mobile number, check the separate SMS consent box and submit the form.");
  assertEquals(PRIVACY_OFF, "When text sign-up opens, only New York residents can opt in.");
  assertEquals(PRIVACY_ON, "Only New York residents can opt in.");
  for (const [off, on] of WAITLIST_SENTENCES) {
    const rest = off.slice("When text sign-up opens, ".length);
    assertEquals(on, rest[0].toUpperCase() + rest.slice(1));
  }
  // The static pages carry the original sentence once each.
  assertEquals(TERMS.split(TERMS_OFF).length - 1, 1);
  assertEquals(PRIVACY.split(PRIVACY_OFF).length - 1, 1);
  assertEquals(TERMS.includes(PRIVACY_OFF), false);
  assertEquals(PRIVACY.includes(TERMS_OFF), false);
});

Deno.test("on: waitlist pages get the on notice and the edited sentence together; nothing else changes", async () => {
  for (const [path, page, off, on] of [
    ["/waitlist/terms", TERMS, TERMS_OFF, TERMS_ON],
    ["/waitlist/privacy/", PRIVACY, PRIVACY_OFF, PRIVACY_ON],
  ]) {
    const { context } = ctx(path, { TEXT_SIGNUP_OPEN: "true" }, page);
    const html = await (await onRequest(context)).text();
    assertEquals(html, page.replace(NOTICE_OFF, NOTICE_ON).replace(off, on));
    assertEquals(html.includes("Only email sign-up is currently open."), false);
    assertEquals(html.includes("When text sign-up opens"), false);
  }
});

Deno.test("on: notice and sentence change together or not at all", () => {
  // Sentence missing or doubled → neither changes (null = the static page is served).
  assertEquals(openWaitlistNotice(TERMS.replace(TERMS_OFF, "")), null);
  assertEquals(openWaitlistNotice(TERMS.replace(TERMS_OFF, TERMS_OFF + " " + TERMS_OFF)), null);
  assertEquals(openWaitlistNotice(TERMS.replace("</main>", PRIVACY_OFF + "</main>")), null);
  // Notice missing → neither changes.
  assertEquals(openWaitlistNotice(TERMS.replace(NOTICE_OFF, "")), null);
  assertEquals(openWaitlistNotice(PRIVACY.replace(NOTICE_OFF, NOTICE_ON)), null);
});

Deno.test("on: unexpected page shape → original served (email only)", async () => {
  assertEquals(openHome("<html>nothing</html>"), null);
  assertEquals(openHome(HOME.replace("<template data-text-signup>", "<template>")), null);
  assertEquals(openWaitlistNotice("<p>other</p>"), null);
  assertEquals(openWaitlistNotice("<p>" + NOTICE_OFF + "</p>"), null);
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
