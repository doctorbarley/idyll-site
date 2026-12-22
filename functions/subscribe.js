// Cloudflare Pages Function: writes waitlist sign-ups to Supabase.
//
// Email (channel absent or "email"): the join_waitlist_site RPC
// (app repo: supabase/migrations/20261208_waitlist_site.sql). Sends only what the notice on the
// home page names: the email address, the 18+ confirmation and the page where the person
// signed up. Any other form field is ignored. This path is unchanged by text sign-up
// (tests/subscribe_test.js runs it against the main@b637822 copy in tests/fixtures/).
//
// Text (channel = "text"): only while TEXT_SIGNUP_OPEN is exactly "true". Reads only the text
// fields (phone, state, age18, sms_consent, consent_version, the two client-reported times and
// the empty "website" trap) and passes them to the waitlist-text-signup Edge Function with the
// shared secret. Otherwise nothing is stored.
//
// No channel chosen: the form with the Text option carries channel_offered=yes and starts with
// neither channel chosen. If it is posted that way, the person is asked to choose; nothing is
// stored. A form without channel_offered (the email-only page) goes down the email path as
// before.
//
// Env vars (Pages → Settings → Variables and Secrets): SUPABASE_URL, SUPABASE_ANON_KEY,
// TEXT_SIGNUP_OPEN (plain, "true" to open), SITE_SIGNUP_SECRET (secret; text sign-up only).
//
// Answers:
//   success (new or repeat address)  → /thanks (the same page either way)
//   bad or missing email             → /#join-email
//   18+ box not ticked               → /#join-age
//   backend missing or refused       → /#join-retry ("That didn't go through. Try again in a minute.")
//   Text option shown, no channel chosen → /#join-channel ("Choose Text or Email.")
// Text answers:
//   stored (new or repeat)           → /thanks/text (the same page each time)
//   number opted out by STOP         → /#join-retry, the same as any other refusal (the attempt
//                                      is recorded as blocked, nothing sent); the form never says
//                                      a number opted out, and shows everyone the START hint
//   "Another state"                  → /#join-other-state
//   number not a U.S. mobile number  → /#join-phone
//   no state chosen                  → /#join-state
//   18+ box not ticked               → /#join-age
//   consent box not ticked           → /#join-sms
//   switch off, limits, test mode, backend trouble → /#join-retry

// The page is set here, never by the browser. Each value must be in join_waitlist_site's list.
// The home page is the only page with the form.
const SOURCE = "joinidyll.com/";

const back = (request, hash) => Response.redirect(new URL("/#" + hash, request.url), 303);

export async function onRequestPost({ request, env }) {
  let form;
  try {
    form = await request.formData();
  } catch {
    return back(request, "join-email");
  }

  if (form.get("channel") === "text") return textSignup(request, env, form);
  if (form.get("channel_offered") === "yes" && form.get("channel") !== "email") return back(request, "join-channel");

  const email = String(form.get("email") || "").trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) return back(request, "join-email");
  if (form.get("age18") !== "yes") return back(request, "join-age");

  if (!env.SUPABASE_URL || !env.SUPABASE_ANON_KEY) return back(request, "join-retry");

  try {
    const res = await fetch(`${env.SUPABASE_URL}/rest/v1/rpc/join_waitlist_site`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        apikey: env.SUPABASE_ANON_KEY,
        // Legacy anon keys are JWTs and need a bearer header; publishable keys (sb_publishable_...) do not.
        ...(env.SUPABASE_ANON_KEY.startsWith("eyJ") ? { Authorization: `Bearer ${env.SUPABASE_ANON_KEY}` } : {})
      },
      body: JSON.stringify({ p_email: email, p_age18: true, p_source: SOURCE })
    });
    // Never claim a sign-up the database did not take.
    if (!res.ok) return back(request, "join-retry");
  } catch {
    return back(request, "join-retry");
  }

  return Response.redirect(new URL("/thanks", request.url), 303);
}

// ---------------------------------------------------------------------------------------------
// Text sign-up
// ---------------------------------------------------------------------------------------------

// The consent wording on the page (sms_consent_wordings in the app repo). A page served before
// a wording change posts the old version and is sent back to try again.
export const CONSENT_VERSION = "sms-consent-v2";
// The form's address, recorded with each opt-in. Set here, never by the browser.
export const TEXT_FORM_URL = "https://joinidyll.com/";

// Client-reported times: when the consent box was ticked and when the form was submitted, by
// the browser's clock (Date.prototype.toISOString). Optional (absent without JavaScript), passed
// on only when exactly in that shape, and never relied on: the server records its own time.
const CLIENT_TIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/;
export function clientTime(value) {
  const v = typeof value === "string" ? value : "";
  if (!CLIENT_TIME.test(v)) return null;
  const ms = Date.parse(v);
  // A real instant that reads back the same (so no 30 February).
  return !Number.isNaN(ms) && new Date(ms).toISOString() === v ? v : null;
}

// Light check only: 10 digits, or 11 starting with 1. The Edge Function applies the full U.S.
// mobile rules and answers "phone" if they fail.
export function usDigits(value) {
  const v = String(value || "").trim();
  if (v.length === 0 || v.length > 40 || !/^\+?[0-9().\-\s]+$/.test(v)) return null;
  let d = v.replace(/\D/g, "");
  if (d.length === 11 && d.startsWith("1")) d = d.slice(1);
  return d.length === 10 ? "+1" + d : null;
}

const thanksText = (request) => Response.redirect(new URL("/thanks/text", request.url), 303);

async function textSignup(request, env, form) {
  // Switch off or unset: nothing is stored.
  if (env.TEXT_SIGNUP_OPEN !== "true") return back(request, "join-retry");

  // The hidden trap field: people never fill it in. Looks like success; nothing is sent on.
  if (String(form.get("website") || "") !== "") return thanksText(request);

  const state = form.get("state");
  if (state === "other") return back(request, "join-other-state");
  const phone = usDigits(form.get("phone"));
  if (!phone) return back(request, "join-phone");
  if (state !== "NY") return back(request, "join-state");
  if (form.get("age18") !== "yes") return back(request, "join-age");
  if (form.get("sms_consent") !== "yes") return back(request, "join-sms");
  if (form.get("consent_version") !== CONSENT_VERSION) return back(request, "join-retry");

  if (!env.SUPABASE_URL || !env.SITE_SIGNUP_SECRET) return back(request, "join-retry");

  const body = {
    phone,
    state: "NY",
    age18: true,
    sms_consent: true,
    consent_version: CONSENT_VERSION,
    form_url: TEXT_FORM_URL
  };
  const checkedAt = clientTime(form.get("client_consent_checked_at"));
  const submittedAt = clientTime(form.get("client_submitted_at"));
  if (checkedAt) body.client_consent_checked_at = checkedAt;
  if (submittedAt) body.client_submitted_at = submittedAt;

  try {
    const res = await fetch(`${env.SUPABASE_URL}/functions/v1/waitlist-text-signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-idyll-site-secret": env.SITE_SIGNUP_SECRET },
      body: JSON.stringify(body)
    });
    if (res.status === 200) return thanksText(request);
    // 409 (an opted-out number) falls through to the same answer as any other refusal, so the
    // form never says whether a particular number opted out; the START hint is shown to
    // everyone near the Text option.
    if (res.status === 422) {
      let error = "";
      try {
        error = (await res.json()).error;
      } catch {
        error = "";
      }
      const hash = { phone: "join-phone", state: "join-state", age: "join-age", consent: "join-sms" }[error];
      return back(request, hash || "join-retry");
    }
    return back(request, "join-retry");
  } catch {
    return back(request, "join-retry");
  }
}
